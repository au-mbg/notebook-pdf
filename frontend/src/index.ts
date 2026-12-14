import type { INotebookContent } from '@jupyterlab/nbformat';
import type { JupyterFrontEndPlugin } from '@jupyterlab/application';
import { ICommandPalette, Notification } from '@jupyterlab/apputils';
import { IMainMenu } from '@jupyterlab/mainmenu';
import { INotebookTracker, type NotebookPanel } from '@jupyterlab/notebook';
import { KernelMessage } from '@jupyterlab/services';
import { INbConvertExporters } from '@jupyterlite/services';
import { resolvePDF } from './exporter';
import { MIME, snapshot } from './snapshot';

const command = 'notebook-pdf:download';

function failed(path: string, error: unknown) {
  const reason = error instanceof Error ? error.message : String(error);
  Notification.error(
    'PDF export failed for ' + path + '. ' + reason +
    ' Save a copy of the notebook (.ipynb) before reloading. Then retry File → Download PDF (AU).',
    { autoClose: false }
  );
}

// Only live IOPub traffic may request downloads. Reopening stored outputs
// must never trigger one. Match both the originating client and execution.
function watch(panel: NotebookPanel, request: (panel: NotebookPanel) => void) {
  const context = panel.sessionContext;
  const pending = new Map<string, number>();
  const receive = (_: unknown, message: KernelMessage.IMessage) => {
    const parent = message.parent_header;
    if (!parent?.msg_id || parent.session !== context.session?.kernel?.clientId) return;
    const id = parent.msg_id;
    if (KernelMessage.isDisplayDataMsg(message)) {
      const data = message.content.data[MIME] as { version?: number } | undefined;
      if (!data || pending.has(id)) return;
      if (data.version !== 1) {
        failed(panel.context.path, 'Incompatible notebook-pdf frontend and kernel versions.');
        return;
      }
      pending.set(id, window.setTimeout(() => {
        pending.delete(id);
        failed(panel.context.path, 'The export cell did not finish within 60 seconds.');
      }, 60000));
    } else if (pending.has(id) && KernelMessage.isStatusMsg(message) &&
               message.content.execution_state === 'idle') {
      window.clearTimeout(pending.get(id));
      pending.delete(id);
      // Allow the notebook's output handlers to finish processing this execution.
      window.setTimeout(() => {
        if (!panel.isDisposed) request(panel);
      }, 0);
    }
  };
  context.iopubMessage.connect(receive);
  panel.disposed.connect(() => {
    context.iopubMessage.disconnect(receive);
    pending.forEach(timer => window.clearTimeout(timer));
    pending.clear();
  });
}

const plugin: JupyterFrontEndPlugin<void> = {
  id: 'notebook-pdf:bridge',
  autoStart: true,
  requires: [INotebookTracker],
  optional: [INbConvertExporters, IMainMenu, ICommandPalette],
  activate(app, tracker: INotebookTracker, registry: INbConvertExporters | null,
           menu: IMainMenu | null, palette: ICommandPalette | null) {
    // Pandoc/Typst share state. Serialize renders but capture the model now,
    // before waiting for a previous render, switching tabs or saving.
    let queue = Promise.resolve();
    function request(panel: NotebookPanel) {
      const path = panel.context.path.split('/').pop() || 'notebook.ipynb';
      try {
        const metadata = panel.context.contentsModel;
        if (!panel.model || !metadata) throw new Error('Notebook is still opening.');
        const model = { ...metadata, content: snapshot(panel.model.toJSON() as INotebookContent) };
        queue = queue.then(async () => {
          const renderer = await resolvePDF(registry);
          await renderer.export(model, path);
          Notification.success('PDF generated for ' + path + '. Check browser downloads.', { autoClose: 5000 });
        }).catch(error => failed(path, error));
        return queue;
      } catch (error) {
        failed(path, error);
      }
    }

    app.commands.addCommand(command, {
      label: 'Download PDF (AU)',
      isEnabled: () => !!tracker.currentWidget?.model && tracker.currentWidget === app.shell.currentWidget,
      execute: () => tracker.currentWidget && request(tracker.currentWidget)
    });
    menu?.fileMenu.addGroup([{ command }], 50);
    palette?.addItem({ command, category: 'Notebook Operations' });
    const attach = (panel: NotebookPanel) => watch(panel, request);
    tracker.forEach(attach);
    tracker.widgetAdded.connect((_, panel) => attach(panel));
  }
};

export default plugin;
