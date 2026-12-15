import { build } from 'esbuild';
import { gzipSync } from 'node:zlib';
import { mkdirSync, readFileSync, writeFileSync, copyFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
process.chdir(fileURLToPath(new URL('.', import.meta.url)));
const dest = '../src/notebook_pdf/_assets/';
mkdirSync(dest, { recursive: true });
const { packages } = JSON.parse(readFileSync('package-lock.json', 'utf8'));
function asset(name, path) {
  const { resolved: url, integrity } = packages['node_modules/' + name];
  if (!url.startsWith('https://registry.npmjs.org/') || !integrity.startsWith('sha512-'))
    throw Error('Unexpected upstream package ' + name);
  return JSON.stringify({ url, integrity, path });
}
const { outputFiles } = await build({
  absWorkingDir: process.cwd(),
  define: {
    PANDOC: asset('pandoc-wasm', 'package/src/pandoc.wasm'),
    TYPST: asset('@myriaddreamin/typst-all-in-one.ts', 'package/dist/esm/index.js'),
  },
  entryPoints: ['worker.js'],
  bundle: true,
  write: false,
  format: 'iife',
  banner: { js: 'globalThis.window = self;' },
  legalComments: 'inline',
});
writeFileSync(dest + 'worker.gz', gzipSync(outputFiles[0].contents));
for (const [file, name] of [
  ['LICENSE-PANDOC.txt', 'GPL'],
  ['node_modules/@bjorn3/browser_wasi_shim/LICENSE-MIT', 'WASI'],
  ['node_modules/@myriaddreamin/typst-all-in-one.ts/LICENSE', 'Typst'],
])
  copyFileSync(file, dest + name + '.txt');
const version = readFileSync(
  'node_modules/pandoc-wasm/pandoc-version.txt',
  'utf8',
).trim();
writeFileSync(
  dest + 'Pandoc.txt',
  readFileSync('node_modules/pandoc-wasm/LICENSE', 'utf8').replaceAll(
    'X.Y.Z',
    version,
  ),
);
for (const name of ['Pandoc-COPYRIGHT.txt', 'Typst-assets-NOTICE.txt']) {
  copyFileSync(name, dest + name);
}
