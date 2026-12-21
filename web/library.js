(() => {
  const form = $('#media-search'), provider = $('#media-provider'), results = $('#media-results');
  const status = $('#library-status'), query = $('#media-query'), submit = $('button[type=submit]',form);
  let providers = {}, version = 0;
  function previewSound() {
    const audio=$('#sound-preview');
    audio.pause();
    audio.hidden=!fields.effect.value;
    if(audio.hidden) audio.removeAttribute('src');
    else audio.src='/api/library/sound?name='+encodeURIComponent(fields.effect.value);
    audio.load();
  }
  fields.effect.onchange=previewSound;
  $('#sound-preview').onerror=()=>{ if(fields.effect.value) toast('Sound preview unavailable. Refresh the library.',true); };
  function describe() {
    version++;
    results.replaceChildren();
    status.textContent = '';
    const missing = providers[provider.value];
    submit.disabled = !missing || !!missing.length;
    query.required = /NASA|Pexels|Pixabay|Freesound/.test(provider.value);
    $('#provider-note').textContent = missing?.length ? 'Set host secrets first — '+missing.join(', ') :
      query.required ? 'Check the linked source and its commercial use terms before saving. Footage imports up to 90 seconds. Audio imports up to 15 seconds.' :
      'Leave the filter blank for top results. Trends are leads only. Check the source and obtain rights before clipping.';
  }
  async function refreshLibrary() {
    submit.disabled = true;
    status.textContent='Checking source settings…';
    try {
      const data=await api('/api/library');
      providers=data.providers;
      const current=provider.value, effect=fields.effect.value;
      provider.replaceChildren(...Object.keys(providers).map(p=>new Option(p,p,false,p===current)));
      fields.effect.replaceChildren(new Option('No effect',''),...data.sounds.map(s=>new Option(s,s,false,s===effect)));
      previewSound();
      describe();
    } catch(error) { status.textContent=error.message; }
  }
  $('#media-library').ontoggle=event=>{ if(event.target.open) refreshLibrary(); };
  $('#refresh-library').onclick=refreshLibrary;
  provider.onchange=describe;
  function render(row) {
    const card=document.createElement('article'), title=document.createElement('h3');
    card.className='record-card';
    title.textContent=row.title;
    const link=document.createElement('a');
    link.href=row.source; link.target='_blank'; link.rel='noreferrer'; link.textContent='Review source ↗';
    const action=document.createElement('button');
    action.className='button secondary';
    action.type='button';
    card.append(title,link,document.createElement('br'),action);
    if(row.kind==='trend') {
      const video=/^https:\/\/www\.(youtube\.com|twitch\.tv)\//.test(row.source);
      action.textContent=video?'Add to URL stack':'Search NASA footage';
      action.onclick=()=>{
        if (!video) {
          provider.value='NASA video'; query.value=row.title.split(' · ')[0].slice(0,90); describe(); query.focus(); return;
        }
        const links=$('#url-stack').elements.links;
        const list=links.value.split(/\r?\n/).map(s=>s.trim()).filter(Boolean);
        if(list.includes(row.source)||list.length>=10) { status.textContent='Link already added or stack full.'; return; }
        links.value=[...list,row.source].join('\n');
        openPanel('clips','#url-stack');
      };
    } else {
      action.textContent='Save and select '+row.kind;
      action.onclick=async()=>{
        if(!confirm('Have you checked the source and confirmed rights for this use?')) return;
        action.disabled=true;
        status.textContent='Downloading and checking media…';
        try {
          const saved=await api('/api/library/save',json({key:row.key,licensed:true}));
          if(saved.kind==='audio') {
            fields.effect.add(new Option(saved.name,saved.name,true,true));
            previewSound();
          } else {
            if(fields.scene.disabled) {
              scripts[fields.kind.value]=fields.script.value;
              fields.kind.value='Story'; fields.kind.dispatchEvent(new Event('change'));
            }
            await loadFootage();
            fields.scene.value=saved.name;
            if(!fields.scene.value) throw new Error('Saved. Reload footage to select this item.');
            fields.scene.dispatchEvent(new Event('change'));
          }
          action.textContent='Saved';
          status.textContent=saved.name+' selected for your next original.';
        } catch(error) { status.textContent=error.message; action.disabled=false; }
      };
    }
    results.append(card);
  }
  form.onsubmit=async event=>{
    event.preventDefault();
    const id=++version;
    results.replaceChildren(); submit.disabled=true;
    status.textContent='Searching '+provider.value+'…';
    try {
      const rows=await api('/api/library/search',json({provider:provider.value,query:query.value}));
      if(id!==version) return;
      rows.forEach(render);
      status.textContent=rows.length?rows.length+' results':'No matches. Try a broader search.';
    } catch(error) { if(id===version) status.textContent=error.message; }
    finally { if(id===version) submit.disabled=false; }
  };
})();
