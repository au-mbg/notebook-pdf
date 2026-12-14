import type { INbConvertExporters } from '@jupyterlite/services';

// A service plugin can register after the notebook and menus already exist.
// Resolve on each request so a later registration also repairs a failed export.
export async function resolvePDF(registry: INbConvertExporters | null, timeout = 10000) {
  if (!registry) throw new Error('This site has no JupyterLite export registry.');
  const deadline = Date.now() + timeout;
  for (;;) {
    const exporter = registry.get('PDF');
    if (exporter?.mimeType === 'application/pdf') return exporter;
    if (Date.now() >= deadline) {
      throw new Error('No PDF renderer registered. Check that jupyterlite-pdf-exporter is installed and loaded.');
    }
    await new Promise(resolve => setTimeout(resolve, 200));
  }
}
