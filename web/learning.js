(() => {
  const panel=$('#learning-panel'), form=$('#lab-form'), toggle=$('#lab-toggle');
  const message=$('#lab-message'), summary=$('#lab-summary');
  const importer=$('#trypost-import');
  importer.onsubmit=event=>{
    event.preventDefault();
    busyAction($('button',importer),'Loading…',async()=>{
      const status=$('#trypost-status');
      status.textContent='Reading the saved snapshot…';
      try {
        const result=await api('/api/trypost/metrics',json({post:importer.elements.post.value.trim()}));
        form.reset();
        for (const key of ['platform','views','likes','evidence']) form.elements[key].value=result[key]??'';
        status.textContent='Snapshot from '+result.date+'. Choose the matching clip, verify counts and add any missing engagement data before saving.';
        form.elements.clip_id.focus();
      } catch(error) {status.textContent=error.message;}
    });
  };
  let loading=false;
  async function load() {
    if(loading) return;
    loading=true;
    toggle.disabled=true;
    summary.textContent='Checking eligible results…';
    try {
      const r=await api('/api/learning');
      importer.hidden=!r.trypost;
      $('#trypost-info').hidden=r.trypost;
      $('#lab-title').textContent=r.enabled?'Learning from auto cuts':'Learning paused';
      summary.textContent=r.results+' reports · '+(r.comparisons.length?
        'Current leader — '+r.labels[r.leader]:'Gathering evidence. No comparison has enough source videos yet.');
      const metrics={likes:'like rate',held:'3-second retention',completed:'completion'};
      $('#lab-results').replaceChildren(...r.comparisons.map(c=>{
        const el=document.createElement('article');
        el.className='record-card';
        el.textContent=r.labels[c.variant]+' · '+c.platform+' · '+(c.points>0?'+':'')+c.points+' pp in '+metrics[c.metric]+' vs standard ('+c.trial+' vs '+c.control+' sources) · '+c.win_rate+'% beat the control median';
        return el;
      }));
      $('#lab-sync').textContent=!r.sync?'Automatic analytics off. Enter results below.':!r.sync.last?'Awaiting first analytics check.':
        'Last check '+new Date(r.sync.last*1000).toLocaleString()+' · '+r.sync.updated+' updated · '+r.sync.failed+' unavailable';
      toggle.textContent=r.enabled?'Pause learning':'Resume learning';
      toggle.disabled=false;
      toggle.onclick=()=>save({enabled:!r.enabled},toggle);
      const select=form.elements.clip_id, old=select.value;
      select.replaceChildren(new Option(r.clips.length?'Choose an approved cut':'Approve an automatic edit first',''),
        ...r.clips.map(c=>new Option(r.labels[c.variant]+' · '+c.title,c.id,false,c.id===old)));
      $('button[type=submit]',form).disabled=!r.clips.length;
      $('#lab-history').replaceChildren(...r.recent.map(row=>{
        const el=document.createElement('p');
        el.textContent=row.platform+' · '+row.title+' · '+row.views+' views · '+row.origin;
        return el;
      }));
    } catch(e) {summary.textContent=e.message;}
    finally {loading=false;}
  }
  async function save(data,button) {
    button.disabled=true;
    message.textContent='Saving…';
    try {
      await api('/api/learning',json(data));
      if(data.clip_id) form.reset();
      message.textContent='Saved.';
    } catch(e) {message.textContent=e.message;}
    finally {button.disabled=false;await load();}
  }
  form.onsubmit=e=>{
    e.preventDefault();
    const data=Object.fromEntries(new FormData(form));
    for(const k of ['views','likes','held','completed']) data[k]=data[k]===''?null:Number(data[k]);
    data.confirmed=form.elements.confirmed.checked;
    save(data,$('button[type=submit]',form));
  };
  $('#lab-refresh').onclick=load;
  new IntersectionObserver(entries=>{if(entries.some(e=>e.isIntersecting)) load();}).observe(panel);
})();
