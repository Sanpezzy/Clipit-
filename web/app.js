const $ = (s, root = document) => root.querySelector(s);
const $$ = (s, root = document) => [...root.querySelectorAll(s)];
const state = { sources: [], campaigns: [], clips: [], ledger: [], tasks: [], approvals: [], permissions: [], sourcePermissions: [], submissions: [], uploads: [], reconciliations: [], adapters: [], discoveries: [] };
const money = cents => cents == null ? 'Unavailable' : new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(cents / 100);
const esc = value => String(value ?? '').replace(/[&<>"']/g, ch => ({ '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;' }[ch]));
const date = value => { if (!value) return '—'; const d = new Date(value); return Number.isNaN(+d) ? esc(value) : d.toLocaleString(); };
let toastTimer;
function toast(message,error=false) {
  clearTimeout(toastTimer);
  const el=$(error?'#error-toast':'#toast');
  for (const box of $$('.toast')) {
    box.classList.remove('show');
    box.textContent='';
  }
  el.textContent=message;
  el.classList.add('show');
  toastTimer=setTimeout(()=>el.classList.remove('show'),error?9000:4500);
}

async function api(path, options = {}) {
  let response;
  try {
    response = await fetch(path, options.method ? options : {...options,signal:AbortSignal.timeout(30000)});
  } catch (error) {
    if (options.method) throw new Error('Connection lost. Refresh to check whether the action finished before retrying.');
    throw new Error(error.name==='TimeoutError'?'The server took too long to respond.':'Could not reach CLIPIT. Check your connection.');
  }
  const type = response.headers.get('content-type') || '';
  if (path === '/api/auth/status' && (response.status === 404 || (response.ok && !type.includes('json')))) {
    const reason = response.status === 404 ? '404' : 'expected JSON';
    throw new Error(`CLIPIT cannot reach /api/auth/status (${reason}). Start the Python server from the project root with sh scripts/hosted.sh and route /api/ to it. Then try again.`);
  }
  if ((response.status === 404 && !type.includes('json')) ||
      (response.ok && response.status !== 204 && !type.includes('json'))) {
    const route = path.split('?')[0];
    const reason = response.status === 404 ? '404' : 'expected JSON';
    const error = new Error(`API route ${route} failed (${reason}). Check the hosted API mapping and retry.`);
    error.status = response.status;
    throw error;
  }
  const data = response.status === 204 ? null : type.includes('json') ? await response.json().catch(()=>{throw new Error('The server sent an unreadable response. Refresh to check your changes.');}) : await response.text();
  if (response.status === 401 && path!=='/api/auth/session') {
    signInGate(true);
    $('#auth-error').textContent='Your session expired. Sign in again to resume your work.';
    $('#health-pill').textContent='Sign in required';
  }
  if (!response.ok) { const error=new Error(data?.error || (response.status>=500?'CLIPIT could not complete this request. Check Operations and try again.':`Request failed (${response.status}). Review your entries.`)); error.status=response.status; throw error; }
  return data;
}
const json = data => ({ method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data) });
const originalsForm = $('#original');
const fields = originalsForm.elements;
const examples = {
  "Story 3D": "In a snowy forest, a fox named Finn found a star that had fallen asleep.\nHe whispered, wake up. The little star sneezed so hard that Finn jumped.\nA rabbit named Rue waved from the top of the mountain. She knew the way home.\nFinn and Rue ran through the city, following the last streak of sunset.\nAt the beach, Finn threw the star as high as he could. It fell straight back.\nRue smiled. Maybe it didn't need a push. Maybe it needed a wish.\nFinn closed his eyes and wished that no one would ever feel lost.\n[sky fly star] The star flew into the sky. Then a thousand more lit up beside it.\nBack in the forest, Finn and Rue danced under their very own map of the night.",
  "Pip 3D": "Pip had one job. Ring the harbor bell if a boat got too close to the rocks.\nThere was just one problem. Pip weighed less than a blueberry.\nHe grabbed the rope and pulled with all six ounces of his courage.\nThe bell barely moved. But it made one tiny sound. And someone heard it.\nA hundred fireflies came running. Well, flying. Together, they lit a path all the way home.\nThe captain called Pip a hero. Pip asked for a smaller bell.",
  "Story animation": "The first time I saw my missing sister, she was standing in the woods, wearing my red coat.\nI followed her through the rain to our old house. It had burned down eleven years ago.\nIn the upstairs hallway, a black cat hissed at me. It had two shadows.\nMy sister stood beside the bedroom mirror. She whispered, only one of us can go home.\nIn the mirror, my reflection was smiling. I wasn't. Then it raised one hand.\nThe glass cracked. My reflection stepped out, and the whole room went dark.\nWhen the lights came back, I was trapped behind the glass. I screamed until my throat bled.\nThrough the window, I watched two girls in red coats disappear into the forest.\nLast night, a little boy came into the bedroom. He stood in front of the mirror.\nI tried to warn him. But all I could do was smile, and slowly raise my hand.",
  "Lighthouse animation": "On the night the lighthouse went dark, the smallest firefly in the harbor was still awake.\nPip watched a little red boat drift toward the rocks. He flashed his light, but nobody saw.\nSo he flew up to the empty lantern and tapped a message against the glass. Three short flashes. Then three more.\nAcross the bay, one tiny light answered. Then another. Then the whole forest lifted into the air.\nA thousand fireflies gathered around Pip. Together, they lit a golden path through the waves, all the way home.\nEvery night since, before the lighthouse switches on, the keeper waits for one little flash. And flashes back.",
  Story: "Every midnight, one flower opened on the moon. Tonight, for the first time, a bee arrived. Someone else had planted a garden.",
  'AI explainer': "How does AI recognize a flower? During training, a model learns patterns from examples. When it sees a new photo, it uses those patterns to predict a label."
};
const scripts = {...examples};
function showScript() {
  const threeD = fields.kind.value === 'Story 3D';
  const dynamic = threeD || fields.kind.value === 'Story animation';
  $('#director').hidden=!threeD;
  $('#shot-output').replaceChildren();
  const animated = dynamic || ['Pip 3D','Lighthouse animation'].includes(fields.kind.value);
  fields.scene.disabled = animated;
  $('#retry-footage').hidden = animated || !fields.scene.dataset.failed;
  $('button[type=submit]',originalsForm).disabled = originalsForm.hasAttribute('aria-busy') || (!animated && !fields.scene.value);
  fields.scene.parentElement.hidden = animated;
  fields.evidence.disabled = !animated;
  fields.evidence.required = animated;
  fields.evidence.parentElement.hidden = !animated;
  $('#original a').hidden = animated || fields.scene.value !== 'Bloom • MDN CC0';
  fields.script.maxLength = dynamic ? 1500 : animated ? 1300 : 300;
  fields.script.rows = animated ? 13 : 5;
  fields.script.value = scripts[fields.kind.value];
  $('#original-status').textContent='';
  $('#script-label').textContent = animated ? 'Six lines · 30–60 seconds' : 'Narration · 3–29 seconds';
  if (dynamic) {
    $('#script-label').textContent = 'One minute · 4–12 lines';
    if (threeD) {
      $('#original-note').textContent='One shot per line. Aim for 120–150 English words. Review the cast and locations before rendering. The engine uses a fixed library and carries forward the last character and location.';
      return;
    }
    $('#original-note').textContent = 'One line per shot. Try woods, house, hallway, mirror, city or sea. Cast a girl, boy, stranger, cat or ghost. Use red, blue, green or yellow for coats. Aim for about 140 words.';
    return;
  }
  if (fields.kind.value==='Pip 3D') {
    $('#original-note').textContent = 'Six shots with Pip, a glowing firefly in a red scarf. Write one line each for the lookout, boat, bell pull, surprise, rescue and celebration.';
    return;
  }
  if (animated) {
    $('#original-note').textContent = 'One line per beat. The animation follows a fixed sequence — blackout, boat, signal, swarm, rescue, farewell. Edit the narration to match.';
    return;
  }
  $('#original-note').textContent = fields.kind.value === 'Story' ?
    'Fiction • Edit the sample or write your own story.' :
    'Check facts and sources before approving your explainer.';
}
function resetPreview(){
  const result=$('#preview-result');
  const video=$('video',result);
  if(video.src) URL.revokeObjectURL(video.src);
  video.removeAttribute('src');
  video.load();
  result.hidden=true;
  $('#preview-status').textContent='';
}
fields.script.addEventListener('input',resetPreview);
fields.kind.addEventListener('change',resetPreview);
$('#story-preview').onclick=event=>busyAction(event.currentTarget,'Rendering…',async()=>{
  const script=fields.script.value;
  const status=$('#preview-status');
  const result=$('#preview-result');
  resetPreview();
  status.textContent='Rendering the animation, narration and captions. Keep this tab open for several minutes.';
  try {
    const response=await fetch('/api/story-preview',json({script,humanize:$('#auto-polish').checked}));
    if(!response.ok) throw new Error((await response.json()).error || 'Preview failed.');
    const film=await response.blob();
    if(script!==fields.script.value) return;
    const url=URL.createObjectURL(film);
    $('video',result).src=url;
    $('a',result).href=url;
    result.hidden=false;
    status.textContent='Private preview ready. Download before editing or leaving the page.';
  } catch(error) {
    if(script===fields.script.value) status.textContent=error.message;
  }
});
$('#auto-design').onclick=()=>{
  fields.script.value='[ai] '+fields.script.value.trim().replace(/^\[[^\]\n]+\]\s*/gm,'');
  fields.script.dispatchEvent(new Event('input'));
  fields.script.focus();
  $('#original-status').textContent='Local AI enabled. Preview the shot list or render a private film.';
};
$('#lift-story').onclick=()=>{
  fields.script.value="[lift] Mum built me to run the hotel lift. She made me just tall enough to reach the buttons.\nWhenever my hands shook, she'd tap my chest twice. I'd tap back.\nAfter she died, I kept the lobby light on. Just in case.\nLast night the lift went down past the basement.\nThe doors opened on a hallway full of humming. Mum's song.\nAt the far end stood a broken little machine. It had my face.\nIt tapped twice. I reached out.\nThen I saw the scratch beneath its eye. The one Mum had fixed on me.\nI let it in.\nUpstairs, Mum was waiting. She hugged it and whispered, I finally found the original.\nThe doors closed on me. Going down.";
  fields.script.dispatchEvent(new Event('input'));
  fields.script.focus();
  $('#original-status').textContent='Going Down loaded. Choose Design with local AI to reinterpret the story.';
};
$('#world').onclick=()=>{
  fields.script.value = "[world] Oliver and I played ball under the kitchen table while Dad slept. One bounce meant yes. Two meant no.\nA year after Oliver vanished, his ball rolled through the stove light, dripping river water.\nAcross the orchard, the flood bell rang twice. The last lantern went under.\n\u201cWait till morning,\u201d said the ferryman, \u201cor pay me your voice.\u201d\nI leaned over the rail and said my brother\u2019s name. The water kept it.\nOn the far bank, moonlight caught a blue scarf. I knew that crooked knot. I\u2019d tied it myself.\n\u201cCan you still understand me?\u201d Oliver asked.\nI bounced the ball once.\n\u201cThen who\u2019s that calling me?\u201d\nAcross the river, someone filled our kitchen window.\nIn my voice, she called, \u201cOliver, don\u2019t get on that boat.\u201d";
  fields.script.dispatchEvent(new Event('input'));
  fields.script.focus();
  fields.script.setSelectionRange(0,0);
  $('#original-status').textContent='World loaded. Preview the shots or edit the script.';
};
$('#midnight').onclick=()=>{
  fields.script.value="[midnight rabbit ball] My brother and I invented a language for nights when Dad was asleep.\n[rabbit curious] One bounce meant yes. Two meant no.\n[rabbit throw ball] Last winter I threw our ball into the woods. Oliver went after it.\n[empty ball] Tonight, for the first time in a year, the ball came back.\n[rabbit scared] I asked the dark, Oliver? Is it really you?\n[empty ball] One bounce. I almost ran to him.\n[rabbit scared] Then I asked a question only my brother could answer. Were you wearing your blue scarf?\n[empty ball] Two bounces. A lie. I had tied it around his neck myself.\n[rabbit ghost scared] Then I saw the scarf. On something far too tall to be Oliver.\n[rabbit run] I ran. From inside the ball, Oliver screamed, Don't let him hear you!\n[rabbit scared ball] I whispered, should I take you home?\n[ghost] One bounce. Then, in Dad's voice, the thing whispered, I was never asleep.";
  fields.script.dispatchEvent(new Event('input'));
  fields.script.focus();
  fields.script.setSelectionRange(0,0);
  $('#original-status').textContent='Midnight loaded. Preview the shots or edit the script.';
};
$('#story-plan').onclick=event=>busyAction(event.currentTarget,'Planning…',async()=>{
  const script=fields.script.value;
  const output=$('#shot-output');
  try {
    const shots=await api('/api/story-plan',json({script,humanize:$('#auto-polish').checked}));
    if (script!==fields.script.value) return;
    output.replaceChildren(...shots.map((shot,i)=>{
      const row=document.createElement('p');
      row.textContent=[String(i+1).padStart(2,'0'),shot.setting,shot.actors.map(role=>shot.cast?.[role] || role).join(' + ') || 'empty',shot.action,shot.emotion,
        shot.prop==='none'?'':shot.prop].filter(Boolean).join(' · ');
      return row;
    }));
  } catch(error) {output.textContent=error.message;}
});
fields.script.oninput = () => { $('#shot-output').replaceChildren(); scripts[fields.kind.value] = fields.script.value; };
let rewriteVersion = 0;
function clearRewrite() {
  rewriteVersion++;
  $('#rewrite-review').hidden = $('#undo-edit').hidden = true;
  $('#rewrite-status').textContent = '';
}
fields.kind.addEventListener('change',clearRewrite);
$('#hook-style').onchange=clearRewrite;
fields.script.addEventListener('input',clearRewrite);
$('#auto-polish').onchange = () => { resetPreview(); $('#shot-output').replaceChildren(); };
function setDraft(text) {
  fields.script.value = text;
  fields.script.dispatchEvent(new Event('input'));
}
for (const id of ['clean-script','ai-hook']) {
  const button = $('#'+id);
  button.onclick = () => busyAction(button,'Editing…',async()=>{
    clearRewrite();
    const version = rewriteVersion;
    const script = fields.script.value;
    const kind = fields.kind.value;
    const status = $('#rewrite-status');
    const hook = id==='ai-hook';
    status.textContent = hook ? 'Drafting an opening…' : 'Checking the draft…';
    try {
      const result = await api('/api/humanize',json({script,kind,hook,mode:$('#hook-style').value}));
      if (version!==rewriteVersion || script!==fields.script.value || fields.kind.value!==kind) return;
      if (result.script===script) { status.textContent='No changes suggested.'; return; }
      if (result.script.length>fields.script.maxLength) throw new Error('Suggestion exceeds the script limit. Shorten your draft.');
      $('#rewrite-text').textContent=result.script;
      $('#rewrite-review').hidden=false;
      status.textContent=hook?'Review the opening for names, facts and tone.':'Review the revised narration.';
      $('#apply-edit').onclick=()=>{
        if (script!==fields.script.value || fields.kind.value!==kind) return clearRewrite();
        setDraft(result.script);
        $('#undo-edit').hidden=false;
        $('#undo-edit').onclick=()=>{ $("#auto-polish").checked=false; setDraft(script); fields.script.focus(); };
        status.textContent='Edit applied.';
        fields.script.focus();
      };
      $('#discard-edit').onclick=()=>{ clearRewrite(); $('#auto-polish').checked=false; $('#auto-polish').onchange(); fields.script.focus(); };
    } catch(error) { if(version===rewriteVersion) status.textContent=error.message; }
  });
}
fields.kind.onchange = showScript;
showScript();
$('#start-original').onclick = () => openPanel('discover', '#original');
$('#retry-footage').onclick=loadFootage;
let footageVersion=0;
async function loadFootage() {
  const version=++footageVersion;
  $('#retry-footage').hidden=true;
  const select = fields.scene;
  if (!select.value) select.replaceChildren(new Option('Loading footage…',''));
  try {
    const scenes = await api('/api/footage');
    if (version!==footageVersion) return;
    if (!scenes.length) throw new Error('No footage available. Add footage or select an animation.');
    delete select.dataset.failed;
    const current = select.value;
    select.replaceChildren(...scenes.map(scene => new Option(scene,scene,false,scene===current)));
    const sourceLink = $("#original a");
    select.onchange = () => { sourceLink.hidden = select.disabled || select.value !== "Bloom • MDN CC0"; };
    select.onchange();
  } catch (error) {
    if (version!==footageVersion) return;
    select.dataset.failed='true';
    select.replaceChildren(new Option('Footage unavailable',''));
    $('#retry-footage').hidden=select.disabled;
    if (!select.disabled) toast(error.message,true);
  } finally {
    if (version===footageVersion && !originalsForm.hasAttribute('aria-busy'))
      $('button[type=submit]',originalsForm).disabled=!select.disabled && !select.value;
  }
}
originalsForm.onsubmit = async event => {
  event.preventDefault();
  const status = $('#original-status');
  const button = $('button[type=submit]', originalsForm);
  if (button.disabled) return;
  originalsForm.setAttribute('aria-busy','true');
  button.disabled = true;
  status.textContent = fields.scene.disabled?'Narrating and animating your script…':'Recording voice and fitting footage…';
  try {
    const result = await api('/api/originals', json({...Object.fromEntries(new FormData(originalsForm)),humanize:$('#auto-polish').checked}));
    status.textContent = 'Created • Pending rights review in Operations';
    await refresh();
    openPanel('operations','#permissions-list');
    const approval = document.querySelector('[data-auto-cut="'+result.permission_id+'"]');
    approval?.scrollIntoView({block:'center'});
    toast('Narration ready. Review the footage rights before Auto cut.');
  } catch (error) { status.textContent = error.message; }
  finally { originalsForm.removeAttribute('aria-busy'); button.disabled = !fields.scene.disabled && !fields.scene.value; }
};
const val = (form, key) => new FormData(form).get(key);
function setPage(name) {
  const known = ['command','discover','clips','distribution','profit','operations','hq'];
  if (!known.includes(name)) name='hq';
  $$('.page').forEach(el => el.classList.toggle('active', el.id === `page-${name}`));
  $$('.nav-link').forEach(el => {
    const active = el.dataset.page === name;
    el.classList.toggle('active', active);
    if (active) el.setAttribute('aria-current', 'page');
    else el.removeAttribute('aria-current');
  });
  $('#page-label').textContent = ({command:'CLIPIT Live',discover:'Discover',clips:'Clips',distribution:'Distribution',profit:'Profit',operations:'Operations',hq:'Employees HQ'})[name];
  if (name === 'discover' && state.loaded && $('#auth-gate').hidden) loadFootage();
  if (location.hash !== `#${name}`) history.replaceState(null,'',`#${name}`);
  window.scrollTo(0,0);
}
function go(name) {
  setPage(name);
  focusTarget($('.page.active h1'));
}
$('.skip-content').onclick=event=>{event.preventDefault();focusTarget($('.page.active h1'));};
$('.brand').onclick=event=>{event.preventDefault();go('hq');};
function emptyOrCards(el, html) { el.innerHTML = html || ''; }
function renderMetrics(summary) {
  $('#m-revenue').textContent=money(summary.revenue_cents); $('#m-costs').textContent=money(summary.expenses_cents+summary.fees_cents);
  $('#m-profit').textContent=money(summary.profit_cents); $('#m-clips').textContent=summary.counts.clips;
  $('#p-revenue').textContent=money(summary.revenue_cents); $('#p-expenses').textContent=money(summary.expenses_cents);
  $('#p-fees').textContent=money(summary.fees_cents); $('#p-profit').textContent=money(summary.profit_cents); $('#p-payouts').textContent=money(summary.payouts_cents);
  $('#p-pending-payouts').textContent=`Pending: ${money(summary.pending_payout_cents)}`;
}
function renderSourcePermissionsList(container) {
  if (!container) return;
  container.innerHTML = state.sourcePermissions.length ? state.sourcePermissions.map(p => {
    const status = p.effective_status || p.status;
    const tagClass = status === 'approved' ? 'green' : ['pending', 'unknown', 'restricted', 'expired'].includes(status) ? 'orange' : '';
    const evidence = [
      p.evidence_url ? `<a href="${esc(p.evidence_url)}" target="_blank" rel="noreferrer">Evidence URL</a>` : '',
      p.evidence_text ? esc(p.evidence_text) : ''
    ].filter(Boolean).join(' · ') || 'No evidence recorded';
    return `<div class="record-row"><div class="record-main"><h3>${esc(p.source_name || p.source_id)} · ${esc(p.permission_type.replaceAll('_', ' '))} <span class="tag ${tagClass}">${esc(status)}</span></h3><p>Creator: ${esc(p.creator)} · Captured ${date(p.captured_at)}${p.expires_at ? ` · Expires ${date(p.expires_at)}` : ''}<br>${evidence}</p></div>${p.status === 'pending' ? `<div class="record-actions"><button class="button secondary" data-source-permission-decision="rejected" data-id="${esc(p.id)}">Reject</button><button class="button primary" data-source-permission-decision="approved" data-id="${esc(p.id)}" ${p.permission_type === 'unknown' ? 'disabled title="Unknown rights cannot be approved"' : ''}>Approve</button></div>` : ''}</div>`;
  }).join('') : '<div class="empty-state">No source discovery permissions recorded yet.</div>';
  $$('[data-source-permission-decision]', container).forEach(btn => btn.addEventListener('click', () => busyAction(btn,'Saving…',()=>decideSourcePermission(btn.dataset.id, btn.dataset.sourcePermissionDecision))));
}
function renderDiscover() {
  $('#campaign-source').innerHTML='<option value="">Unknown — choose source</option>'+state.sources.map(s=>`<option value="${esc(s.id)}">${esc(s.name)} · rights ${esc(s.rights_status||'unknown')}</option>`).join('');
  $('#source-permission-source').innerHTML='<option value="">Choose a recorded source</option>'+state.sources.map(s=>`<option value="${esc(s.id)}">${esc(s.name)} (${esc(s.kind)})</option>`).join('');
  $('#campaign-rights-source').innerHTML='<option value="">Choose a recorded source</option>'+state.sources.map(s=>`<option value="${esc(s.id)}">${esc(s.name)} · rights ${esc(s.rights_status||'unknown')}</option>`).join('');
  $('#campaign-rights-asset').innerHTML='<option value="">Choose an uploaded asset</option>'+state.uploads.map(u=>`<option value="${esc(u.id)}">${esc(u.filename)} · asset rights ${esc(u.rights_status)}</option>`).join('');
  $('#ledger-campaign').innerHTML='<option value="">No campaign</option>'+state.campaigns.map(c=>`<option value="${esc(c.id)}">${esc(c.name)}</option>`).join('');
  $('#clip-campaign').innerHTML='<option value="">No campaign</option>'+state.campaigns.filter(c=>c.status==='accepted').map(c=>`<option value="${esc(c.id)}">${esc(c.name)} · ${esc(c.eligibility?.status||'unknown')}</option>`).join('');
  const cards=[...state.campaigns.map(c=>{const eligibility=c.eligibility||{status:'unknown',reasons:[]};const codes=eligibility.reasons.map(r=>r.code);const budgetException=eligibility.status==='ineligible'&&codes.length&&codes.every(code=>code==='budget_exceeded');const reasons=eligibility.reasons.map(r=>r.message).join(' · ')||'Recorded information is complete; campaign still requires human acceptance.';return `<article class="record-card"><span class="tag ${eligibility.status==='eligible'?'green':'orange'}">CAMPAIGN · ${esc(eligibility.status.toUpperCase())}</span><h3>${esc(c.name)}</h3><p>${esc(c.platform||'Platform: UNKNOWN')} · ${esc(c.creator||'Creator: UNKNOWN')} · ${esc(c.status)}<br>Source: ${esc(state.sources.find(s=>s.id===c.source_id)?.name||'UNKNOWN')} · Rate: ${money(c.rate_cents)} (${esc(c.rate_basis||'UNKNOWN')}) · Maximum: ${money(c.max_budget_cents)}<br>Minimum payout: ${money(c.minimum_payout_cents)} · Required views: ${c.required_views??'UNKNOWN'} · Deadline: ${date(c.deadline_at)}<br>Rules review: ${esc(c.rules_review_status||'unknown')}<br>${esc(reasons)}</p><div class="record-actions"><button class="button secondary" data-edit-campaign="${esc(c.id)}">Complete details</button>${c.status!=='accepted'&&c.status!=='acceptance_pending'&&!['approved','pending'].includes(c.rules_review_status)?`<button class="button secondary" data-review-campaign="${esc(c.id)}">Review structured rules</button>`:''}${eligibility.status==='eligible'&&c.status!=='accepted'&&!c.acceptance_pending?`<button class="button primary" data-accept-campaign="${esc(c.id)}">Request acceptance approval</button>`:''}${budgetException?`<button class="button secondary" data-exception-campaign="${esc(c.id)}">Request budget exception review</button>`:''}</div></article>`}),...state.sources.map(s=>`<article class="record-card"><span class="tag ${s.authorized?'green':'orange'}">SOURCE · ${esc((s.rights_status||'unverified').toUpperCase())}</span><h3>${esc(s.name)}</h3><p>${esc(s.kind)} · ${esc(s.status)}${s.url?`<br><a href="${esc(s.url)}" target="_blank" rel="noreferrer">${esc(s.url)}</a>`:''}<br>${esc(s.notes)}</p></article>`)].join('');
  emptyOrCards($('#discover-list'),cards);
  $('#discovery-list').innerHTML=state.discoveries.length?[...state.discoveries].sort((a,b)=>
    Number(!!b.can_process)-Number(!!a.can_process) ||
    (b.score?.profit_per_production_hour_cents ?? -Infinity)-(a.score?.profit_per_production_hour_cents ?? -Infinity)
  ).map(d=>{
    const permStatus=d.permission_status||'unknown';
    const procStatus=d.processing_status||'rights_review';
    const inputs=d.score?.inputs||{};
    const scoreNote=d.score&&d.score.expected_net_profit_cents!=null?`<br>Score: net ${money(d.score.expected_net_profit_cents)} · ${money(d.score.profit_per_production_hour_cents)}/hr · risk-adjusted ${money(d.score.risk_adjusted_earnings_cents)}`:'';
    return `<article class="record-card"><span class="tag ${d.can_process?'green':'orange'}">${esc(permStatus.replaceAll('_',' ').toUpperCase())}</span> <span class="tag ${procStatus==='approved_for_processing'?'green':'orange'}">${esc(procStatus.replaceAll('_',' ').toUpperCase())}</span>${d.can_monetize?' <span class="tag green">CAMPAIGN MONETIZATION</span>':''}<h3>${esc(d.title)}</h3><p>${esc(d.source_name)} · ${esc(d.source_kind)} · ${date(d.published_at||d.discovered_at)}<br>${esc(d.summary||'No description in feed')}${scoreNote}</p><a href="${esc(d.url)}" target="_blank" rel="noopener noreferrer">Open original</a><form class="form-grid top-gap" data-discovery-score="${esc(d.id)}"><label>Earnings (cents)<input name="expected_earnings_cents" type="number" min="0" step="1" required value="${esc(inputs.expected_earnings_cents??'')}" placeholder="e.g. 5000"></label><label>Cost (cents)<input name="production_cost_cents" type="number" min="0" step="1" required value="${esc(inputs.production_cost_cents??0)}"></label><label>Reliability (0–1)<input name="campaign_reliability" type="number" min="0" max="1" step="0.05" required value="${esc(inputs.campaign_reliability??0.8)}"></label><label>Hours<input name="production_hours" type="number" min="0.1" max="10000" step="any" required value="${esc(inputs.production_hours??1)}"></label><div class="span-2 record-actions"><button class="button secondary" type="submit">Score opportunity</button><button class="button primary" type="button" data-approve-discovery="${esc(d.id)}" ${procStatus==='approved_for_processing'?'disabled':''}>${procStatus==='approved_for_processing'?'Processing approved':'Approve processing'}</button></div></form><p class="muted">Discovery records metadata only. No media is downloaded or processed automatically.</p></article>`;
  }).join(''):'<div class="empty-state">No feed items yet. Add an HTTPS RSS or YouTube channel feed, then run discovery.</div>';
  renderSourcePermissionsList($('#source-permissions-list'));
  $('#adapter-list').innerHTML=state.adapters.map(a=>`<article class="record-card"><span class="tag ${a.manual_entry?'green':'orange'}">${a.status==='available'?'AVAILABLE':'NOT CONNECTED'}</span><h3>${esc(a.label)}</h3><p>${a.manual_entry?'Manual entry is available.':'Provider adapter slot is registered; no account or API is connected.'}<br>Automatic discovery: ${a.discovery_enabled?'available':'disabled'}</p></article>`).join('');
  $('#ops-sources').innerHTML=state.sources.length?state.sources.map(s=>`<div class="record-row"><div class="record-main"><h3>${esc(s.name)}</h3><p>${esc(s.kind)} · Rights ${esc(s.rights_status||'unverified')} · ${esc(s.status)}</p></div><span class="tag ${s.authorized?'green':'orange'}">${esc((s.rights_status||'unverified').toUpperCase())}</span></div>`).join(''):'<div class="empty-state">No sources recorded yet.</div>';
  $$('[data-discovery-score]').forEach(form=>form.addEventListener('submit',e=>{e.preventDefault();busyAction($('button',form),'Scoring…',()=>scoreDiscovery(form.dataset.discoveryScore,form));}));
  $$('[data-approve-discovery]').forEach(btn=>btn.addEventListener('click',()=>busyAction(btn,'Approving…',()=>approveDiscoveryProcessing(btn.dataset.approveDiscovery))));
  $$('[data-accept-campaign]').forEach(button=>button.addEventListener('click',()=>busyAction(button,'Requesting…',()=>requestCampaignAcceptance(button.dataset.acceptCampaign))));
  $$('[data-exception-campaign]').forEach(button=>button.addEventListener('click',()=>busyAction(button,'Requesting…',()=>requestCampaignException(button.dataset.exceptionCampaign))));
  $$('[data-edit-campaign]').forEach(button=>button.addEventListener('click',()=>busyAction(button,'Updating…',()=>completeCampaignDetails(button.dataset.editCampaign))));
  $$('[data-review-campaign]').forEach(button=>button.addEventListener('click',()=>busyAction(button,'Saving…',()=>reviewCampaignRules(button.dataset.reviewCampaign))));
}
function renderClips() {
  $('#clip-source').innerHTML='<option value="">Choose an uploaded video</option>'+state.uploads.map(u=>`<option value="${esc(u.id)}" ${u.rights_status!=='approved'?'disabled':''}>${esc(u.filename)} · ${(u.bytes/1024/1024).toFixed(1)} MB · ${u.metadata?`${Number(u.metadata.duration_seconds).toFixed(1)}s ${u.metadata.width}×${u.metadata.height}`:'metadata unavailable'}${u.transcribed?' · captions ready':''} · rights ${esc(u.rights_status)}</option>`).join('');
  $('#submission-clip').innerHTML='<option value="">Choose a clip</option>'+state.clips.map(c=>`<option value="${esc(c.id)}">${esc(c.title)} · ${esc(c.status)}</option>`).join('');
  const rows=state.clips.map(c=>`<article class="record-row"><div class="record-main"><h3>${esc(c.title)} <span class="tag ${c.status==='approved'?'green':c.status==='failed'||c.status==='blocked'?'orange':''}">${esc(c.status.replaceAll('_',' '))}</span></h3><p>${c.highlight_score!=null?'Highlight '+Number(c.highlight_score)+'/100 · ':''}Source: ${esc(c.source_name)} · ${Number(c.start_seconds).toFixed(1)}s–${Number(c.end_seconds).toFixed(1)}s · Moment ${Number(c.moment_seconds).toFixed(1)}s<br>Quality check: ${esc(c.quality)}${c.caption?`<br>Manual caption override: ${esc(c.caption)}`:''}${c.error?`<br>${['manual_check','passed'].includes(c.quality)?'Review note':'Error'}: ${esc(c.error)}`:''}</p>${c.description?`<p class="seo-description">${esc(c.description)}</p>`:''}${c.keywords?`<p>${JSON.parse(c.keywords).map(k=>esc(k)+(JSON.parse(c.signals||'{}')[k]?' ('+esc(JSON.parse(c.signals)[k])+')':'')).join(' · ')}</p>`:''}${c.output_path?`<video class="preview" controls preload="metadata" aria-label="Preview ${esc(c.title)}" src="/media/${encodeURIComponent(c.id)}"><track kind="captions" src="/media/${encodeURIComponent(c.id)}.vtt" srclang="${esc(state.uploads.find(u=>u.id===c.source_path.split('/').pop())?.transcript_language||'en')}" label="Captions" ${c.error?.includes('Captions embedded')?'':'default'}></video>`:''}</div><div class="record-actions">${c.status==='needs_review'?`<button class="button secondary" data-copy="${esc(c.id)}">Edit posting copy</button>`:''}${c.status==='approved' && c.quality==='passed' ? `<button class="button primary" data-prepare="${esc(c.id)}">Prepare delivery</button>` : ''}${!['approved','queued'].includes(c.status)?`<button class="button secondary" data-render="${esc(c.id)}">${c.output_path?'Re-render':'Render vertical'}</button>`:''}${c.output_path&&c.quality==='passed'&&c.status==='needs_review'?`<button class="button primary" data-approve="${esc(c.id)}">Approve after preview</button>`:''}</div></article>`).join('');
  $('#clips-list').innerHTML=rows;
  monitorPreviews();
  $$('[data-prepare]').forEach(btn=>btn.addEventListener('click',()=>prepareDelivery(btn.dataset.prepare)));
  $$('[data-render]').forEach(btn=>btn.addEventListener('click',()=>busyAction(btn,'Queueing…',()=>render(btn.dataset.render))));
  $$('[data-approve]').forEach(btn=>btn.addEventListener('click',()=>busyAction(btn,'Approving…',()=>approve(btn.dataset.approve))));
}
function renderDistributionRequests() {
  renderSeasons();
  const form = $('#distribution-request-form');
  const clips = form.elements.clip_id;
  const selected = clips.value;
  clips.innerHTML = '<option value="">Choose a reviewed clip</option>' + state.clips
    .filter(clip => clip.status === 'approved' && clip.quality === 'passed')
    .map(clip => `<option value="${esc(clip.id)}">${esc(clip.title)}</option>`).join('');
  if ([...clips.options].some(option => option.value === selected)) clips.value = selected;
  renderDistributionPermissions();
  for (const el of $$('[data-target]', form)) {
    const target = state.targets[el.dataset.target];
    el.textContent = target ? [target.profile,target.page].filter(Boolean).join(' · ') : 'Local only';
  }
  form.elements.publish_publicly.checked=false;
  updateDeliveryMode();
  const list = $('#distribution-request-list');
  const labels = {local:'Local plan',scheduled:'Scheduled',paused:'Paused',accepted:'Accepted by provider',unconfirmed:'Check provider',sending:'Sending',blocked: 'Blocked', not_connected: 'Not connected', cancelled: 'Cancelled'};
  list.innerHTML = [...state.distributionRequests].sort((a,b)=>Number(!!a.cancelled_at)-Number(!!b.cancelled_at) || Date.parse(a.scheduled_at)-Date.parse(b.scheduled_at)).map(request => `
    <article class="record-row">
      <div class="record-main"><h3>${esc(request.clip_title)} · ${esc(request.platform)}</h3>
        <p>${date(request.scheduled_at)} · ${esc(labels[request.status] || request.status)}</p>
        <p>${esc(request.reason)} ${esc(request.receipt)}</p></div>
      ${!['cancelled','accepted','sending','unconfirmed'].includes(request.status) ? `<button class="button secondary" data-cancel-distribution="${esc(request.id)}">Cancel request</button>` : ''}
    </article>`).join('');
  $$('[data-cancel-distribution]', list).forEach(button => button.addEventListener('click', async () => {
    button.disabled=true;
    button.textContent='Cancelling…';
    try {
      await api(`/api/distribution-requests/${encodeURIComponent(button.dataset.cancelDistribution)}/cancel`, json({}));
      await refresh();
      toast('Publishing request cancelled.');
    } catch (error) { toast(error.message, true); }
    finally { button.disabled=false; button.textContent='Cancel request'; }
  }));
}
function renderDistributionPermissions() {
  const form = $('#distribution-request-form');
  const clip = state.clips.find(item => item.id === form.elements.clip_id.value);
  const assetId = clip?.source_path?.split('/').pop();
  const picker = form.elements.permission_id;
  const selected = picker.value;
  picker.innerHTML = '<option value="">Choose an approved rights record</option>' + state.permissions
    .filter(permission => assetId && permission.asset_id === assetId && permission.effective_status === 'approved')
    .map(permission => `<option value="${esc(permission.id)}">${esc(permission.scope)}</option>`).join('');
  if ([...picker.options].some(option => option.value === selected)) picker.value = selected;
}
function renderLedger() {
  $('#ledger-list').innerHTML=state.ledger.map(e=>`<article class="record-row"><div class="record-main"><h3>${esc(e.kind.toUpperCase())} · ${money(e.amount_cents)} <span class="tag">${esc(e.status)}</span> <span class="tag ${e.record_type==='simulated'?'orange':e.verification==='verified'?'green':''}">${esc(e.record_type==='legacy'?'LEGACY · UNVERIFIED':`${e.record_type} · ${e.verification}`)}</span></h3><p>${date(e.occurred_at)}${e.reference?` · Ref ${esc(e.reference)}`:''}${e.evidence_url?` · <a href="${esc(e.evidence_url)}" target="_blank" rel="noreferrer">Evidence</a>`:''}${e.notes?`<br>${esc(e.notes)}`:''}</p></div><div class="record-actions">${e.kind==='payout'&&e.record_type==='actual'&&e.verification==='verified'&&e.status==='paid'?`<button class="button secondary" data-reconcile="${esc(e.id)}">Reconcile</button>`:''}<span class="tag">${esc(e.currency)}</span></div></article>`).join('');
  $$('[data-reconcile]').forEach(btn=>btn.addEventListener('click',()=>busyAction(btn,'Reconciling…',()=>reconcile(btn.dataset.reconcile))));
  $('#reconciliations-list').innerHTML=state.reconciliations.map(r=>`<article class="record-row"><div class="record-main"><h3>Payout · <span class="tag ${r.status==='matched'?'green':r.status==='variance'?'orange':''}">${esc(r.status)}</span></h3><p>Expected: ${money(r.expected_cents)} · Received: ${money(r.received_cents)} · Difference: ${money(r.difference_cents)}${r.notes?`<br>${esc(r.notes)}`:''}<br>${date(r.created_at)}</p></div></article>`).join('');
}
async function reconcile(payout_id) {
  try { const result=await api('/api/reconciliations',json({payout_id})); await refresh(); toast(`Reconciliation: ${result.status}.`); }
  catch(e){toast(e.message,true);}
}
function renderYouTubeConnection(connection) {
  const labels = {not_connected: 'Not connected', unconfirmed: 'Unconfirmed', connected: 'Connected', expired: 'Expired', error: 'Error'};
  const parts = [labels[connection.status] || 'Unknown', connection.detail];
  if (connection.channel_id) parts.push(`Channel ${connection.channel_id}`);
  if (connection.checked_at) parts.push(`Last checked ${date(connection.checked_at)}`);
  $('#youtube-connection').textContent = parts.join(' · ');
}
const videoJobs = new Set(['detect_moments','transcribe_asset','render_clip','animate_episode']);
$('#hq-manual').onclick=()=>$('#add-task').click();
$('#hq-policy').onclick=event=>busyAction(event.currentTarget,'Saving…',async()=>{
  try {
    const next=!state.autoEdit;
    await api('/api/hq/policy',json({auto_edit:next}));
    await refresh();
    toast(next?'New standalone approvals will start editing.':'Auto edit paused for future approvals.');
  } catch(error) { toast(error.message,true); }
}).finally(()=>updatePolicyButton());
function updatePolicyButton(){
  const b=$('#hq-policy');
  b.textContent=state.autoEdit?'Auto edit on · Pause':'Enable auto edit';
  b.setAttribute('aria-pressed',String(!!state.autoEdit));
  b.disabled=typeof state.autoEdit!=='boolean';
}
function renderLeads(board) {
  const area=$('#hq-leads');
  const key=JSON.stringify(board||{});
  if (area.dataset.version===key) return;
  area.dataset.version=key;
  const drafts=board?.drafts||[];
  $('#hq-applications').hidden=!drafts.length;
  $('#hq-drafts').innerHTML=drafts.map(d=>`<article class="record-row"><div class="record-main"><a href="${esc(d.url)}" target="_blank" rel="noopener noreferrer">${esc(d.url.split('/').pop().replaceAll('-',' '))} ↗</a><p>${esc(d.reason)} · ${date(d.checked*1000)}</p><p>${esc(d.draft)}</p></div></article>`).join('');
  const checks=board?.checks||[], leads=board?.leads||[];
  $('#hq-checks').textContent=checks.map(c=>{
    const status=c.error || (c.checked ? c.matches+' matches' : 'Checking…');
    return c.provider+' · '+status+' · Next check '+date(c.due*1000);
  }).join('  /  ') || 'No source checks recorded yet.';
  area.innerHTML=leads.map(l=>`<article class="record-row">
    <div class="record-main"><h3><a href="${esc(l.url)}" target="_blank" rel="noopener noreferrer">${esc(l.title)} ↗</a></h3>
    <p>${esc(l.provider)} · ${esc(l.pay)} · Listed ${date(l.posted*1000)}</p>
    <p>${esc(l.brief)}</p>${l.plan?`<p><strong>${esc(l.department)} · Scope prepared</strong> ${esc(l.plan)}</p>`:''}</div>
    <div class="record-actions"><button class="button primary small" data-choice="shortlist" data-lead="${esc(l.id)}">Shortlist</button>
    <button class="button secondary small" data-choice="dismiss" data-lead="${esc(l.id)}">Dismiss</button></div></article>`).join('') ||
    '<p class="empty-state">No current matches to review. Only recent listings with stated pay appear here.</p>';
  $$('[data-lead]',area).forEach(btn=>btn.onclick=()=>busyAction(btn,'Saving…',async()=>{
    try {
      const result=await api('/api/hq/leads',json({id:btn.dataset.lead,choice:btn.dataset.choice}));
      await refresh();
      toast(result.task_id?'Review added to job history. No application sent.':'Listing dismissed.');
    } catch(error) {toast(error.message,true);}
  }));
}

