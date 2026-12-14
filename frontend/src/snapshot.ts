import type { ICodeCell, INotebookContent } from '@jupyterlab/nbformat';

export const MIME = 'application/vnd.au.notebook-pdf+json';

// Only discard dedicated helper cells. Never drop unrelated student work
// just because the user appended a download request to a calculation.
function helper(line: string): boolean {
  return /^(?:from notebook_pdf import notebook2pdf|import notebook_pdf|(?:notebook_pdf\.)?notebook2pdf\s*\(.*\)|%notebook2pdf(?:\s+.*)?|[%!]pip\s+install\b.*notebook[-_]pdf.*|try:|except(?: ImportError)?:)$/.test(line);
}

function keepCode(cell: ICodeCell): boolean {
  const src = Array.isArray(cell.source) ? cell.source.join('') : cell.source;
  const lines = src.split(/\r?\n/);
  const code = lines.map(s => s.trim()).filter(s => s && !s.startsWith('#'));
  if (code.some(s => s.includes('notebook')) && code.every(helper)) return false;

  const hidden = new Set<string>();
  for (let i = 0; i < lines.length; i++) {
    if (!/^\s*(#.*)?$/.test(lines[i])) break;
    const match = lines[i].match(/^\s*#\|\s*(include|echo|output)\s*:\s*false\s*(?:#.*)?$/i);
    if (match) {
      hidden.add(match[1].toLowerCase());
      lines[i] = '';
    }
  }
  if (hidden.has('include')) return false;
  cell.source = hidden.has('echo') ? '' : lines.join('\n').replace(/^\n+/, '');
  cell.outputs = hidden.has('output') ? [] : cell.outputs.filter(
    output => !(output.output_type === 'display_data' && output.data && typeof output.data === 'object' && MIME in output.data)
  );
  return true;
}

export function snapshot(source: INotebookContent): INotebookContent {
  const copy = structuredClone(source);
  copy.cells = copy.cells.filter(cell => cell.cell_type !== 'code' || keepCode(cell as ICodeCell));
  return copy;
}
