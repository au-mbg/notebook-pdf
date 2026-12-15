const text = (v) => (Array.isArray(v) ? v.join('') : v);
const helper =
  /^(?:from notebook_pdf import notebook2pdf|import notebook_pdf|(?:notebook_pdf\.)?notebook2pdf\s*\([^;]*\)|%notebook2pdf(?:\s+.*)?|[%!]pip\s+install\b.*notebook[-_]pdf.*|try:|except(?: ImportError)?:|print\(["']Already installed["']\))$/;

// Raw Typst blocks can run beyond the page for a single long token.
// Wrap only the PDF copy, leaving the notebook and computation untouched.
function wrap(value) {
  return text(value)
    .split('\n')
    .map((line) => {
      const chars = Array.from(line.replace(/\t/g, '    '));
      const segments = [];
      for (let i = 0; i < chars.length; i += 80)
        segments.push(chars.slice(i, i + 80).join(''));
      return segments.join('\n');
    })
    .join('\n');
}

// Work on detached JSON only. Never change the student's live model.
export function snapshot(doc) {
  if (!Array.isArray(doc?.cells))
    throw Error('Cannot read this notebook model');
  const cells = [];
  for (const cell of structuredClone(doc.cells)) {
    if (cell.cell_type === 'raw') {
      const source = text(cell.source);
      if (typeof source !== 'string') throw Error('Malformed raw cell');
      if (!source.replace(/<!--[^]*?-->/g, '').trim()) continue;
      // Preserve non-comment raw content literally, not as executable markup.
      const fence = '`'.repeat(Math.max(3, ...Array.from(source.matchAll(/`+/g), m => m[0].length + 1)));
      cells.push({cell_type: 'markdown', metadata: {}, source: fence + '\n' + source + '\n' + fence});
      continue;
    }
    if (cell.cell_type === 'markdown') {
      if (
        /<(?:img|iframe|video|audio|table|script|object)\b/i.test(
          text(cell.source),
        )
      )
        throw Error(
          'Use Markdown tables or notebook image attachments instead of embedded HTML.',
        );
      cells.push(cell);
      continue;
    }
    if (cell.cell_type !== 'code' || !Array.isArray(cell.outputs))
      throw Error('Unsupported or malformed notebook cell');
    const lines = text(cell.source).split(/\r?\n/);
    const code = lines
      .map((s) => s.trim())
      .filter((s) => s && !s.startsWith('#'));
    if (
      code.some((s) => s.includes('notebook')) &&
      code.every((s) => helper.test(s))
    )
      continue;
    const hide = new Set();
    for (let i = 0; i < lines.length && /^\s*(#.*)?$/.test(lines[i]); i++) {
      const match = lines[i].match(
        /^\s*#\|\s*(include|echo|output)\s*:\s*false\s*(?:#.*)?$/i,
      );
      if (match) {
        hide.add(match[1].toLowerCase());
        lines[i] = '';
      }
    }
    if (hide.has('include')) continue;
    cell.source = hide.has('echo') ? '' : lines.join('\n').replace(/^\n+/, '');
    const outputs = hide.has('output') ? [] : cell.outputs;
    cell.outputs = [];
    if (cell.source.trim()) cells.push({ ...cell, source: wrap(cell.source) });
    for (const out of outputs) {
      const data = out.data;
      if (out.output_type === 'stream') out.text = wrap(out.text);
      else if (
        !data ||
        !['display_data', 'execute_result'].includes(out.output_type)
      )
        throw Error('Resolve errors or unsupported outputs before exporting.');
      if (data?.['text/plain']) data['text/plain'] = wrap(data['text/plain']);
      if (data?.['application/vnd.jupyter.widget-view+json'])
        throw Error(
          'Widget output detected. Hide it with #| output: false or clear it.',
        );
      if (data?.['text/html'] && /<table\b/i.test(text(data['text/html']))) {
        const table = dataframe(text(data['text/html']));
        cells.push({ cell_type: 'markdown', metadata: {}, source: table });
      } else if (data?.['text/latex']) {
        const math = text(data['text/latex'])
          .trim()
          .replace(/^\$+|\$+$/g, '')
          .replace(/^\\displaystyle\s*/, '');
        cells.push({
          cell_type: 'markdown',
          metadata: {},
          source: '$$\n' + math + '\n$$',
        });
      } else {
        if (data?.['text/html'] && !data['image/png'] && !data['image/jpeg'])
          throw Error(
            'Unsupported HTML output. Display a DataFrame or plain text.',
          );
        if (
          data &&
          !['image/png', 'image/jpeg', 'image/svg+xml', 'text/plain'].some(
            (k) => k in data,
          )
        )
          throw Error('Unsupported output: ' + Object.keys(data).join(', '));
        cells.push({ ...cell, source: '', outputs: [out] });
      }
    }
  }
  if (!cells.length) throw Error('No visible content to export');
  // Widget state and unrelated document metadata are unnecessary for conversion.
  return {
    nbformat: 4,
    nbformat_minor: 4,
    metadata: {
      kernelspec: doc.metadata?.kernelspec,
      language_info: doc.metadata?.language_info,
    },
    cells,
  };
}

function dataframe(html) {
  // Template content is inert. Never insert notebook HTML into the page.
  const template = document.createElement('template');
  template.innerHTML = html;
  const tables = template.content.querySelectorAll('table');
  if (tables.length !== 1) throw Error('Expected a single DataFrame');
  const rows = Array.from(tables[0].rows, (row) =>
    Array.from(row.cells, (c) => {
      if (c.rowSpan !== 1 || c.colSpan !== 1)
        throw Error('Merged table cells are unsupported');
      return c.textContent
        .trim()
        .replace(/([\\|`*_$<>\[\]])/g, '\\$1')
        .replace(/\s+/g, ' ');
    }),
  );
  if (!rows.length || rows.some((row) => row.length !== rows[0].length))
    throw Error('Inconsistent table columns');
  // Preserve displayed ellipses in truncated DataFrames.
  const parts = [];
  for (let i = 1; i < rows[0].length; i += 5) {
    // Pandoc places a table inside a single Typst figure. Tall figures can
    // stack their last rows at the page boundary instead of breaking.
    const [header, ...body] = rows.map((row) => [row[0], ...row.slice(i, i + 5)]);
    let lines = 1;
    for (const row of [header, ...body]) {
      for (const value of row) {
        if (/\S{25}/.test(value))
          throw Error('A DataFrame value is too wide. Shorten it or display it separately.');
        lines = Math.max(lines, Math.ceil(value.length / 12));
      }
    }
    if (lines > 10)
      throw Error('A DataFrame value is too long. Display it separately.');
    const batch = Math.max(1, Math.floor(21 / lines));
    for (let start = 0; start < Math.max(1, body.length); start += batch) {
      const part = [header, header.map(() => '---'), ...body.slice(start, start + batch)];
      parts.push(part.map((row) => '| ' + row.join(' | ') + ' |').join('\n'));
    }
  }
  if (!parts.length) throw Error('Empty DataFrame');
  return parts.join('\n\n');
}

async function inflate(buffer) {
  return new Response(
    new Blob([buffer]).stream().pipeThrough(new DecompressionStream('gzip')),
  ).arrayBuffer();
}

export function render({ model, el }) {
  if (!model?.on || !model?.send) {
    el.textContent = 'PDF export requires a compatible anywidget frontend.';
    return;
  }
  if (model.auRequested) {
    el.textContent = 'Previous PDF request. Run again for a new copy.';
    return;
  }
  model.auRequested = true;
  let worker,
    timer,
    url,
    done = false;
  const finish = (message) => {
    done = true;
    clearTimeout(timer);
    worker?.terminate();
    if (url) URL.revokeObjectURL(url);
    el.textContent = message;
  };
  const fail = (e) =>
    finish(
      'PDF export failed. ' +
        (e.message || e) +
        ' Check the notebook and run again.',
    );
  el.textContent = 'Preparing PDF…';
  timer = setTimeout(
    () => fail('Timed out waiting for the kernel or renderer.'),
    120000,
  );
  model.on('msg:custom', async (msg, buffers) => {
    try {
      if (done) return;
      if (!msg.ready) throw Error(msg.error || 'Invalid renderer response');
      const ctx = model.widget_manager?.context;
      if (
        !ctx ||
        ctx.isDisposed ||
        typeof ctx.model?.toJSON !== 'function' ||
        !ctx.path?.endsWith('.ipynb')
      )
        throw Error(
          'This widget manager does not expose a compatible notebook context.',
        );
      const notebook = ctx.model.toJSON();
      const owns = notebook.cells?.some((cell) =>
        cell.outputs?.some(
          (out) =>
            out.data?.['application/vnd.jupyter.widget-view+json']?.model_id ===
            msg.id,
        ),
      );
      if (!msg.id || !owns)
        throw Error('Cannot confirm the originating notebook.');
      const doc = snapshot(notebook);
      const name = ctx.path
        .split('/')
        .pop()
        .replace(/\.ipynb$/, '.pdf');
      el.textContent = 'Rendering ' + name + '…';
      const script = await inflate(buffers[0]);
      if (done) return;
      url = URL.createObjectURL(
        new Blob([script], { type: 'text/javascript' }),
      );
      worker = new Worker(url);
      worker.onerror = (e) =>
        fail(e.message || 'Browser blocked the PDF worker.');
      worker.onmessage = ({ data }) => {
        if (done) return;
        if (data.error || !data.pdf?.length)
          return fail(data.error || 'Empty PDF');
        const a = document.createElement('a');
        a.href = URL.createObjectURL(
          new Blob([data.pdf], { type: 'application/pdf' }),
        );
        a.download = name;
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(a.href), 60000);
        finish('PDF generated. Check Downloads for ' + name + '.');
      };
      worker.postMessage({ doc });
    } catch (e) {
      fail(e);
    }
  });
  try {
    model.send({ action: 'prepare' });
  } catch (e) {
    fail(e);
  }
}