function renderHQ(summary) {
  renderLeads(summary.opportunities);
  $('#office-clock').textContent='Scheduler · '+(summary.clock?.engine||'Unavailable')+(summary.clock?.tick?' · Last check '+date(summary.clock.tick*1000):'');
  const motion=$('#office-form option[value=hq_motion]');
  motion.disabled=!summary.motion_ready;
  motion.textContent=summary.motion_ready?'Design · Animated title':'Design · Install HyperFrames to enable';
  state.autoEdit=summary.auto_edit;
  updatePolicyButton();
  $('#hq-status').textContent=$('#team-status').textContent;
  $('#hq-workers').innerHTML=$('#team-workers').innerHTML;
  $('#hq-activity').textContent=$('#team-job').textContent;
  $('#hq-finance').innerHTML=[['Revenue',summary.revenue_cents],['Costs & fees',summary.expenses_cents+summary.fees_cents],
    ['Payouts received',summary.payouts_cents],['Net profit',summary.profit_cents]].map(([name,value])=>
    `<div>${name}<strong>${money(value)}</strong></div>`).join('');
  const select=$('#ledger-job');
  const current=select.value;
  const label=t=>t.kind.replaceAll('_',' ')+' · '+(t.payload?.series?.title||t.payload?.title||t.payload?.asset_id||date(t.created_at))+' · '+t.id.slice(0,8);
  const history=state.tasks.map(t=>{
    const totals=summary.jobs?.[t.id];
    const detail=totals?`Profit ${money(totals.profit)} · Received ${money(totals.payout)}`:'No verified transactions';
    return `<article class="record-row"><div class="record-main"><h3>${esc(label(t))}</h3><p>${esc(t.status)} · ${detail}</p>
      ${t.kind==='review_paid_brief'&&/^https:\/\/(www\.)?(freelancer|remotive)\.com\//.test(t.payload?.url)?`<p><a href="${esc(t.payload.url)}" rel="noopener noreferrer" target="_blank">${esc(t.payload.provider)} ↗</a> · ${esc(t.payload.pay)}</p><p>${esc(t.payload.brief)}</p><p>${esc(t.payload.plan||"")}</p>`:''}
      ${t.kind.startsWith('hq_')&&t.result?.note?`<p class="office-note">${esc(t.result.note)}</p>`:''}
      ${['hq_research','review_paid_brief'].includes(t.kind)?(t.result?.sources||t.payload?.sources||[]).filter(source=>source?.url?.startsWith('https://github.com/')).map(source=>`<a target="_blank" rel="noopener noreferrer" href="${esc(source.url)}">${esc(source.name)} ${esc(source.skill)} ↗</a>`).join(''):''}
      ${t.kind==='hq_motion'&&t.status==='completed'?`<a download href="/api/hq/design/${encodeURIComponent(t.id)}">Download MP4 ↓</a>`:''}
      ${t.error?`<p>${esc(t.error)}</p>`:''}</div><button class="button secondary small" data-job-entry="${esc(t.id)}">Record transaction</button></article>`;
  }).join('')||'<p class="empty-state">Assign your first job above.</p>';
  const box=$('#hq-history');
  if (box.renderedHistory===history) return;
  box.renderedHistory=history;
  box.innerHTML=history;
  select.replaceChildren(new Option('No linked job',''),...state.tasks.map(t=>new Option(label(t),t.id)));
  if (state.tasks.some(t=>t.id===current)) select.value=current;
  $$('[data-job-entry]').forEach(b=>b.onclick=()=>{
    select.value=b.dataset.jobEntry;
    openPanel('profit','#ledger-panel');
    $('#ledger-form [name=amount_cents]').focus();
  });
}

