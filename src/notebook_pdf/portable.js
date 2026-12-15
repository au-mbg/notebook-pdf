
    (() => {
      
      async function embedImages(doc) {
        const cache = await caches.open('notebook-pdf-images-v1');
        for (const cell of doc.cells) {
          if (cell.cell_type !== 'markdown') continue;
          let source = Array.isArray(cell.source) ? cell.source.join('') : cell.source;
          const pattern = /!\[([^\]\n]*)\]\(<?(https?:\/\/[^\s)>]+)>?(\s+(?:"[^"\n]*"|'[^'\n]*'))?\)/g;
          let result = '', offset = 0;
          for (const m of source.matchAll(pattern)) {
            const address = m[2];
            let response;
            try {
              response = await fetch(address, {credentials:'omit', referrerPolicy:'no-referrer'});
              if (!response.ok) throw Error('HTTP '+response.status);
            } catch (e) { response = await cache.match(address); }
            if (!response) throw Error('Cannot retrieve image: '+address+' (connect to the internet and retry)');
            const blob = await response.clone().blob();
            const ext = {'image/png':'png','image/jpeg':'jpg','image/svg+xml':'svg','image/gif':'gif','image/webp':'webp'}[blob.type.split(';')[0]];
            if (!ext) throw Error('Unsupported image type: '+blob.type+' at '+address);
            await cache.put(address,response);
            const data = await new Promise((ok,fail)=>{const reader=new FileReader();reader.onload=()=>ok(reader.result.split(',')[1]);reader.onerror=fail;reader.readAsDataURL(blob);});
            const hash = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',await blob.arrayBuffer())), x=>x.toString(16).padStart(2,'0')).join('');
            const name = 'remote-'+hash+'.'+ext;
            (cell.attachments ||= {})[name] = {[blob.type.split(';')[0]]:data};
            result += source.slice(offset,m.index)+'!['+m[1]+'](attachment:'+name+(m[3]||'')+')';
            offset=m.index+m[0].length;
          }
          cell.source=result+source.slice(offset);
        }
      }

      const ch = new BroadcastChannel('TOKEN');
      const stop = setTimeout(()=>ch.close(),180000);
      ch.onmessage = async e => {
        if (e.data === 'save') {
          const panel=element.closest('.jp-NotebookPanel');
          const save=panel?.querySelector('[data-command="docmanager:save"]');
          console.log('RC3_PANEL',panel?.className, document.activeElement?.closest('.jp-NotebookPanel')===panel);
          if (!panel || !save || !panel.getClientRects().length ||
              document.activeElement?.closest('.jp-NotebookPanel')!==panel) {
            ch.postMessage('inactive'); return;
          }
          save.click(); ch.postMessage('clicked');
        } else if (e.data.startsWith('{')) {

          const {name,doc,bridge,adapter}=JSON.parse(e.data);
          const url = URL.createObjectURL(new Blob([bridge],{type:'text/javascript'}));
          const workerURL = URL.createObjectURL(new Blob([adapter],{type:'text/javascript'}));
          try {
            const {snapshot}=await import(url);
            const clean=snapshot(doc);
            await embedImages(clean);
            const worker = new Worker(workerURL);
            const pdf = await new Promise((ok,fail)=>{
              setTimeout(()=>fail(Error("Renderer timed out")),110000);
              worker.onmessage = ({data})=>data.pdf?ok(data.pdf):fail(Error(data.error));
              worker.onerror = e=>fail(Error(e.message));
              worker.postMessage({doc:clean});
            }).finally(()=>worker.terminate());
            if (!pdf?.length) throw Error("Empty PDF");
            const a=document.createElement('a');
            a.download=name; a.href=URL.createObjectURL(new Blob([pdf],{type:'application/pdf'}));
            document.body.appendChild(a); a.click(); a.remove();
            setTimeout(()=>URL.revokeObjectURL(a.href),30000);
          } catch(e) {ch.postMessage('error:'+String(e));return;}
          finally { URL.revokeObjectURL(url);URL.revokeObjectURL(workerURL); }
          ch.postMessage('sent'); ch.close(); clearTimeout(stop);
        }
      };
      setTimeout(()=>ch.postMessage('ready'),300);
    })();
    