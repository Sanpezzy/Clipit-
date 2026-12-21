// Shared state helpers. Every status is tied to a real request or prerequisite.
function focusTarget(target) {
  if (!target) return;
  if (target.tabIndex < 0) target.tabIndex = -1;
  target.focus({preventScroll:true});
  target.scrollIntoView({block:'nearest'});
}

function workspaceNotice(message='',retry=false) {
  const bar=$('#workspace-notice');
  bar.hidden=!message;
  bar.dataset.tone=retry?'error':'progress';
  $('#workspace-message').textContent=message;
  $('#retry-workspace').hidden=!retry;
}

function signInGate(show) {
  const gate=$('#auth-gate');
  gate.hidden=!show;
  for (const node of $$('.sidebar,main,.skip-content')) node.inert=show;
  if (show && !gate.contains(document.activeElement)) $('#auth-form input').focus();
}

function feedback(form, message, tone='progress') {
  let note=$('.feedback',form);
  if (!note) {
    note=document.createElement('div');
    note.className='feedback';
    note.setAttribute('role','status');
    form.append(note);
  }
  note.dataset.tone=tone;
  note.textContent=message;
}

async function busyAction(button, label, action) {
  if (!button || button.disabled) return;
  const previous=button.textContent;
  const focused=document.activeElement===button;
  const parent=button.closest('.stack-list,.record-grid');
  button.disabled=true;
  button.setAttribute('aria-busy','true');
  button.textContent=label;
  try { return await action(); }
  finally {
    button.textContent=previous;
    button.removeAttribute('aria-busy');
    button.disabled=false;
    if (focused && document.activeElement===document.body && $('#auth-gate').hidden) {
      const target=button.isConnected?button:parent;
      if (target?.closest('.page.active')) focusTarget(target);
    }
  }
}

const listGuides={
  'discover-list':['No opportunities saved','Add a campaign or source to start tracking opportunities.'],
  'clips-list':['No clips yet','Upload a video, review its rights in Operations, then choose Approve + auto cut.'],
  'tasks-list':['Queue is clear','Video jobs and manual tasks will appear here.'],
  'approvals-list':['No review requests','Use Request review to record a decision that needs approval.'],
  'distribution-request-list':['No scheduled clips','Approve a finished clip in Clips, then choose a destination and time.'],
  'submissions-list':['No submissions recorded','Choose a clip and record its status in the workflow form.'],
  'ledger-list':['No ledger entries','Record your first payout, fee or expense to see it here.'],
  'reconciliations-list':['No payouts matched','Record a campaign payout before comparing expected and received amounts.'],
  'ops-sources':['No sources','Add a source in Discover to track permissions.'],
  'permissions-list':['No rights requests','Upload a video or create an original to begin review.']
};

function updatePrerequisites() {
  const enabled=state.sources.some(source=>source.kind==="rss" && source.url);
  $("#run-discovery").disabled=!enabled;
  $("#feed-note").textContent=enabled?"":"Add an RSS or YouTube channel feed with an HTTPS address to enable checks.";
  for (const [id,[title,detail]] of Object.entries(listGuides)) {
    const list=document.getElementById(id);
    if (list && !list.textContent.trim()) {
      list.innerHTML='<div class="empty-guide"><strong>'+title+'</strong>'+detail+'</div>';
    }
  }
  for (const [id,message] of Object.entries({
    'source-permission-form':'Add a source before requesting permission.',
    'campaign-asset-permission-form':'Add a source in Discover and upload a video to link their rights.',
    'submission-form':'Create an eligible clip before recording a submission.',
    'distribution-request-form':'Approve a rendered clip in Clips to enable scheduling.',
    'clip-form':state.uploads.length?'Approve video rights in Operations before selecting a source.':'Upload a video and approve its rights in Operations first.'
  })) {
    const form=document.getElementById(id);
    const selects=id==='campaign-asset-permission-form'?$$('select',form):[$('select[name=clip_id],select[name=source_id]',form)];
    const unavailable=selects.some(select=>select && ![...select.options].some(o=>o.value&&!o.disabled));
    let hint=$('.action-note',form);
    if (!hint) {
      hint=document.createElement('p');
      hint.className='action-note';
      form.prepend(hint);
    }
    hint.textContent=message;
    hint.hidden=!unavailable;
    for (const button of $$('button',form)) {
      if (button===document.getElementById('suggest-moments')) continue;
      if (unavailable && !button.disabled) {
        button.dataset.waiting='true';
        button.disabled=true;
      } else if (!unavailable && button.dataset.waiting) {
        delete button.dataset.waiting;
        button.disabled=false;
      }
    }
  }
  if (!$('#clip-source').value) {
    $('#suggest-moments').disabled=true;
    $('#moment-suggestions').textContent='Select an approved video to inspect suggested moments.';
  }
  for (const button of $$('#permissions-list [data-permission-decision="approved"]:disabled')) {
    const text=document.createElement('p');
    text.className='action-note';
    text.textContent='Save the permission scope and HTTPS evidence link to enable approval.';
    button.parentElement.append(text);
  }
}

function monitorPreviews() {
  for (const video of $$('#clips-list video')) {
    const note=document.createElement('div');
    note.className='feedback';
    note.setAttribute('role','status');
    video.after(note);
    const ready=()=>note.replaceChildren();
    video.addEventListener('loadedmetadata',ready);
    video.addEventListener('playing',ready);
    video.addEventListener('waiting',()=>{note.textContent='Buffering preview…';});
    const failed=()=>{
      const retry=document.createElement('button');
      retry.type='button';
      retry.className='button secondary small';
      retry.textContent='Retry preview';
      retry.onclick=()=>{
        video.focus();
        note.textContent='Loading preview…';
        video.load();
      };
      note.replaceChildren('Preview unavailable. Check access and render status. ',retry);
    };
    video.addEventListener('error',failed);
    if (video.error) failed();
  }
}