function renderTeam(summary) {
  const team=summary.supervisor;
  const pending=state.tasks.filter(t=>videoJobs.has(t.kind) && ['running','queued'].includes(t.status));
  const running=pending.find(t=>t.status==='running');
  $('#team-status').textContent=team?.monitoring?'Monitoring workers':'Supervisor unavailable';
  $('#team-profit').textContent=money(summary.profit_cents)+' verified profit';
  $('#team-workers').innerHTML=(team?.workers||[]).map(w=>
    `<div class="health-row"><span>${esc(w.name)}</span><b class="${w.running?'state-good':'state-warn'}">${w.running?'Running':'Restart pending'}${w.restarts?' · '+w.restarts+' retries':''}</b></div>`).join('');
  $('#team-job').textContent=running?'Working on '+running.kind.replaceAll('_',' ')+' · '+(pending.length-1)+' waiting':
    pending.length?pending.length+' jobs waiting':'No active video jobs';
  const choices=[
    [state.clips.some(c=>c.status==='needs_review'),'Review drafts','clips','#clips-list'],
    [state.permissions.some(p=>p.status==='pending'),'Review rights','operations','#permissions-list'],
    [state.clips.some(c=>c.status==='approved'),'Plan delivery','distribution','#distribution-request-form'],
    [pending.length,'Follow queue','operations','#tasks-list'],
    [true,'Add footage','clips','#upload-form']
  ];
  const [,label,route,panel]=choices.find(c=>c[0]);
  $('#team-action').disabled=false;
  $('#team-action').textContent=label;
  $('#team-action').onclick=()=>openPanel(route,panel);
  renderHQ(summary);
}

