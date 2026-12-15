// Inputs are the exact archives pinned in package-lock.json. Verify the whole
// archive before decompression. No paths are ever written to a filesystem.
export async function member(archive, integrity, path) {
  const digest = new Uint8Array(await crypto.subtle.digest('SHA-512', archive));
  if ('sha512-' + btoa(String.fromCharCode(...digest)) !== integrity)
    throw Error('Renderer integrity check failed for ' + path);
  const stream = new Blob([archive]).stream().pipeThrough(new DecompressionStream('gzip'));
  const tar = new Uint8Array(await new Response(stream).arrayBuffer());
  const decoder = new TextDecoder();
  const field = (offset, length) =>
    decoder.decode(tar.subarray(offset, offset + length)).split('\0')[0];
  for (let i = 0; i + 512 <= tar.length && tar[i]; ) {
    const size = parseInt(field(i + 124, 12), 8);
    if (!Number.isSafeInteger(size) || size < 0 || i + 512 + size > tar.length)
      throw Error('Invalid renderer archive');
    if (field(i, 100) === path && tar[i + 156] === 48)
      return tar.slice(i + 512, i + 512 + size).buffer;
    i += 512 + Math.ceil(size / 512) * 512;
  }
  throw Error('Missing renderer file ' + path);
}

export async function upstream({ url, integrity, path }) {
  try {
    const cache = await caches.open('notebook-pdf-renderers-v1');
    const hit = await cache.match(url);
    const response = hit || await fetch(url, {
      credentials: 'omit', referrerPolicy: 'no-referrer', redirect: 'error',
    });
    if (!response.ok) throw Error('HTTP ' + response.status);
    const data = await response.arrayBuffer();
    const result = await member(data, integrity, path);
    if (!hit) await cache.put(url, new Response(data));
    return result;
  } catch (e) {
    throw Error('Cannot load ' + path + ' from registry.npmjs.org. ' + e.message);
  }
}
