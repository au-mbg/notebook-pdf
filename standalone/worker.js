// A separate worker per conversion isolates mutable WASI and Typst filesystems.
import { createPandocInstance } from './node_modules/pandoc-wasm/src/core.js';
import { upstream } from './upstream.js';

self.onmessage = async ({ data: { doc } }) => {
  try {
    const [wasm, script] = await Promise.all([upstream(PANDOC), upstream(TYPST)]);
    const url = URL.createObjectURL(new Blob([script], { type: 'text/javascript' }));
    let typst;
    try {
      typst = await import(url);
    } finally {
      URL.revokeObjectURL(url);
    }
    const { $typst } = typst;
    const { convert } = await createPandocInstance(wasm);
    const result = await convert(
      {
        from: 'ipynb',
        to: 'typst',
        standalone: true,
        'extract-media': '.',
        'input-files': ['exam.ipynb'],
        variables: {
          papersize: 'a4',
          fontsize: '10pt',
          mainfont: 'Libertinus Serif',
          margin: { top: '2.5cm', bottom: '2.5cm', left: '2cm', right: '2cm' },
          'page-numbering': '1',
          linkcolor: '0000ee',
        },
      },
      null,
      { 'exam.ipynb': JSON.stringify(doc) },
    );
    if (
      !result.stdout ||
      result.stderr.trim() ||
      result.warnings?.some((w) => w.verbosity !== 'INFO')
    )
      throw Error(
        result.stderr ||
          JSON.stringify(result.warnings) ||
          'Empty Pandoc result',
      );
    for (const [path, content] of Object.entries(result.mediaFiles)) {
      const bytes =
        typeof content === 'string'
          ? new TextEncoder().encode(content)
          : new Uint8Array(await content.arrayBuffer());
      $typst.mapShadow('/' + path, bytes);
    }
    $typst.mapShadow('/main.typ', new TextEncoder().encode(result.stdout));
    const pdf = await $typst.pdf({ mainFilePath: '/main.typ' });
    if (new TextDecoder().decode(pdf?.slice(0, 5)) !== '%PDF-')
      throw Error('Typst compilation failed');
    self.postMessage({ pdf }, [pdf.buffer]);
  } catch (e) {
    self.postMessage({ error: String(e) });
  }
};