function renderTasks() {

  $('#tasks-list').innerHTML=state.tasks.map(t=>`<div class="record-row"><div class="record-main"><h3>${esc(t.kind.replaceAll('_',' '))}${t.payload?.series ? ' · '+esc(t.payload.series.title)+' · Part '+esc(t.payload.series.number) : ''}</h3><p>${esc(t.status)} · ${date(t.created_at)}${t.error?` · ${esc(t.error)}`:''}${t.result?.moments?` · ${t.result.moment_count??t.result.moments.length} candidate moments`:''}${Number.isInteger(t.result?.segment_count)?` · ${t.result.segment_count} speech segments`:''}</p></div><span class="tag ${['queued','running'].includes(t.status)?'orange':t.status==='completed'?'green':''}">${t.kind.startsWith('hq_')?'HQ':videoJobs.has(t.kind)?'VIDEO QUEUE':'MANUAL'}</span>${!t.kind.startsWith('hq_')&&!videoJobs.has(t.kind)&&t.status==='queued'?`<button class="button secondary small" data-finish-task="${esc(t.id)}">Mark done</button>`:''}</div>`).join('');
  $$('[data-finish-task]').forEach(button=>button.onclick=()=>busyAction(button,'Saving…',async()=>{
    try {
      await api('/api/tasks/'+encodeURIComponent(button.dataset.finishTask)+'/complete',json({}));
      await refresh();
      toast('Task completed.');
    } catch(error) { toast(error.message,true); }
  }));
}
function renderOps() {
  renderTasks();
  $('#permissions-list').innerHTML=state.permissions.length?state.permissions.map(p=>`<div class="record-row"><div class="record-main"><h3>${esc(p.source_name||p.asset_id||'Rights request')}${p.source_id&&p.asset_id?` → ${esc(p.asset_id)}`:''} <span class="tag ${p.effective_status==='pending'?'orange':p.effective_status==='approved'?'green':''}">${esc(p.effective_status||p.status)}</span></h3><p>${esc(p.rights_basis.replaceAll('_',' '))} · ${esc(p.scope)}${p.expires_at?` · Expires ${date(p.expires_at)}`:''}${p.evidence_url?` · <a href="${esc(p.evidence_url)}" target="_blank" rel="noreferrer">Evidence</a>`:' · Evidence required'}</p>${p.status==='pending'?`<div class="permission-edit"><input data-permission-scope="${esc(p.id)}" value="${esc(p.scope)}" aria-label="Permission scope" placeholder="Scope of permission"><input data-permission-evidence="${esc(p.id)}" value="${esc(p.evidence_url)}" type="url" aria-label="Permission evidence URL" placeholder="https:// evidence URL"><input data-permission-expiry="${esc(p.id)}" value="${p.expires_at?new Date(p.expires_at).toISOString().slice(0,16):''}" type="datetime-local" aria-label="Permission expiry"><button class="button secondary small" data-save-permission="${esc(p.id)}">Save evidence</button><button class="button secondary small" data-permission-decision="rejected" data-id="${esc(p.id)}">Reject</button><button class="button primary small" data-permission-decision="approved" data-id="${esc(p.id)}" ${!p.evidence_url||!p.scope?'disabled':''}>${state.autoEdit&&p.asset_id&&!p.source_id?'Approve + auto cut':'Approve rights'}</button>${!state.autoEdit&&p.asset_id&&!p.source_id?`<button class="button primary small" data-auto-cut="${esc(p.id)}" ${!p.evidence_url||!p.scope?'disabled':''}>Approve + auto cut</button>`:''}</div>`:''}</div></div>`).join(''):'<div class="empty-state">No permission requests. Uploads remain unavailable for clipping until rights are approved.</div>';
  renderSourcePermissionsList($('#ops-source-permissions'));
  const renewals=state.permissions.filter(p=>['expired','rejected'].includes(p.effective_status||p.status));
  if(renewals.length) $('#permissions-list').insertAdjacentHTML('beforeend',renewals.map(p=>`<div class="record-row"><div class="record-main"><p>${esc(p.source_name||p.asset_id)} · permission ${esc(p.effective_status||p.status)}</p><button class="button secondary small" data-renew-permission="${esc(p.id)}">Request renewed permission</button></div></div>`).join(''));
  $('#approvals-list').innerHTML=state.approvals.map(a=>`<div class="record-row"><div class="record-main"><h3>${esc(a.kind)} <span class="tag ${a.status==='approved'?'green':'orange'}">${esc(a.status)}</span></h3><p>${approvalDescription(a)} · ${date(a.created_at)}</p></div>${a.status==='pending'?`<div class="record-actions"><button class="button secondary" data-decision="rejected" data-id="${esc(a.id)}">Reject</button><button class="button primary" data-decision="approved" data-id="${esc(a.id)}">Approve</button></div>`:''}</div>`).join('');
  $$('[data-decision]').forEach(btn=>btn.addEventListener('click',()=>busyAction(btn,'Saving…',()=>decide(btn.dataset.id,btn.dataset.decision))));
  $$('[data-auto-cut]').forEach(btn=>btn.onclick=()=>busyAction(btn,'Saving…',()=>decidePermission(btn.dataset.autoCut,'approved',true)));
  $$('[data-permission-decision]').forEach(btn=>btn.addEventListener('click',()=>busyAction(btn,'Saving…',()=>decidePermission(btn.dataset.id,btn.dataset.permissionDecision))));
  $$('[data-save-permission]').forEach(btn=>btn.addEventListener('click',()=>busyAction(btn,'Saving…',()=>savePermissionEvidence(btn.dataset.savePermission))));
  $$('[data-renew-permission]').forEach(btn=>btn.addEventListener('click',()=>busyAction(btn,'Requesting…',()=>renewPermission(btn.dataset.renewPermission))));
  $('#submissions-list').innerHTML=state.submissions.map(s=>`<article class="record-row"><div class="record-main"><h3>${esc(s.platform)} · <span class="tag">${esc(s.status.replaceAll('_',' '))}</span></h3><p>${s.status==='prepared'?'Local preparation record only.':`User-confirmed outcome · ${esc(s.confirmation_note||'No note')}`}<br>Views: ${s.views_count??'UNKNOWN'} · Estimated payout: ${money(s.estimated_payout_cents)} · ${date(s.created_at)}${s.evidence_url?` · <a href="${esc(s.evidence_url)}" target="_blank" rel="noreferrer">Evidence</a>`:''}${s.views_evidence_url?` · <a href="${esc(s.views_evidence_url)}" target="_blank" rel="noreferrer">Views evidence</a>`:''}</p></div></article>`).join('');
}
function approvalDescription(approval) {
  if(!approval.kind.startsWith('campaign_'))return esc(approval.details);
  let details={};try{details=JSON.parse(approval.details||'{}');}catch{}
  const evidence=details.rules_url||details.campaign_url;
  const summary=details.reason?`${details.campaign||'Campaign'}: ${details.reason}`:details.review||`${details.campaign||'Campaign'} · ${details.platform||'Platform unknown'} · ${details.creator||'Creator unknown'}`;
  const numeric=details.maximum_budget_cents!=null?`Maximum ${money(details.maximum_budget_cents)} · estimate ${money(details.estimated_payout_cents)}`:details.rate_cents!=null?`Rate ${money(details.rate_cents)} per ${esc(details.rate_basis||'unknown basis')} · maximum ${money(details.maximum_budget_cents)} · minimum payout ${money(details.minimum_payout_cents)} · required views ${details.required_views??'UNKNOWN'}`:'';
  const rules=details.rules?`<br>Rules: <code>${esc(JSON.stringify(details.rules))}</code>`:'';
  const link=evidence?`<br><a href="${esc(evidence)}" target="_blank" rel="noreferrer">Open supplied campaign evidence</a>`:'';
  return `${esc(summary)}${numeric?`<br>${numeric}`:''}${rules}${link}`;
}
function renderActivity() {
  const events=[
    ...state.sources.map(x=>({kind:'Source added',name:x.name,at:x.created_at,icon:'⌕'})),
    ...state.campaigns.map(x=>({kind:'Campaign recorded',name:x.name,at:x.created_at,icon:'◎'})),
    ...state.clips.map(x=>({kind:`Clip ${x.status.replaceAll('_',' ')}`,name:x.title,at:x.created_at,icon:'▣'})),
    ...state.ledger.map(x=>({kind:`${x.kind} recorded · ${money(x.amount_cents)}`,name:x.reference||'Financial ledger',at:x.created_at,icon:'＄'})),
    ...state.submissions.map(x=>({kind:`Submission ${x.status}`,name:x.platform,at:x.created_at,icon:'↗'})),
    ...state.approvals.map(x=>({kind:`Approval ${x.status}`,name:x.kind,at:x.created_at,icon:'⌘'})),
  ].sort((a,b)=>new Date(b.at)-new Date(a.at)).slice(0,6);
  $('#activity-list').innerHTML=events.length?events.map(x=>`<div class="activity-row"><span class="activity-icon">${esc(x.icon)}</span><div><b>${esc(x.kind)}</b><small>${esc(x.name)}</small></div><time>${date(x.at)}</time></div>`).join(''):`<div class="empty-state"><span class="empty-icon">◷</span><b>No activity yet</b><p>Add an authorized source or upload a video to get started.</p><button class="button secondary" data-jump="discover">Explore opportunities</button></div>`;
  $$('#activity-list [data-jump]').forEach(b=>b.addEventListener('click',()=>b.dataset.panel ? openPanel(b.dataset.jump,b.dataset.panel) : go(b.dataset.jump)));
}
let refreshVersion=0;
async function refresh(event) {
  const version=++refreshVersion;
  const manual=event?.type==='click';
  $('#refresh').disabled=true;
  $('#refresh').setAttribute('aria-busy','true');
  $('.main').setAttribute('aria-busy','true');
  workspaceNotice(state.loaded?'Refreshing workspace…':'Loading workspace…');
  try {
    const [health,summary,sources,campaigns,clips,ledger,tasks,approvals,uploads,submissions,reconciliations,adapters,permissions,sourcePermissions,discoveries,distributionRequests,youtubeConnection,targets]=await Promise.all([
      api('/api/health'),api('/api/summary'),api('/api/sources'),api('/api/campaigns'),api('/api/clips'),api('/api/ledger'),api('/api/tasks'),api('/api/approvals'),api('/api/uploads'),api('/api/submissions'),api('/api/reconciliations'),api('/api/adapters'),api('/api/permissions'),api('/api/source-permissions'),api('/api/discoveries'),api('/api/distribution-requests'),api('/api/connections/youtube'),api('/api/publishing')
    ]);
    if (version!==refreshVersion) return;
    const selected = $$('#clip-source,#clip-campaign,#campaign-source,#source-permission-source,#campaign-rights-source,#campaign-rights-asset,#ledger-campaign,#submission-clip').map(el=>[el,el.value]);
    Object.assign(state,{sources,campaigns,clips,ledger,tasks,approvals,uploads,submissions,reconciliations,adapters,permissions,sourcePermissions,discoveries,distributionRequests,targets}); renderMetrics(summary); renderTeam(summary); renderDiscover(); renderClips(); renderDistributionRequests(); renderLedger(); renderOps(); renderYouTubeConnection(youtubeConnection); renderActivity();
    updateQueue();
    for (const [select,value] of selected) {
      if ([...select.options].some(o=>o.value===value && !o.disabled)) select.value=value;
      else if (value) select.dispatchEvent(new Event('change'));
    }
    if (!state.loaded && $('#page-discover').classList.contains('active')) loadFootage();
    state.loaded=true;
    updatePrerequisites();
    workspaceNotice();
    if (manual) toast('Workspace refreshed.');
    const caps=health.capabilities||{};
    $('#health-pill').innerHTML=health.ok?'<i></i> System online':'<i style="background:#d8755b"></i> Storage unavailable';
    $('#health-app').textContent=`● ${caps.application?.state||'unknown'}`; $('#health-app').className=caps.application?.state==='operational'?'state-good':'state-warn';
    $('#health-storage').textContent=`${caps.persistent_storage?.state==='operational'?'●':'○'} ${caps.persistent_storage?.state||'unknown'}`; $('#health-storage').className=caps.persistent_storage?.state==='operational'?'state-good':'state-warn';
    const media=caps.video_rendering;
    $('#health-ffmpeg').textContent=`${health.ffmpeg?'● Installed':'○ Unavailable'}${media?.operational?' · operational':''}`; $('#health-ffmpeg').className=media?.operational?'state-good':health.ffmpeg?'state-warn':'state-muted';
    $('#health-ffprobe').textContent=`${health.ffprobe?'● Installed':'○ Unavailable'}${media?.operational?' · operational':''}`; $('#health-ffprobe').className=media?.operational?'state-good':health.ffprobe?'state-warn':'state-muted';
    const captions=caps.automatic_captions; $('#health-captions').textContent=`${captions?.state||'unavailable'}`; $('#health-captions').className=captions?.state==='operational'?'state-good':captions?.state==='ready'?'state-warn':'state-muted';
    $('#delivery-status').textContent=caps.publishing?.state==='configured'?'Approval required':'Unavailable';
    $('#health-publishing').textContent=`${caps.publishing?.state||'unavailable'}`;
    $('#health-background').textContent=`${caps.background_processing?.state||'unavailable'}`;
  } catch (e) {
    if (version!==refreshVersion) return;
    if (e.status===401) { signInGate(true); workspaceNotice(); }
    else {
      $('#health-pill').textContent='Refresh failed';
      workspaceNotice(e.message+(state.loaded?' Showing the last saved view.':' Workspace data could not load.'),true);
    }
  } finally {
    if (version===refreshVersion) {
      $('#refresh').disabled=false;
      $('#refresh').removeAttribute('aria-busy');
      $('.main').removeAttribute('aria-busy');
      if (manual && document.activeElement===document.body) $('#refresh').focus({preventScroll:true});
    }
  }
}

