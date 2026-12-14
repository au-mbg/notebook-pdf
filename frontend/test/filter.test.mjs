import test from 'node:test';
import assert from 'node:assert/strict';
import { snapshot, MIME } from '../lib/snapshot.js';
import { resolvePDF } from '../lib/exporter.js';

const code = source => ({cell_type: 'code', source, outputs: [{output_type: 'stream', text:'42'}]});

test('filter on a copy, preserving non-helper calculations, math and multiline input', () => {
  const markdown = {cell_type: 'markdown', source: 'Øvelse $x^2$'};
  const book = {cells: [markdown, code(['#| echo: false\n', 'print(42)']),
    code('#| output: false\nx = 5'), code('#| include: false\nhidden'),
    code('print(42)\nnotebook2pdf()'), code('s = """\n#| include: false\n"""')]};
  const before = structuredClone(book);
  const result = snapshot(book);
  assert.deepEqual(book, before);
  assert.deepEqual(result.cells, [markdown, code(''), {...code('x = 5'), outputs: []},
    book.cells[4], book.cells[5]]);
});

test('dedicated installation and request cells and protocol output are omitted', () => {
  const mixed = code('print(42)\nnotebook2pdf()');
  mixed.outputs.push({output_type:'display_data',data:{[MIME]:{version:1}}});
  const result = snapshot({cells:[code('try:\n    from notebook_pdf import notebook2pdf\nexcept:\n    %pip install notebook_pdf'),
    code('from notebook_pdf import notebook2pdf\nnotebook2pdf()'), code('%notebook2pdf'), mixed]});
  assert.deepEqual(result.cells, [code(mixed.source)]);
});

test('missing registry and non-PDF renderer produce actionable errors', async () => {
  await assert.rejects(resolvePDF(null), /no JupyterLite export registry/);
  await assert.rejects(resolvePDF({get: () => ({mimeType:'text/html'})}, 0), /No PDF renderer/);
});
