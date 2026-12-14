// Test-only service plugin. Playwright adds it to one browser context's
// manifest before startup. Hold the real registration until the test releases it.
import { INbConvertExporters } from '@jupyterlite/services';

export default {
  id: 'au-pdf-registry-test:gate',
  autoStart: true,
  requires: [INbConvertExporters],
  activate(_, registry) {
    const register = registry.register.bind(registry);
    const lookup = registry.get.bind(registry);
    const formats = registry.getExportFormats.bind(registry);
    let held = lookup('PDF');
    let waiting = true;
    registry.register = (format, renderer) => {
      if (format === 'PDF' && waiting) held = renderer;
      else register(format, renderer);
    };
    registry.getExportFormats = () => {
      const result = {...formats()};
      delete result.PDF;
      return result;
    };
    registry.get = format => {
      if (waiting && format === 'PDF') {
        window.pdfLookups++;
        return undefined;
      }
      return lookup(format);
    };
    window.pdfLookups = 0;
    window.releasePDF = () => {
      if (!held) throw Error('Upstream renderer did not load');
      waiting = false;
      register('PDF', held);
    };
    window.breakPDF = () => register('PDF', {
      mimeType: 'application/pdf', export: async () => { throw Error('Simulated rendering failure'); }
    });
  }
};