async function postForm(form,endpoint,mapper) {
  const data=mapper?mapper(new FormData(form)):Object.fromEntries(new FormData(form));
  const messages={
    '/api/sources':'Source saved. Review its permissions in Discover.',
    '/api/source-permissions':'Permission request saved for review.',
    '/api/permissions':'Rights request saved. Review it in Operations.',
    '/api/submissions':'Workflow record saved. Nothing was posted.',
    '/api/ledger':'Entry recorded in the ledger.',
    '/api/campaigns':'Campaign saved. Check eligibility and request acceptance when ready.'
  };
  await busyAction($('button',form),'Saving…',async()=>{
    feedback(form,'Saving…');
    try {
      await api(endpoint,json(data));
      form.reset();
      feedback(form,messages[endpoint],'success');
      await refresh();
    } catch(error) {feedback(form,error.message,'error');}
  });
}
async function watchVideoTask(taskId, onComplete) {
  for(let attempt=0;attempt<600;attempt++) {
    await new Promise(resolve=>setTimeout(resolve,1000));
    try {
      const tasks=await api('/api/tasks'); const task=tasks.find(row=>row.id===taskId);
      if(!task) return toast('This task is no longer in the queue. Refresh Operations to check its status.',true);
      if(['completed','failed','blocked'].includes(task.status)) { await refresh(); if(task.status==='completed') onComplete?.(task); else toast(task.error||`Video task ${task.status}.`,true); return; }
    } catch(error) { if(error.status!==401) toast('Progress updates stopped. Check Operations before starting another job.',true); return; }
  }
  toast('Video task is still queued; check Operations for its status.',true);
}
async function render(id) {
  try { const r=await api(`/api/clips/${encodeURIComponent(id)}/render`,json({})); toast('Rendering queued. You can follow progress in Operations.'); await refresh(); watchVideoTask(r.task_id,()=>toast('Clip rendered and quality checked. Review the preview before approval.')); }
  catch(e){toast(e.message,true);}
}
async function approve(id) {
  try { await api(`/api/clips/${encodeURIComponent(id)}/approve`,json({})); await refresh(); toast('Clip approved for your local workflow.'); }
  catch(e){toast(e.message,true);}
}
async function decide(id,decision) {
  const approval=state.approvals.find(row=>row.id===id);
  const subject=approval?.kind?.startsWith('campaign_')?'campaign rules, exception, or acceptance request':'rights or operations request';
  if(!confirm(`${decision==='approved'?'Approve':'Reject'} this ${subject}? Review its evidence and scope first.`))return;
  try { await api(`/api/approvals/${encodeURIComponent(id)}/decide`,json({decision})); await refresh(); toast(`Request ${decision}.`); }
  catch(e){toast(e.message,true);}
}
async function requestCampaignAcceptance(id) {
  if(!confirm('Request human acceptance of this eligible campaign? This does not sign a contract or authorize publication.'))return;
  try { await api(`/api/campaigns/${encodeURIComponent(id)}/accept`,json({confirmed:true})); await refresh(); toast('Campaign acceptance is pending separate human approval.'); }
  catch(error){toast(error.message,true);}
}
async function requestCampaignException(id) {
  const reason=prompt('Describe the budget-rule exception for a human to review. This cannot waive rights, missing information, or an expired campaign:');
  if(!reason?.trim())return;
  try { await api(`/api/campaigns/${encodeURIComponent(id)}/exceptions`,json({reason:reason.trim()})); await refresh(); toast('Budget exception is pending human review.'); }
  catch(error){toast(error.message,true);}
}
async function completeCampaignDetails(id) {
  const campaign=state.campaigns.find(row=>row.id===id); if(!campaign)return;
  const current={platform:campaign.platform||'',creator:campaign.creator||'',source_id:campaign.source_id||'',external_id:campaign.external_id||'',campaign_url:campaign.campaign_url||'',rate_cents:campaign.rate_cents,max_budget_cents:campaign.max_budget_cents,minimum_payout_cents:campaign.minimum_payout_cents,required_views:campaign.required_views,rate_basis:campaign.rate_basis||'',deadline_at:campaign.deadline_at||'',submission_conditions:campaign.submission_conditions||'',terms:campaign.terms||''};
  const raw=prompt('Update verified campaign facts as JSON. Keep missing facts null or blank; use /rules to replace reviewed rule details.',JSON.stringify(current,null,2));
  if(!raw)return;
  try { const updates=JSON.parse(raw); await api(`/api/campaigns/${encodeURIComponent(id)}/details`,json(updates)); await refresh(); toast('Campaign details updated; eligibility was recalculated.'); }
  catch(error){toast(error.message,true);}
}
async function reviewCampaignRules(id) {
  const campaign=state.campaigns.find(row=>row.id===id); if(!campaign)return;
  const raw=prompt('Enter the structured campaign rules as JSON. Use null for facts that remain unknown.',JSON.stringify(campaign.rules||{},null,2));
  if(!raw)return;
  const rulesUrl=prompt('HTTPS evidence URL for these rules:',campaign.rules_url||campaign.campaign_url||'');
  if(!rulesUrl)return;
  try { const rules=JSON.parse(raw); await api(`/api/campaigns/${encodeURIComponent(id)}/rules`,json({rules,rules_url:rulesUrl})); await refresh(); toast('Rules sent for human evidence review; eligibility remains blocked until approved.'); }
  catch(error){toast(error.message,true);}
}
async function savePermissionEvidence(id) {
  const evidence=$(`[data-permission-evidence="${CSS.escape(id)}"]`).value;
  const scope=$(`[data-permission-scope="${CSS.escape(id)}"]`).value;
  const expiration=$(`[data-permission-expiry="${CSS.escape(id)}"]`).value;
  try { await api(`/api/permissions/${encodeURIComponent(id)}/evidence`,json({evidence_url:evidence,scope,expires_at:expiration?new Date(expiration).toISOString():''})); await refresh(); toast('Rights evidence saved for human review.'); }
  catch(error) { toast(error.message,true); }
}
async function decidePermission(id,decision,auto=false) {
  const item=state.permissions.find(p=>p.id===id);
  if (state.autoEdit && item?.asset_id && !item.source_id) auto=true;
  const message=auto ? 'Approve the recorded rights and start editing? Link imports may produce multiple cuts. Animations keep their full length. Captions require Whisper. Nothing will be posted.' : 'Approve this documented permission for the recorded scope?';
  if(decision==='approved'&&!confirm(message)) return;
  try {
    await api(`/api/permissions/${encodeURIComponent(id)}/decide`,json({decision,auto_cut:auto}));
    await refresh();
    if(!auto) return toast(`Rights request ${decision}.`);
    toast('Auto cut started. Follow the queue in Operations.');
    const task = state.tasks.find(t=>t.kind==='detect_moments' && t.payload?.auto_permission===id);
    if(task) watchVideoTask(task.id, completed=>{
      const renderTask=state.tasks.find(t=>t.kind==='render_clip' && t.payload?.clip_id===completed.result?.clip_id);
      if(renderTask) watchVideoTask(renderTask.id,()=>toast('Auto cut ready for preview in Clips.'));
    });
  } catch(error) { toast(error.message,true); }
}
async function renewPermission(id) {
  try { await api(`/api/permissions/${encodeURIComponent(id)}/renew`,json({})); await refresh(); toast('Renewal request created; clipping remains blocked pending approval.'); }
  catch(error) { toast(error.message,true); }
}
async function decideSourcePermission(id, decision) {
  if (decision === 'approved' && !confirm('Approve this source discovery permission?')) return;
  try { await api(`/api/source-permissions/${encodeURIComponent(id)}/decide`, json({ decision })); await refresh(); toast(`Source discovery permission ${decision}.`); }
  catch (error) { toast(error.message, true); }
}
async function scoreDiscovery(id, form) {
  const fd = new FormData(form);
  const expected_earnings_cents = Number(fd.get('expected_earnings_cents'));
  const production_cost_cents = Number(fd.get('production_cost_cents'));
  if (!Number.isInteger(expected_earnings_cents) || !Number.isInteger(production_cost_cents)) {
    toast('Earnings and cost must be integer USD cents.', true);
    return;
  }
  try {
    const score = await api(`/api/discoveries/${encodeURIComponent(id)}/score`, json({
      expected_earnings_cents,
      production_cost_cents,
      campaign_reliability: Number(fd.get('campaign_reliability')),
      production_hours: Number(fd.get('production_hours')),
    }));
    await refresh();
    toast(`Scored: net ${money(score.expected_net_profit_cents)} (${money(score.profit_per_production_hour_cents)}/hr).`);
  } catch (error) { toast(error.message, true); }
}
async function approveDiscoveryProcessing(id) {
  try {
    await api(`/api/discoveries/${encodeURIComponent(id)}/approve-processing`, json({}));
    await refresh();
    toast('Discovery item approved for processing.');
  } catch (error) {
    await refresh();
    toast(error.message, true);
  }
}
$$('.nav-link').forEach(a=>a.addEventListener('click',e=>{e.preventDefault();go(a.dataset.page);}));
$$('[data-jump]').forEach(b=>b.addEventListener('click',()=>b.dataset.panel ? openPanel(b.dataset.jump,b.dataset.panel) : go(b.dataset.jump)));
window.addEventListener('hashchange',()=>go(location.hash.slice(1)));
$('#refresh').addEventListener('click',refresh);
$('#retry-workspace').onclick=async()=>{await initialize();if ($('#auth-gate').hidden && $('#workspace-notice').hidden) focusTarget($('.page.active h1'));};
$('#source-form').addEventListener('submit',e=>{e.preventDefault();postForm(e.currentTarget,'/api/sources',fd=>({name:fd.get('name'),kind:fd.get('kind'),url:fd.get('url'),authorized:fd.has('authorized'),permission_scope:fd.get('permission_scope'),evidence_url:fd.get('evidence_url'),expires_at:fd.get('expires_at')?new Date(fd.get('expires_at')).toISOString():'',notes:fd.get('notes')}));});
$('#source-permission-form').addEventListener('submit',e=>{e.preventDefault();postForm(e.currentTarget,'/api/source-permissions',fd=>({source_id:fd.get('source_id'),creator:fd.get('creator'),permission_type:fd.get('permission_type'),evidence_url:fd.get('evidence_url'),evidence_text:fd.get('evidence_text'),expires_at:fd.get('expires_at')?new Date(fd.get('expires_at')).toISOString():''}));});
$('#run-discovery').addEventListener('click',async()=>{const button=$('#run-discovery');button.textContent='Checking feeds…';button.disabled=true;try{const report=await api('/api/discoveries/run',json({}));await refresh();toast(`Checked ${report.checked} feeds; found ${report.new_items} new items${report.errors.length?`; ${report.errors.length} feed errors`:''}.`);}catch(e){toast(e.message,true);}finally{button.disabled=false;button.textContent='Check feeds now';}});
$('#campaign-form').addEventListener('submit',async e=>{e.preventDefault();const form=e.currentTarget;const fd=new FormData(form);let rules={};try{rules=fd.get('rules').trim()?JSON.parse(fd.get('rules')):{};}catch{feedback(form,'Enter valid JSON for the rules or leave the field blank.','error');form.elements.rules.focus();return;}if(fd.get('deadline_at'))fd.set('deadline_at',new Date(fd.get('deadline_at')).toISOString());for(const key of ['rate_cents','max_budget_cents','minimum_payout_cents','required_views'])fd.set(key,fd.get(key)===''?'':String(Number(fd.get(key))));const data=Object.fromEntries(fd);data.rules=rules;await postForm(form,'/api/campaigns',()=>data);});
$('#add-campaign-shortcut').addEventListener('click',()=>$('#campaign-form input[name="name"]').focus());
$('#video-file').addEventListener('change',e=>{
  const file=e.target.files[0];
  $('#file-name').textContent=file?.name||'Local upload only · max 500 MB';
  const error=file && (!file.size || file.size>500*1024*1024)?'Choose a nonempty video up to 500 MB.':'';
  e.target.setCustomValidity(error);
  $('#upload-result').textContent=error;
  $('#review-upload').hidden=true;
});
$('#upload-form').addEventListener('submit',async e=>{e.preventDefault();const file=$('#video-file').files[0];if(!file)return;const result=$('#upload-result');if(file.size>500*1024*1024||!file.size){result.textContent='Choose a nonempty video up to 500 MB.';return;}result.textContent='Uploading and validating video…';const button=$('button',e.currentTarget);button.disabled=true;button.textContent='Uploading…';try{const fd=new FormData();fd.append('video',file);fd.append('rights_confirmed',$('#upload-form [name="rights_confirmed"]').checked?'yes':'no');fd.append('rights_basis',val(e.currentTarget,'rights_basis'));fd.append('rights_scope',val(e.currentTarget,'rights_scope'));fd.append('evidence_url',val(e.currentTarget,'evidence_url'));fd.append('expires_at',val(e.currentTarget,'expires_at')?new Date(val(e.currentTarget,'expires_at')).toISOString():'');const uploaded=await api('/api/upload',{method:'POST',body:fd});const m=uploaded.metadata;$('#upload-result').textContent=`${uploaded.filename} · ${(uploaded.bytes/1024/1024).toFixed(1)} MB · ${m.width}×${m.height} · ${Number(m.duration_seconds).toFixed(2)}s · ${m.video_codec}${m.audio_codec?` + ${m.audio_codec}`:''} · ${uploaded.validation} · rights review pending`;$('#upload-form').reset();$('#review-upload').hidden=false;$('#file-name').textContent='Local upload only · max 500 MB';await refresh();toast('Video validated and stored; clipping remains blocked until rights approval.');}catch(err){result.textContent=err.message;toast(err.message,true);}finally{button.disabled=false;button.textContent='Upload and request rights review';}});
$('#campaign-asset-permission-form').addEventListener('submit',e=>{e.preventDefault();postForm(e.currentTarget,'/api/permissions',fd=>({source_id:fd.get('source_id'),asset_id:fd.get('asset_id'),rights_basis:'creator_authorization',scope:fd.get('scope'),evidence_url:fd.get('evidence_url')}));});
$('#clip-form').addEventListener('submit', async event => {
  event.preventDefault();
  const form = event.currentTarget;
  const autoRender = event.submitter?.value === 'render';
  const data = Object.fromEntries(new FormData(form));
  const source = state.uploads.find(u=>u.id === data.source_id);
  if (!source) return toast('Select an approved video.', true);
  const buttons = $$('button', form);
  if (form.dataset.saving) return;
  form.dataset.saving = 'true';
  feedback(form,autoRender?'Saving clip for rendering…':'Saving draft…');
  buttons.forEach(b=>b.disabled=true);
  try {
    const clip = await api('/api/clips', json({
      ...data, source_name: source.filename, campaign_id: data.campaign_id || null,
      moment_seconds: Number(data.moment_seconds), after_seconds: Number(data.after_seconds)
    }));
    form.reset();
    $('#moment-suggestions').replaceChildren();
    await refresh();
    if ($('#page-clips').classList.contains('active')) $('#clips-list').scrollIntoView({block:'center'});
    feedback(form,'Clip saved. See the clip list for its status.','success');
    if (autoRender) await render(clip.id);
    else toast('Draft saved.');
  } catch (error) {
    feedback(form,error.message,'error');
  } finally {
    delete form.dataset.saving;
    buttons.forEach(b=>b.disabled=false);
    updatePrerequisites();
  }
});

