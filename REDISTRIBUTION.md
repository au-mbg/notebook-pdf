# RC2 redistribution review

## Scope and distribution boundary

The shipped Python wheel contains the MIT-licensed AU package, an esbuild
bundle of the AU adapter, the Pandoc JavaScript wrapper core and a WASI shim.
It also carries notices. The compiler binaries, Typst package and fonts are
absent from the wheel, source commit and Pages staging directory. Never upload
node_modules, build caches, renderer archives or the old experimental wheel.

On export the user's browser requests two immutable npm package versions
directly from registry.npmjs.org. It omits credentials and referrers, disallows
redirects and verifies SHA-512 from the reviewed npm lockfile before decoding
either archive. Only the Pandoc WASM and the standalone Typst ES module are
selected for use. The browser may cache the downloads. AU does not proxy or
mirror them. Notebook contents stay in the browser. The registry sees normal
request metadata including IP address and potentially the origin.

## Components and notices

- [Pandoc WASM wrapper](https://www.npmjs.com/package/pandoc-wasm/v/1.1.0).
  The npm package metadata covers the combined distribution. Its LICENSE
  explicitly licenses the JavaScript library under MIT and the Pandoc binary
  under GPL version 2 or later. We bundle the wrapper core and preserve the
  MIT copyright, permission and warranty text in Pandoc.txt.
- [browser_wasi_shim](https://www.npmjs.com/package/@bjorn3/browser_wasi_shim/v/0.4.2)
  by bjorn3 offers MIT or Apache-2.0. We use MIT and include its supplied
  LICENSE-MIT as WASI.txt. esbuild is build tooling.
- [Pandoc 3.10](https://github.com/jgm/pandoc/releases/tag/3.10).
  The binary inside pandoc-wasm 1.1.0 matched the official WASM release with
  SHA-256 b47c9de52b5b45f103c2dac6fea52591aeafe3dd6cafed13331b67575233a2ff.
  The official archive contains the binary and two notices. The source tag
  [9376458](https://github.com/jgm/pandoc/tree/9376458c26d25d222e5a898ede254ebb2f47ffbe)
  includes build scripts and patches. The build updates the Cabal index and
  the archive did not establish the full linked dependency source inventory.
  Under [GPLv2 section 3](https://opensource.org/license/gpl-2-0), a binary
  distributor must satisfy a corresponding-source option. A link to the main
  source tree alone did not establish compliance for an AU binary mirror.
  That mirror was dropped. GPL.txt and Pandoc-COPYRIGHT.txt are retained for
  information. AU makes no source offer on behalf of the upstream distributor.
- [Typst all-in-one 0.7.0](https://github.com/Myriad-Dreamin/typst.ts/tree/0501ced21131dccc68d12c5602cdb20909a52541)
  is provided under [Apache-2.0](https://www.apache.org/licenses/LICENSE-2.0).
  Section 4 covers license, change, attribution and NOTICE requirements on
  redistribution. The browser uses the upstream module unchanged. Its source
  lock references typst-assets 0.14.2. The crate matched its recorded SHA-256
  5613cb719a6222fe9b74027c3625d107767ec187bff26b8fc931cf58942c834f.
  The wheel includes Typst.txt and the upstream asset NOTICE with font and
  other terms. These include Libertinus, New Computer Modern and DejaVu.
  These notices do not grant blanket permission to repackage the compiler,
  its full dependency tree or fonts.

## Verification

Run the locked build in STANDALONE.md. The build reads the exact registry URLs
and digests from standalone/package-lock.json. The verifier rejects a WASM
member, a leftover pandoc.gz and an oversized uncompressed wheel. Inspect the
worker and license files again whenever the lockfile or bundler changes. Any
future AU-hosted renderer, mirror, offline package or rewritten upstream
module requires a fresh review before distribution.
