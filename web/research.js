(() => {
  const panel=$('#research'), results=$('#research-items'), status=$('#research-status');
  const query=$('#research-query'), source=$('#research-source'), file=$('#research-file');
  let data=null, pending=false;
  function draw(){
    if(!data) return;
    const rows=[];
    for(const feed of data.feeds){
      for(const row of feed.items) rows.push({...row,provider:feed.provider,stale:feed.stale});
    }
    for(const topic of data.topics) rows.push({...topic,provider:'My clips',detail:topic.count+' clips'});
    const matches=rows.filter(r=>(!source.value||source.value===r.provider)&&r.title.toLowerCase().includes(query.value.trim().toLowerCase()));
    results.replaceChildren();
    for(const r of matches.slice(0,18)){
      const card=document.createElement('article');
      card.className='record-card';
      const title=document.createElement('h3'), info=document.createElement('p');
      title.textContent=r.title;
      info.textContent=[r.provider,r.stale?'Stale · excluded from drafts':'',r.detail,r.intent,
        r.volume!=null?'Saved volume '+r.volume.toLocaleString():''].filter(Boolean).join(' · ');
      card.append(title,info);
      if(r.source?.startsWith('https://')){
        const a=document.createElement('a');
        a.href=r.source; a.rel='noreferrer';a.target='_blank';a.textContent='Source ↗';
        card.append(a,document.createElement('br'));
      }
      const button=document.createElement('button');
      button.className='button secondary'; button.type='button'; button.textContent='Find footage';
      button.onclick=()=>{
        const library=$('#media-library');
        $('#media-query').value=r.title.split(' · ')[0].slice(0,90);
        library.open=true;
        $('#media-provider').value='NASA video';
        $('#media-provider').dispatchEvent(new Event('change'));
        $('#media-query').focus();
      };
      card.append(button);
      results.append(card);
    }
    status.textContent=matches.length?'Showing '+Math.min(18,matches.length)+' of '+matches.length+' results. Filter by source or keyword.':'No matches. Clear filters, refresh feeds or import a keyword CSV.';
  }
  async function load(action){
    if(pending) return;
    pending=true;
    const buttons=$$('button',panel);
    buttons.forEach(b=>b.disabled=true);
    status.textContent='Checking research…';
    try{
      const payload={action};
      if(action==='import'){
        if(!file.files.length || file.files[0].size>500000) throw new Error('Choose a CSV up to 500 KB.');
        payload.csv=await file.files[0].text();
      }
      data=await api('/api/research',action?json(payload):{});
      const selected=action==='import'?'OpenSEO CSV':source.value;
      if(action==='import') query.value='';
      const providers=new Set([...data.providers,...data.feeds.map(f=>f.provider),'My clips']);
      source.replaceChildren(new Option('All sources',''),...[...providers].map(p=>new Option(p,p,false,p===selected)));
      $('#research-health').textContent=[data.automatic?'Every 6 hours':'Automatic refresh off',...data.feeds.map(f=>f.provider+' · '+(f.error||f.items.length+' items')+(f.fetched?' · saved '+new Date(f.fetched*1000).toLocaleString():''))].join('\n');
      draw();
    }catch(e){status.textContent=e.message;}
    finally{pending=false;buttons.forEach(b=>b.disabled=false);}
  }
  panel.ontoggle=()=>{if(panel.open)load();};
  $('#research-refresh').onclick=()=>load('refresh');
  $('#research-import').onclick=()=>load('import');
  query.oninput=source.onchange=draw;

  const dialog=$('#copy-editor'), form=$('form',dialog), fields=form.elements;
  $('#clips-list').addEventListener('click',e=>{
    const id=e.target.closest('[data-copy]')?.dataset.copy;
    if(!id) return;
    const clip=state.clips.find(c=>c.id===id);
    if(!clip) return;
    fields.clip.value=id;
    fields.heading.value=clip.title;
    fields.description.value=clip.description||'';
    fields.keywords.value=JSON.parse(clip.keywords||'[]').join(', ');
    $('#copy-status').textContent='';
    dialog.showModal();
  });
  $('#copy-cancel').onclick=()=>dialog.close();
  form.onsubmit=e=>{
    e.preventDefault();
    busyAction($('button[type=submit]',form),'Saving…',async()=>{
      try{
        await api('/api/post-copy',json({id:fields.clip.value,title:fields.heading.value,description:fields.description.value,
          keywords:fields.keywords.value.split(',').map(k=>k.trim()).filter(Boolean)}));
        dialog.close();
        await refresh();toast('Posting copy saved.');
      }catch(error){$('#copy-status').textContent=error.message;}
    });
  };
})();

(() => {
  const audio=$('#voice-sample'), timing=$('#draft-timing'), output=$('#draft-result');
  let revision=0;
  function invalidate(){
    revision++;
    audio.pause();
    if(audio.src) URL.revokeObjectURL(audio.src);
    audio.removeAttribute('src');
    audio.hidden=true;
    timing.textContent=output.textContent='';
  }
  fields.script.addEventListener('input',invalidate);
  fields.kind.addEventListener('change',invalidate);
  $('#auto-polish').addEventListener('change',invalidate);
  const payload=()=>json({script:fields.script.value,kind:fields.kind.value,humanize:$('#auto-polish').checked});
  $('#hear-draft').onclick=e=>busyAction(e.currentTarget,'Recording…',async()=>{
    const current=revision;
    timing.textContent='Synthesizing a private voice sample…';
    try{
      const response=await fetch('/api/audition',payload());
      if(!response.ok) throw new Error((await response.json()).error||'Voice unavailable.');
      const [seconds,low,high]=JSON.parse(response.headers.get('X-Voice-Timing'));
      const blob=await response.blob();
      if(current!==revision)return;
      if(audio.src) URL.revokeObjectURL(audio.src);
      audio.src=URL.createObjectURL(blob);
      audio.hidden=false;
      timing.textContent='Estimated runtime '+seconds.toFixed(1)+'s · '+(seconds<low?'Add narration':seconds>high?'Shorten narration':'Fits this format')+' ('+low+'–'+high+'s before processing).';
    } catch(error){if(current===revision) timing.textContent=error.message;}
  });
  $('#draft-copy').onclick=e=>busyAction(e.currentTarget,'Analyzing…',async()=>{
    const current=revision;
    try{
      const draft=await api('/api/draft-copy',payload());
      if(current!==revision)return;
      output.textContent=[draft.title,draft.description,draft.keywords.join(' · '),'Final copy follows the actual cut. Edit it in Clips before approval.'].filter(Boolean).join('\n\n');
    }catch(error){if(current===revision)output.textContent=error.message;}
  });
})();