let analysisVersion = 0;
async function showMoments(reanalyze=false) {
  const source_id = $('#clip-source').value;
  const campaign_id = $('#clip-campaign').value || null;
  const version = ++analysisVersion;
  const list = $('#moment-suggestions');
  const button = $('#suggest-moments');
  list.replaceChildren();
  button.disabled = !source_id;
  if (!source_id) {
    list.textContent='Select an approved video to inspect suggested moments.';
    if (reanalyze) toast('Select an approved video first.',true);
    return;
  }
  button.disabled = true;
  list.textContent=reanalyze?'Starting analysis…':'Loading saved moments…';
  try {
    let task = state.tasks.find(t=>t.kind==='detect_moments' && t.payload?.asset_id===source_id &&
      (t.payload?.campaign_id || null)===campaign_id && ['queued','running'].includes(t.status));
    if (reanalyze && !task) {
      const queued = await api('/api/discover/moments',json({source_id,campaign_id}));
      task = {id:queued.task_id};
    }
    if (version!==analysisVersion) return;
    if (task) {
      list.textContent = 'Analyzing audio and scene changes…';
      await watchVideoTask(task.id, () => {
        if (version===analysisVersion) showMoments();
      });
      if (version===analysisVersion) list.textContent='Check Operations for the analysis status.';
      return;
    }
    const moments = await api('/api/moments?source_id='+encodeURIComponent(source_id));
    if (version!==analysisVersion) return;
    list.innerHTML = moments.map((m,i)=>`
      <div class="record-row">
        <div class="record-main"><h3>#${i+1} · ${Number(m.seconds).toFixed(2)}s</h3>
          <p>${esc(m.signals.join(' + '))} · Detection score ${Number(m.score).toFixed(2)}</p></div>
        <button type="button" class="button secondary" data-use-moment="${Number(m.seconds)}">Use moment</button>
      </div>`).join('') || 'No saved moments. Run analysis or enter a time below.';
  } catch(error) {
    if (version===analysisVersion) list.textContent=error.message;
  } finally {
    if (version===analysisVersion) button.disabled=!$('#clip-source').value;
  }
}
$('#moment-suggestions').addEventListener('click', event=>{
  const button = event.target.closest('[data-use-moment]');
  if (!button) return;
  const fields = $('#clip-form').elements;
  fields.moment_seconds.value = button.dataset.useMoment;
  fields.title.value = 'Detected moment at '+button.dataset.useMoment+'s';
  fields.title.focus();
});
$('#clip-source').addEventListener('change',()=>{
  $('#clip-form').elements.moment_seconds.value='';
  showMoments();
});
$('#clip-campaign').addEventListener('change',()=>showMoments());
$('#suggest-moments').addEventListener('click',()=>showMoments(true));
$('#submission-status').addEventListener('change',e=>{const needs=e.target.value!=='prepared';$('.evidence-field').classList.toggle('hidden',!needs);$('.confirm-field').classList.toggle('hidden',!needs);$$('.campaign-outcome-field').forEach(el=>el.classList.toggle('hidden',!needs));$('.evidence-field input').required=needs;$('.confirm-field input').required=needs;});
$('#check-youtube').addEventListener('click', async event => {
  const button = event.currentTarget;
  button.disabled = true;
  button.textContent='Checking YouTube…';
  try { renderYouTubeConnection(await api('/api/connections/youtube/check', json({}))); }
  catch (error) { toast(error.message, true); }
  finally { button.disabled = false; button.textContent='Check YouTube'; }
});
function updateDeliveryMode() {
  const form = $('#distribution-request-form');
  const selected = new FormData(form).getAll('platform');
  const live = form.elements.publish_publicly;
  live.disabled = !selected.length || selected.some(name=>!state.targets?.[name]);
  if (live.disabled) live.checked=false;
  $('#delivery-mode').textContent = !selected.length ? 'Choose a destination to see which delivery options are available.' : live.disabled
    ? 'Local plan only. Configure native credentials or an Upload-Post profile for each destination.'
    : 'Check the accounts above and any provider fees before authorizing.';
  $('button[type=submit]',form).textContent = live.checked ? 'Schedule public delivery' : 'Save local plan';
}

