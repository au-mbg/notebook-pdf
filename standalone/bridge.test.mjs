import test from 'node:test';
import assert from 'node:assert/strict';
import { snapshot, render } from '../src/notebook_pdf/bridge.js';

const output = { output_type: 'stream', name: 'stdout', text: 'result' };
const code = (source) => ({ cell_type: 'code', source, outputs: [output] });
test('filters dedicated helper cells only, preserving original model', () => {
  const doc = {
    cells: [
      code(
        'try:\n    import notebook_pdf\n    print("Already installed")\nexcept ImportError:\n    %pip install notebook_pdf',
      ),
      code('from notebook_pdf import notebook2pdf\nnotebook2pdf()'),
      code('answer=42 # notebook_pdf'),
    ],
  };
  const before = structuredClone(doc);
  assert.equal(snapshot(doc).cells.length, 2);
  assert.deepEqual(doc, before);
});
test('directives apply to leading comments only', () => {
  const doc = {
    cells: [
      code('#| include: false\nsecret'),
      code('#| echo: false\nsecret'),
      code('#| output: false\nshown'),
      code('answer\n#| include: false'),
    ],
  };
  const { cells } = snapshot(doc);
  assert.deepEqual(
    cells.map((c) => c.source),
    ['', 'shown', 'answer\n#| include: false', ''],
  );
  assert.deepEqual(cells[0].outputs, [output]);
});
test('refuse empty and unsupported snapshots', () => {
  assert.throws(() => snapshot({ cells: [] }), /visible/);
  assert.throws(
    () => snapshot({ cells: [{ cell_type: 'invalid' }] }),
    /Unsupported/,
  );
  assert.throws(
    () =>
      snapshot({
        cells: [
          {
            ...code('a'),
            outputs: [
              { output_type: 'display_data', data: { 'application/pdf': 'x' } },
            ],
          },
        ],
      }),
    /Unsupported/,
  );
});
test('explicit incompatible manager and expired handshake messages', async () => {
  for (const [msg, expected] of [
    [{ ready: true }, /compatible/],
    [{ error: 'Expired' }, /Expired/],
  ]) {
    let receive;
    const model = { on: (_, fn) => (receive = fn), send: () => {} };
    const el = {};
    render({ model, el });
    await receive(msg, []);
    assert.match(el.textContent, expected);
  }
});
test('refuse incompatible or wrong document before decoding assets', async () => {
  for (const context of [
    {},
    { path: 'wrong.ipynb', model: { toJSON: () => ({ cells: [] }) } },
  ]) {
    let receive;
    const model = {
      widget_manager: { context },
      on: (_, fn) => (receive = fn),
      send: () => {},
    };
    const el = {};
    render({ model, el });
    await receive({ ready: true, id: 'different' }, []);
    assert.match(el.textContent, /failed.*(compatible|originating)/);
  }
});
test('failed transport immediately reports failure', () => {
  const el = {};
  render({
    el,
    model: {
      on() {},
      send() {
        throw Error('Disconnected');
      },
    },
  });
  assert.match(el.textContent, /failed.*Disconnected/);
});
test('long raw lines wrap without changing the original', () => {
  const source = 'x'.repeat(200);
  const doc = { cells: [code(source)] };
  const lines = snapshot(doc).cells[0].source.split('\n');
  assert.equal(lines.join(''), source);
  assert.ok(lines.every((line) => line.length <= 80));
});

import { member } from './upstream.js';
import { gzipSync } from 'node:zlib';
import { createHash } from 'node:crypto';

test('check integrity before extracting only the pinned archive member', async () => {
  const tar = Buffer.alloc(1024);
  tar.write('package/file');
  tar.write('00000000003', 124);
  tar.write('0', 156);
  tar.write('abc', 512);
  const bytes = gzipSync(tar);
  const hash = 'sha512-' + createHash('sha512').update(bytes).digest('base64');
  const result = await member(bytes, hash, 'package/file');
  assert.equal(Buffer.from(result).toString(), 'abc');
  await assert.rejects(member(bytes, hash, 'wrong'), /Missing/);
  bytes[0] ^= 1;
  await assert.rejects(member(bytes, hash, 'package/file'), /integrity/);
});

test('comment-only raw cells are omitted and literal raw content retained', () => {
  const doc = {cells:[code('answer=42'),{cell_type:'raw',source:'<!-- hidden -->'},{cell_type:'raw',source:'literal text'}]};
  const result = snapshot(doc);
  assert.equal(result.cells.length,3);
  assert.match(result.cells[2].source,/literal text/);
});