$('#distribution-request-form').addEventListener('change', event => {
  const form = event.currentTarget;
  if (event.target.name === 'clip_id') renderDistributionPermissions();
  if (['clip_id','platform','permission_id'].includes(event.target.name)) form.elements.scope_confirmed.checked = false;
  if (event.target.name !== 'publish_publicly') form.elements.publish_publicly.checked = false;
  updateDeliveryMode();
});
$('#distribution-request-form').addEventListener('submit', async event => {
  event.preventDefault();
  const form = event.currentTarget;
  const data = new FormData(form);
  const platforms = data.getAll('platform');
  if (!platforms.length) {feedback(form,'Choose at least one destination.','error');return $('input[name=platform]',form).focus();}
  const live = data.has('publish_publicly');
  const button = $('button[type=submit]',form);
  const clip = state.clips.find(item=>item.id===data.get('clip_id'));
  if (!clip) return toast('Choose an approved clip.',true);
  if (live && !confirm(`Authorize public upload of “${clip.title.slice(0,100)}” to ${platforms.map(p=>p+' · '+state.targets[p].profile).join(', ')} at ${data.get('scheduled_at')} local time? Provider fees may apply.`)) return;
  button.disabled=true;
  feedback(form,'Saving schedule…');
  try {
    await api('/api/distribution-requests', json({
      clip_id: clip.id, platforms, targets:state.targets, publish_publicly:live,
      permission_id: data.get('permission_id'), scope_confirmed: data.has('scope_confirmed'),
      scheduled_at: new Date(data.get('scheduled_at')).toISOString(),
    }));
    form.reset();
    await refresh();
    feedback(form,live ? 'Public delivery scheduled.' : 'Local plan saved. No uploads scheduled.','success');
  } catch (error) { feedback(form,error.message,'error'); }
  finally { button.disabled=false; }
});
$('#submission-clip').addEventListener('change',e=>{const clip=state.clips.find(row=>row.id===e.target.value);const campaign=state.campaigns.find(row=>row.id===clip?.campaign_id);if(campaign)$('#submission-form [name="platform"]').value=campaign.platform||'';});
$('#submission-form').addEventListener('submit',e=>{e.preventDefault();postForm(e.currentTarget,'/api/submissions',fd=>{const clip=state.clips.find(row=>row.id===fd.get('clip_id'));const campaign_id=clip?.campaign_id||null;return {clip_id:fd.get('clip_id'),campaign_id,platform:fd.get('platform'),status:fd.get('status'),evidence_url:fd.get('evidence_url'),confirmed:fd.has('confirmed'),conditions_confirmed:fd.has('conditions_confirmed'),views_count:fd.get('views_count')===''?null:Number(fd.get('views_count')),views_evidence_url:fd.get('views_evidence_url'),confirmation_note:fd.get('confirmation_note')};});});
$('#ledger-form').addEventListener('submit',e=>{e.preventDefault();postForm(e.currentTarget,'/api/ledger',fd=>({kind:fd.get('kind'),amount_cents:fd.get('amount_cents')===''?null:Number(fd.get('amount_cents')),record_type:fd.get('record_type'),verification:fd.get('verification'),status:fd.get('status'),evidence_url:fd.get('evidence_url'),campaign_id:fd.get('campaign_id')||null,task_id:fd.get('task_id')||null,reference:fd.get('reference'),occurred_at:fd.get('occurred_at')?new Date(fd.get('occurred_at')).toISOString():undefined,notes:fd.get('notes')}));});
$('#ledger-form [name="verification"]').addEventListener('change',e=>{$('#ledger-form [name="evidence_url"]').required=e.target.value==='verified';});
$('#ledger-form').addEventListener('reset',()=>setTimeout(()=>{$('#ledger-form [name="evidence_url"]').required=$('#ledger-form [name="verification"]').value==='verified';},0));
$$('[data-open-ledger]').forEach(b=>b.addEventListener('click',()=>{$('#ledger-panel').scrollIntoView({behavior:'smooth'});$('#ledger-form input[name="amount_cents"]').focus();}));
$('#new-approval').addEventListener('click',async()=>{const kind=prompt('Approval type (e.g. rights_exception, licensing, paid_action):');if(!kind)return;const details=prompt('Describe the action and what must be reviewed:');if(!details)return;try{await api('/api/approvals',json({kind,details}));await refresh();toast('Approval request saved as pending.');}catch(e){toast(e.message,true);}});
$('#add-task').addEventListener('click',async()=>{const kind=prompt('Manual task type (e.g. review_clip, check_source, prepare_submission):');if(!kind)return;try{await api('/api/tasks',json({kind,payload:{created_manually:true}}));await refresh();toast('Manual task recorded. Video tasks are processed by the background worker.');}catch(e){toast(e.message,true);}});
async function initialize(afterSignIn = false) {
  try {
    workspaceNotice('Checking workspace access…');
    const session=await api('/api/auth/status');
    if (typeof session?.required !== 'boolean' || typeof session?.authenticated !== 'boolean') {
      throw new Error('Unexpected reply from /api/auth/status. Check that the host routes /api/ to the CLIPIT Python server.');
    }
    $('#logout').hidden=!session.required;
    signInGate(session.required&&!session.authenticated);
    if(session.required&&!session.authenticated){
      if (afterSignIn === true) $('#auth-error').textContent='Sign-in did not persist. Open the preview directly in a new browser tab and sign in there. If this continues, check the hosted owner session.';
      workspaceNotice();$('#health-pill').innerHTML='<i style="background:#e2aa54"></i> Sign in required';return;}
    setPage(location.hash.slice(1) || location.pathname.split('/')[1] || 'hq');
    await refresh();
  } catch(error) { $('#health-pill').textContent='Connection unavailable';workspaceNotice(error.message,true); }
}
$('#auth-form').addEventListener('submit',async event=>{event.preventDefault();const button=$('button',event.currentTarget);button.disabled=true;button.textContent='Signing in…';$('#auth-error').textContent='';try{await api('/api/auth/session',json({token:new FormData(event.currentTarget).get('token')}));$('#auth-form').reset();await initialize(true);if($('#auth-gate').hidden)focusTarget($('.page.active h1'));}catch(error){$('#auth-error').textContent=error.message;$('#auth-form input').focus();}finally{button.disabled=false;button.textContent='Continue';}});
$('#logout').addEventListener('click',async()=>{try{await api('/api/auth/logout',json({}));await initialize();}catch(error){toast(error.message,true);}});
initialize();
$('.eyebrow').textContent=new Intl.DateTimeFormat('en-US',{weekday:'long',month:'long',day:'numeric'}).format(new Date()).toUpperCase()+' · LOCAL SESSION';

$('#stack-review').onclick = () => openPanel('operations','#permissions-list');
$('#url-stack').onsubmit = async event => {
  event.preventDefault();
  const form = event.currentTarget;
  const links = form.elements.links.value.split(/\r?\n/).map(s => s.trim()).filter(Boolean);
  if (!links.length || links.length > 10) return toast('Enter 1–10 video URLs.',true);
  const evidence = form.elements.evidence.value;
  const list = $('#stack-list');
  const rows = links.map((url,i) => {
    const li = document.createElement('li');
    li.textContent = 'Waiting';
    return li;
  });
  list.replaceChildren(...rows);
  const seen = new Set();
  let imported=0;
  const button = $('button[type=submit]',form);
  button.disabled = true;
  try {
    for (const [i,url] of links.entries()) {
      const row = rows[i];
      if (seen.has(url)) { row.textContent='Skipped repeated link'; continue; }
      seen.add(url);
      row.textContent = 'Importing video… Live streams take up to 5 minutes plus processing.';
      button.textContent='Importing '+(i+1)+' of '+links.length+'…';
      try {
        const result = await api('/api/import-video',json({url,evidence}));
        imported++;
        row.textContent = 'Review pending · '+result.id.slice(0,8);
        $('#stack-review').hidden = false;
      } catch (error) { row.textContent = error.message; }
    }
    feedback(form,imported+' of '+links.length+' imported. '+(imported===links.length?'Review rights in Operations.':'Check the results above before retrying.'),imported===links.length?'success':'error');
    await refresh();
  } finally { button.disabled = false; button.textContent='Import stack'; }
};

const seasonSamples = ["The first time I saw my missing sister, she was standing in the woods, wearing my red coat.\nI followed her through the rain to our old house. It had burned down eleven years ago.\nIn the upstairs hallway, a black cat hissed at me. It had two shadows.\nMy sister stood beside the bedroom mirror. She whispered, only one of us can go home.\nIn the mirror, my reflection was smiling. I wasn't. Then it raised one hand.\nThe glass cracked. My reflection stepped out, and the whole room went dark.\nWhen the lights came back, I was trapped behind the glass. I screamed until my throat bled.\nThrough the window, I watched two girls in red coats disappear into the forest.\nLast night, a little boy came into the bedroom. He stood in front of the mirror.\nI tried to warn him. But all I could do was smile, and slowly raise my hand.", "The boy in the yellow coat raised his hand. I was still trapped in the mirror.\nBut instead of touching the glass, he tapped it twice. My sister's secret knock.\nHe whispered, my mother sent me. She said you'd be wearing her red coat.\nHe held up a picture of two girls beside a house in the woods.\nOn the back, in my own handwriting, were five words. Never let the cat inside.\nFrom the hallway came a soft scratching. The boy turned around. I shook my head.\nA black cat slipped under the door. Its second shadow stayed outside.\nThe boy backed against the mirror. Something in the hallway started using my voice.\nIt begged him to open the door. Then the cat spoke, too.\nDon't listen to her, it said. Ask her which sister started the fire.", "The boy kept his eyes on the black cat. He asked it what his mother looked like.\nThe cat described a woman in a red coat, with a scar on her left cheek.\nHe shook his head. His mother had no scar. I felt the mirror growing colder.\nThe boy pulled out a photograph and held it against the glass. I knew that face.\nIt was my own. Somehow the woman who walked out of here had built a life.\nShe had taught him our secret knock. She had even given him my father's name.\nThe boy started crying. If you are my mother, he asked, who tucked me in last night?\nA hand reached from the hallway. One finger traced a circle on the glass.\nThe circle filled with smoke. Through it, I could see the night of the fire.", "The boy put his ear against the mirror. Behind me, somebody was counting backwards from ten.\nAt nine, the hallway lights began to dim. At eight, the black cat flattened its ears.\nAt seven, the house began to smell of smoke. The boy held his breath.\nAt six, a red sleeve appeared beneath the door. At five, the counting stopped.\nI knew that sleeve. My sister had sewn a little silver star into the cuff.\nI reached for her. My fingers passed through the glass for the first time.\nThen a stranger grabbed my wrist. I pulled away, leaving a black mark on the mirror.\nThe boy looked down. The mark was moving, drawing a picture in the dust.\nIt was a picture of this room, exactly as it looked eleven years ago.", "The black cat knew what happened the night our house burned. I had forgotten.\nIn the mirror, my sister and I were little girls again, hiding from a storm.\nA stranger in the glass offered to take our fear away. We just had to smile.\nMy sister saw him growing a second shadow. She threw a candle at the mirror.\nThe house caught fire. She pushed me out the window and disappeared into the smoke.\nFor eleven years, the stranger had worn her face, waiting for me to come back.\nNow my sister was a shadow in the hallway. The cat had kept her safe.\nThe boy asked how we could free her. I finally remembered the stranger's promise.\nOne face for one face. One shadow for one shadow.\nBehind the boy, the stranger smiled. He was already wearing the boy's face.", "Two boys in yellow stood before the mirror. Only one of them had a shadow.\nI told the real boy to close his eyes. The other one copied him.\nMy sister slipped across the hallway floor. Her shadow climbed the wall and covered the glass.\nFor the first time in eleven years, the stranger had no one to copy.\nI raised my hand. My sister raised hers. Together we pushed the mirror over.\nThe glass cracked. Suddenly I could feel the rain. My sister was holding my hand.\nThe boy ran ahead through the woods. The black cat followed with just one shadow.\nWe burned the empty house at dawn. This time, we watched it turn to ash.\nYears later, my sister sent me a photograph of us on that morning.\nIn the picture, we were holding hands. So who took the photograph?"];
const seasonForm = $('#series');
const editors = seasonSamples.map((sample,index)=>{
  const details = document.createElement('details');
  const title = document.createElement('summary');
  const text = document.createElement('textarea');
  text.value = sample;
  text.rows = 12;
  text.maxLength = 1500;
  details.append(title,text);
  $('#episode-editors').append(details);
  return {details,title,text};
});
function seasonLength() {
  const count = Number(seasonForm.elements.count.value);
  let number=0;
  editors.forEach(({details,title,text},i)=>{
    details.hidden = (i===2 && count<5) || (i===3 && count<6);
    if (details.hidden) return;
    title.textContent = 'Part '+(++number)+(number===count?' · Finale':' · Cliffhanger');
    text.setAttribute('aria-label',title.textContent);
  });
}
seasonLength();
seasonForm.elements.count.onchange=seasonLength;
seasonForm.onsubmit=async event=>{
  event.preventDefault();
  const data=new FormData(seasonForm);
  const button=$('button',seasonForm);
  if (!data.has('platform')) {
    $('#season-status').textContent='Choose at least one planned destination.';
    return $('input[name=platform]',seasonForm).focus();
  }
  button.disabled=true;
  try {
    $('#season-status').textContent='Checking scripts and queueing episodes…';
    const result=await api('/api/series',json({humanize:data.has('polish'),title:data.get('title'),mode:data.get('mode'),episodes:editors.filter(e=>!e.details.hidden).map(e=>e.text.value),
      platforms:data.getAll('platform'),evidence:data.get('evidence'),confirmed:data.has('confirmed')}));
    $('#season-status').textContent=result.count+' episodes queued. No uploads scheduled.';
    await refresh();
    openPanel('operations','#tasks-list');
  } catch(error) { $('#season-status').textContent=error.message; }
  finally { button.disabled=false; }
};

function renderSeasons() {
  const panel = $('#season-plans');
  const seasons = new Map();
  for (const upload of state.uploads) {
    const s=upload.metadata?.series;
    if (!s) continue;
    if (!seasons.has(s.id)) seasons.set(s.id,{...s,ready:0});
    if (state.clips.some(c=>c.source_path?.split('/').pop()===upload.id && c.status==='approved' && c.quality==='passed')) {
      seasons.get(s.id).ready++;
    }
  }
  const key=JSON.stringify([...seasons.values(),state.targets]);
  if (panel.dataset.key===key) return;
  panel.dataset.key=key;
  panel.replaceChildren();
  for (const s of seasons.values()) {
    const form=document.createElement('form');
    form.className='original';
    const connected=s.platforms.every(p=>state.targets?.[p]);
    form.innerHTML=`<div><h2>${esc(s.title)}</h2><p>${s.ready} of ${s.total} approved · ${esc(s.platforms.join(' / '))}</p>
      <label>First post · local time<input name="start" type="datetime-local" required></label>
      <label>Between episodes<select name="interval"><option value="24">24 hours</option><option value="12">12 hours</option><option value="48">48 hours</option></select></label></div>
      <div><p><label class="inline-confirm"><input type="checkbox" required> I verified publishing rights for every episode and selected platform.</label></p>
      <p><label class="inline-confirm"><input type="checkbox" name="live" ${connected?'':'disabled'}> ${connected?'Authorize public uploads':'Local plan only · configure every destination first'}</label></p>
      <button class="button primary" ${s.ready===s.total?'':'disabled'}>Schedule season</button><p role="status"></p></div>`;
    form.onsubmit=async event=>{
      event.preventDefault();
      const values=new FormData(form);
      const live=values.has('live');
      const first=new Date(values.get('start')).toISOString();
      const interval=Number(values.get('interval'));
      const button=$('button',form);
      if (live && !confirm(`Publish ${s.total} episodes of ${s.title} every ${interval} hours starting ${values.get('start')} to ${s.platforms.map(p=>p+' '+JSON.stringify(state.targets[p])).join(', ')}? Provider fees may apply.`)) return;
      button.disabled=true;
      const status=$('[role=status]',form);
      status.textContent='Checking episodes and saving the schedule…';
      try {
        await api('/api/series/schedule',json({id:s.id,platforms:s.platforms,scheduled_at:first,interval,
          scope_confirmed:true,publish_publicly:live,targets:state.targets}));
        status.textContent=live?'Public uploads scheduled.':'Local schedule saved. No uploads authorized.';
        await refresh();
      } catch (error) { status.textContent=error.message; button.disabled=false; }
    };
    panel.append(form);
  }
}


// Keep the queue live after a reload without replacing editable permissions.
async function followQueue() {
  const version=refreshVersion;
  try {
    if (!state.loaded || document.hidden || !$('#auth-gate').hidden || $('#refresh').disabled) return;
    const active=state.tasks.filter(t=>videoJobs.has(t.kind)&&['queued','running'].includes(t.status));
    if (!active.length && !$('#page-operations.active,#page-hq.active')) return;
    const [tasks,summary]=await Promise.all([api('/api/tasks'),api('/api/summary')]);
    if (version!==refreshVersion) return;
    const changed=active.some(old=>tasks.some(t=>t.id===old.id && t.status!==old.status && !['queued','running'].includes(t.status)));
    if (changed) {
      const [clips,uploads]=await Promise.all([api('/api/clips'),api('/api/uploads')]);
      if (version!==refreshVersion) return;
      state.clips=clips;
      state.uploads=uploads;
      const selected=$$('#clip-source,#submission-clip').map(el=>[el,el.value]);
      renderClips();
      for(const [el,value] of selected) if([...el.options].some(o=>o.value===value&&!o.disabled)) el.value=value;
      renderSeasons();
      updateQueue();
    }
    if (JSON.stringify(tasks)!==JSON.stringify(state.tasks)) {
      state.tasks=tasks;
      renderTasks();
      updatePrerequisites();
    }
    renderTeam(summary);
    renderMetrics(summary);
  } catch(error) {
    if(version===refreshVersion) $('#hq-status').textContent=$('#team-status').textContent='Queue check failed. Retrying automatically.';
  } finally {
    setTimeout(followQueue,5000);
  }
}
setTimeout(followQueue,5000);
