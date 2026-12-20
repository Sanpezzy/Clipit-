const $ = (s, root = document) => root.querySelector(s);
const $$ = (s, root = document) => [...root.querySelectorAll(s)];
const state = { sources: [], campaigns: [], clips: [], ledger: [], tasks: [], approvals: [], permissions: [], sourcePermissions: [], submissions: [], uploads: [], reconciliations: [], adapters: [], discoveries: [] };
const money = cents => cents == null ? 'Unavailable' : new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(cents / 100);
const esc = value => String(value ?? '').replace(/[&<>"']/g, ch => ({ '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;' }[ch]));
const date = value => { if (!value) return '—'; const d = new Date(value); return Number.isNaN(+d) ? esc(value) : d.toLocaleString(); };
const toast = (msg, error = false) => { const el = $('#toast'); el.textContent = msg; el.style.background = error ? '#762f28' : ''; el.classList.add('show'); setTimeout(() => el.classList.remove('show'), 3000); };
let youtubeUploadRequest = null;
function clearYouTubeUploads(message) {
  youtubeUploadRequest?.abort();
  $('#youtube-uploads').replaceChildren();
  $('#youtube-uploads-status').textContent = message;
}
async function api(path, options = {}) {
  const response = await fetch(path, options);
  const type = response.headers.get('content-type') || '';
  const data = type.includes('json') ? await response.json() : await response.text();
  if (response.status === 401) {
    clearYouTubeUploads('Sign in to check your recent uploads.');
    $('#auth-gate').hidden=false;
    $('#auth-error').textContent='Your session is no longer valid. Sign in again, then retry; your form entries have not been cleared.';
    $('#health-pill').innerHTML='<i style="background:#e2aa54"></i> Sign in required';
  }
  if (!response.ok) { const error=new Error(data.error || `${response.status} ${response.statusText}`); error.status=response.status; throw error; }
  return data;
}
const json = data => ({ method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data) });
const val = (form, key) => new FormData(form).get(key);
const pages = Object.freeze({
  command: 'Overview', discover: 'Discover', clips: 'Studio', campaigns: 'Campaigns',
  distribution: 'Distribution', profit: 'Profit', operations: 'Autopilot',
  'needs-you': 'Needs You', connections: 'Connections', settings: 'Settings',
});
const aliases = Object.freeze({ overview: 'command', studio: 'clips', autopilot: 'operations' });

function setPage(name, navigate = false) {
  if (Object.hasOwn(aliases, name)) name = aliases[name];
  if (!Object.hasOwn(pages, name)) name = 'command';
  $$('.page').forEach(page => page.classList.toggle('active', page.id === `page-${name}`));
  $$('.nav-link').forEach(link => {
    const active = link.dataset.page === name;
    link.classList.toggle('active', active);
    if (active) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  });
  const more = $('#mobile-more');
  more.classList.toggle('active', Boolean($('.nav-link.active', more)));
  more.open = false;
  $('#page-label').textContent = pages[name];
  if (location.hash !== `#${name}`) {
    if (navigate) history.pushState(null, '', `#${name}`);
    else history.replaceState(null, '', `#${name}`);
  }
  if (navigate) {
    const heading = $(`#page-${name} h1`);
    heading.tabIndex = -1;
    heading.focus({preventScroll: true});
  }
  window.scrollTo(0, 0);
}
function go(name) { setPage(name, true); }
function emptyOrCards(el, html) { el.innerHTML = html || ''; }
function renderMetrics(summary) {
  $('#m-revenue').textContent=money(summary.revenue_cents); $('#m-costs').textContent=money(summary.expenses_cents+summary.fees_cents);
  $('#m-collected').textContent=money(summary.payouts_cents);
  $('#m-pending').textContent=money(summary.pending_payout_cents);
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
  $$('[data-source-permission-decision]', container).forEach(btn => btn.addEventListener('click', () => decideSourcePermission(btn.dataset.id, btn.dataset.sourcePermissionDecision)));
}
function renderDiscover() {
  $('#campaign-source').innerHTML='<option value="">Unknown — choose source</option>'+state.sources.map(s=>`<option value="${esc(s.id)}">${esc(s.name)} · rights ${esc(s.rights_status||'unknown')}</option>`).join('');
  $('#source-permission-source').innerHTML='<option value="">Choose a recorded source</option>'+state.sources.map(s=>`<option value="${esc(s.id)}">${esc(s.name)} (${esc(s.kind)})</option>`).join('');
  $('#campaign-rights-source').innerHTML='<option value="">Choose a recorded source</option>'+state.sources.map(s=>`<option value="${esc(s.id)}">${esc(s.name)} · rights ${esc(s.rights_status||'unknown')}</option>`).join('');
  $('#campaign-rights-asset').innerHTML='<option value="">Choose an uploaded asset</option>'+state.uploads.map(u=>`<option value="${esc(u.id)}">${esc(u.filename)} · asset rights ${esc(u.rights_status)}</option>`).join('');
  $('#ledger-campaign').innerHTML='<option value="">No campaign</option>'+state.campaigns.map(c=>`<option value="${esc(c.id)}">${esc(c.name)}</option>`).join('');
  $('#clip-campaign').innerHTML='<option value="">No campaign</option>'+state.campaigns.filter(c=>c.status==='accepted').map(c=>`<option value="${esc(c.id)}">${esc(c.name)} · ${esc(c.eligibility?.status||'unknown')}</option>`).join('');
  const campaigns=state.campaigns.map(c=>{const eligibility=c.eligibility||{status:'unknown',reasons:[]};const codes=eligibility.reasons.map(r=>r.code);const budgetException=eligibility.status==='ineligible'&&codes.length&&codes.every(code=>code==='budget_exceeded');const reasons=eligibility.reasons.map(r=>r.message).join(' · ')||'Recorded information is complete; campaign still requires human acceptance.';return `<article class="record-card"><span class="tag ${eligibility.status==='eligible'?'green':'orange'}">CAMPAIGN · ${esc(eligibility.status.toUpperCase())}</span><h3>${esc(c.name)}</h3><p>${esc(c.platform||'Platform: UNKNOWN')} · ${esc(c.creator||'Creator: UNKNOWN')} · ${esc(c.status)}<br>Source: ${esc(state.sources.find(s=>s.id===c.source_id)?.name||'UNKNOWN')} · Rate: ${money(c.rate_cents)} (${esc(c.rate_basis||'UNKNOWN')}) · Maximum: ${money(c.max_budget_cents)}<br>Minimum payout: ${money(c.minimum_payout_cents)} · Required views: ${c.required_views??'UNKNOWN'} · Deadline: ${date(c.deadline_at)}<br>Rules review: ${esc(c.rules_review_status||'unknown')}<br>${esc(reasons)}</p><div class="record-actions"><button class="button secondary" data-edit-campaign="${esc(c.id)}">Complete details</button>${c.status!=='accepted'&&c.status!=='acceptance_pending'&&!['approved','pending'].includes(c.rules_review_status)?`<button class="button secondary" data-review-campaign="${esc(c.id)}">Review structured rules</button>`:''}${eligibility.status==='eligible'&&c.status!=='accepted'&&!c.acceptance_pending?`<button class="button primary" data-accept-campaign="${esc(c.id)}">Request acceptance approval</button>`:''}${budgetException?`<button class="button secondary" data-exception-campaign="${esc(c.id)}">Request budget exception review</button>`:''}</div></article>`}).join('');
  const sources=state.sources.map(s=>`<article class="record-card"><span class="tag ${s.authorized?'green':'orange'}">SOURCE · ${esc((s.rights_status||'unverified').toUpperCase())}</span><h3>${esc(s.name)}</h3><p>${esc(s.kind)} · ${esc(s.status)}${s.url?`<br><a href="${esc(s.url)}" target="_blank" rel="noreferrer">${esc(s.url)}</a>`:''}<br>${esc(s.notes)}</p></article>`).join('');
  emptyOrCards($('#discover-list'), sources || '<div class="empty-state">No sources recorded.</div>');
  emptyOrCards($('#campaign-list'), campaigns || '<div class="empty-state">No campaigns recorded.</div>');
  const studioDiscovery = $('#studio-discovery');
  const selectedDiscovery = studioDiscovery.value;
  studioDiscovery.innerHTML = '<option value="">Standalone upload</option>' + state.discoveries.map(d =>
    `<option value="${esc(d.id)}">${esc(d.title)} · ${d.processing_status === 'approved_for_processing' ? 'Ready for upload' : 'Approval required'}</option>`
  ).join('');
  if (selectedDiscovery && !state.discoveries.some(d => d.id === selectedDiscovery)) {
    studioDiscovery.insertAdjacentHTML('beforeend', `<option value="${esc(selectedDiscovery)}">Previously selected video · unavailable</option>`);
  }
  studioDiscovery.value = selectedDiscovery || '';
  $('#discovery-list').innerHTML=state.discoveries.length?state.discoveries.map(d=>{
    const permStatus=d.permission_status||'unknown';
    const procStatus=d.processing_status||'rights_review';
    const inputs=d.score?.inputs||{};
    const scoreNote=d.score&&d.score.expected_net_profit_cents!=null?`<br>Score: net ${money(d.score.expected_net_profit_cents)} · ${money(d.score.profit_per_production_hour_cents)}/hr · risk-adjusted ${money(d.score.risk_adjusted_earnings_cents)}`:'';
    return `<article class="record-card"><span class="tag ${d.can_process?'green':'orange'}">${esc(permStatus.replaceAll('_',' ').toUpperCase())}</span> <span class="tag ${procStatus==='approved_for_processing'?'green':'orange'}">${esc(procStatus.replaceAll('_',' ').toUpperCase())}</span>${d.can_monetize?' <span class="tag green">CAMPAIGN MONETIZATION</span>':''}<h3>${esc(d.title)}</h3><p>${esc(d.source_name)} · ${esc(d.source_kind)} · ${date(d.published_at||d.discovered_at)}<br>${esc(d.summary||'No description in feed')}${scoreNote}</p><a href="${esc(d.url)}" target="_blank" rel="noopener noreferrer">Open original</a><form class="form-grid top-gap" data-discovery-score="${esc(d.id)}"><label>Earnings (cents)<input name="expected_earnings_cents" type="number" min="0" step="1" required value="${esc(inputs.expected_earnings_cents??'')}" placeholder="e.g. 5000"></label><label>Cost (cents)<input name="production_cost_cents" type="number" min="0" step="1" required value="${esc(inputs.production_cost_cents??0)}"></label><label>Reliability (0–1)<input name="campaign_reliability" type="number" min="0" max="1" step="0.05" required value="${esc(inputs.campaign_reliability??0.8)}"></label><label>Hours<input name="production_hours" type="number" min="0.1" max="10000" step="any" required value="${esc(inputs.production_hours??1)}"></label><div class="span-2 record-actions"><button class="button secondary" type="submit">Score opportunity</button><button class="button primary" type="button" data-approve-discovery="${esc(d.id)}" ${procStatus==='approved_for_processing'?'disabled':''}>${procStatus==='approved_for_processing'?'Processing approved':'Approve processing'}</button>${procStatus==='approved_for_processing'?`<button class="button secondary" type="button" data-send-to-studio="${esc(d.id)}">Send to Studio</button>`:''}</div></form><p class="muted">Upload an authorized copy in Studio after processing approval.</p></article>`;
  }).join(''):'<div class="empty-state">No feed items yet. Add an HTTPS RSS or YouTube channel feed, then run discovery.</div>';
  renderSourcePermissionsList($('#source-permissions-list'));
  $('#adapter-list').innerHTML=state.adapters.map(a=>`<article class="record-card"><span class="tag ${a.manual_entry?'green':'orange'}">${a.status==='available'?'AVAILABLE':'NOT CONNECTED'}</span><h3>${esc(a.label)}</h3><p>${a.manual_entry?'Manual entry is available.':'Provider adapter slot is registered; no account or API is connected.'}<br>Automatic discovery: ${a.discovery_enabled?'available':'disabled'}</p></article>`).join('');
  $('#ops-sources').innerHTML=state.sources.length?state.sources.map(s=>`<div class="record-row"><div class="record-main"><h3>${esc(s.name)}</h3><p>${esc(s.kind)} · Rights ${esc(s.rights_status||'unverified')} · ${esc(s.status)}</p></div><span class="tag ${s.authorized?'green':'orange'}">${esc((s.rights_status||'unverified').toUpperCase())}</span></div>`).join(''):'<div class="empty-state">No sources recorded yet.</div>';
  $$('[data-discovery-score]').forEach(form=>form.addEventListener('submit',e=>{e.preventDefault();scoreDiscovery(form.dataset.discoveryScore,form);}));
  $$('[data-send-to-studio]').forEach(button => button.addEventListener('click', () => {
    studioDiscovery.value = button.dataset.sendToStudio;
    go('clips');
  }));
  $$('[data-approve-discovery]').forEach(btn=>btn.addEventListener('click',()=>approveDiscoveryProcessing(btn.dataset.approveDiscovery)));
  $$('[data-accept-campaign]').forEach(button=>button.addEventListener('click',()=>requestCampaignAcceptance(button.dataset.acceptCampaign)));
  $$('[data-exception-campaign]').forEach(button=>button.addEventListener('click',()=>requestCampaignException(button.dataset.exceptionCampaign)));
  $$('[data-edit-campaign]').forEach(button=>button.addEventListener('click',()=>completeCampaignDetails(button.dataset.editCampaign)));
  $$('[data-review-campaign]').forEach(button=>button.addEventListener('click',()=>reviewCampaignRules(button.dataset.reviewCampaign)));
}
function renderClips() {
  $('#clip-source').innerHTML='<option value="">Choose an uploaded video</option>'+state.uploads.map(u=>`<option value="${esc(u.id)}" ${u.rights_status!=='approved'?'disabled':''}>${esc(u.discovery_title || u.filename)} · ${(u.bytes/1024/1024).toFixed(1)} MB · ${u.metadata?`${Number(u.metadata.duration_seconds).toFixed(1)}s ${u.metadata.width}×${u.metadata.height}`:'metadata unavailable'}${u.transcribed?' · captions ready':''} · rights ${esc(u.rights_status)}</option>`).join('');
  $('#submission-clip').innerHTML='<option value="">Choose a clip</option>'+state.clips.map(c=>`<option value="${esc(c.id)}">${esc(c.title)} · ${esc(c.status)}</option>`).join('');
  $('#clips-list').innerHTML = state.clips.map(renderClipReview).join('')
    || '<div class="empty-state">Create a clip to review it here.</div>';
  $$('#clips-list [data-moment-analysis]').forEach(details => {
    details.addEventListener('toggle', async () => {
      if (!details.open || details.dataset.loaded) return;
      const result = $('p', details);
      details.dataset.loaded = 'true';
      result.textContent = 'Loading analysis…';
      try {
        const moments = await api('/api/moments?source_id=' + encodeURIComponent(details.dataset.assetId));
        const match = moments.find(moment => moment.seconds === Number(details.dataset.momentSeconds));
        result.textContent = match
          ? `${Number(match.score).toFixed(2)} / 1 · ${match.signals.map(signal => signal.replaceAll('_', ' ')).join(', ')}. Audio and scene detection only.`
          : 'There is no saved detection score at this timestamp.';
      } catch (error) {
        delete details.dataset.loaded;
        result.textContent = 'Analysis unavailable. Reopen to retry.';
      }
    });
  });
  $$('[data-render]').forEach(btn=>btn.addEventListener('click',()=>render(btn.dataset.render)));
  $$('[data-approve]').forEach(btn=>btn.addEventListener('click',()=>approve(btn.dataset.approve)));
}
function renderClipReview(clip) {
  const assetId = clip.source_path.split('/').pop();
  const asset = state.uploads.find(upload => upload.id === assetId);
  const mediaUrl = '/media/' + encodeURIComponent(clip.id);
  const statusTone = clip.status === 'approved' ? 'green' : '';
  const campaign = state.campaigns.find(item => item.id === clip.campaign_id);
  return `<article class="record-row clip-review">
    ${clip.output_path ? `
      <video class="preview" controls playsinline preload="metadata" aria-label="${esc(clip.title)}" src="${mediaUrl}">
        <track kind="captions" src="${mediaUrl}.vtt" srclang="${esc(asset?.transcript_language || 'en')}" label="Captions" default>
      </video>` : '<p class="muted">Render a vertical preview to review the video and captions.</p>'}
    <div class="record-main">
      <h3>${esc(clip.title)} <span class="tag ${statusTone}">${esc(clip.status.replaceAll('_', ' '))}</span></h3>
      <p>${esc(clip.source_name)} · ${Number(clip.start_seconds).toFixed(1)}–${Number(clip.end_seconds).toFixed(1)}s</p>
      <p>Quality check · ${esc(clip.quality.replaceAll('_', ' '))}${clip.error ? ` · ${esc(clip.error)}` : ''}</p>
      <p>Captions · ${clip.caption ? esc(clip.caption) : asset?.transcribed ? 'Source transcript' : 'No transcript recorded'}</p>
      <details data-moment-analysis data-asset-id="${esc(assetId)}" data-moment-seconds="${esc(clip.moment_seconds)}">
        <summary>Moment detection at ${Number(clip.moment_seconds).toFixed(1)}s</summary>
        <p></p>
      </details>
      ${renderClipCampaign(clip, campaign)}
      <div class="record-actions">
        ${clip.status !== 'approved' ? `<button class="button secondary" data-render="${esc(clip.id)}">${clip.output_path ? 'Re-render' : 'Render vertical'}</button>` : ''}
        ${clip.output_path && clip.status !== 'approved' ? `<button class="button primary" data-approve="${esc(clip.id)}">Approve after preview</button>` : ''}
      </div>
    </div>
  </article>`;
}

function renderClipCampaign(clip, campaign) {
  if (!campaign) return `<section class="clip-campaign">
    <h4>Campaign</h4><p>${clip.campaign_id ? 'Linked campaign details unavailable.' : 'No campaign linked.'}</p>
  </section>`;
  const rates = {flat: 'flat', per_view: 'per view', per_1000_views: 'per 1,000 views'};
  const eligible = campaign.eligibility?.status === 'eligible';
  const submission = state.submissions.find(item => item.clip_id === clip.id
    && item.campaign_id === campaign.id && item.estimated_payout_cents != null);
  const estimate = submission?.estimated_payout_cents ?? (campaign.rate_basis === 'flat' ? campaign.rate_cents : null);
  const basis = Object.hasOwn(rates, campaign.rate_basis) ? rates[campaign.rate_basis] : '';
  return `<section class="clip-campaign">
    <h4>${esc(campaign.name)}</h4>
    <p>${esc(campaign.platform || 'Platform unavailable')} · ${esc(campaign.status.replaceAll('_', ' '))} · ${eligible ? 'Eligible' : esc(campaign.eligibility?.status || 'Eligibility unknown')}</p>
    <dl>
      <dt>Deadline</dt><dd>${date(campaign.deadline_at)}</dd>
      <dt>Rate</dt><dd>${money(campaign.rate_cents)}${campaign.rate_cents != null && basis ? ' ' + basis : ''}</dd>
      <dt>Required views</dt><dd>${campaign.required_views == null ? 'Unavailable' : Number(campaign.required_views).toLocaleString()}</dd>
      <dt>Estimated payout</dt><dd>${estimate == null ? 'Unavailable' : money(estimate)}${submission ? ' (recorded submission estimate)' : ''}</dd>
    </dl>
    ${campaign.submission_conditions ? `<p>${esc(campaign.submission_conditions)}</p>` : ''}
    ${campaign.eligibility?.reasons?.length ? `<p>${esc(campaign.eligibility.reasons.map(reason => reason.message).join(' · '))}</p>` : ''}
  </section>`;
}

function renderDistributionRequests() {
  const form = $('#distribution-request-form');
  const clips = form.elements.clip_id;
  const selected = clips.value;
  clips.innerHTML = '<option value="">Choose a reviewed clip</option>' + state.clips
    .filter(clip => clip.status === 'approved' && clip.quality === 'passed')
    .map(clip => `<option value="${esc(clip.id)}">${esc(clip.title)}</option>`).join('');
  if ([...clips.options].some(option => option.value === selected)) clips.value = selected;
  renderDistributionPermissions();
  const list = $('#distribution-request-list');
  const labels = {blocked: 'Blocked', not_connected: 'Not connected', cancelled: 'Cancelled'};
  list.innerHTML = state.distributionRequests.map(request => `
    <article class="record-row">
      <div class="record-main"><h3>${esc(request.clip_title)} · ${esc(request.platform)}</h3>
        <p>${date(request.scheduled_at)} · ${esc(labels[request.status] || request.status)}</p>
        <p>${esc(request.reason)}</p></div>
      ${request.status !== 'cancelled' ? `<button class="button secondary" data-cancel-distribution="${esc(request.id)}">Cancel request</button>` : ''}
    </article>`).join('');
  $$('[data-cancel-distribution]', list).forEach(button => button.addEventListener('click', async () => {
    try {
      await api(`/api/distribution-requests/${encodeURIComponent(button.dataset.cancelDistribution)}/cancel`, json({}));
      await refresh();
      toast('Publishing request cancelled.');
    } catch (error) { toast(error.message, true); }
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
  $$('[data-reconcile]').forEach(btn=>btn.addEventListener('click',()=>reconcile(btn.dataset.reconcile)));
  $('#reconciliations-list').innerHTML=state.reconciliations.map(r=>`<article class="record-row"><div class="record-main"><h3>Payout · <span class="tag ${r.status==='matched'?'green':r.status==='variance'?'orange':''}">${esc(r.status)}</span></h3><p>Expected: ${money(r.expected_cents)} · Received: ${money(r.received_cents)} · Difference: ${money(r.difference_cents)}${r.notes?`<br>${esc(r.notes)}`:''}<br>${date(r.created_at)}</p></div></article>`).join('');
}
async function reconcile(payout_id) {
  try { const result=await api('/api/reconciliations',json({payout_id})); await refresh(); toast(`Reconciliation: ${result.status}.`); }
  catch(e){toast(e.message,true);}
}
function renderTwitchConnection(connection) {
  $('#twitch-connection').textContent=[connection.status.replaceAll('_',' '), connection.login ? '@'+connection.login : '', connection.detail].filter(Boolean).join(' · ');
  $('#connect-twitch').disabled=!connection.configured||connection.status==='connected';
  $('#disconnect-twitch').hidden=connection.status!=='connected';
}
$('#twitch-form').addEventListener('submit', async event => {
  event.preventDefault();
  try {
    const data=await api('/api/connections/twitch/start', json({login:$('#twitch-login').value.trim()}));
    location.assign(data.authorization_url);
  } catch(e) { toast(e.message,true); }
});
$('#disconnect-twitch').addEventListener('click', async () => {
  try { renderTwitchConnection(await api('/api/connections/twitch/disconnect',json({}))); }
  catch(e) { toast(e.message,true); }
});
function renderYouTubeConnection(connection) {
  const labels = {not_connected: 'Not connected', unconfirmed: 'Unconfirmed', connected: 'Connected', expired: 'Expired', error: 'Error'};
  const parts = [labels[connection.status] || 'Unknown', connection.detail];
  if (connection.channel_id) parts.push(`Channel ${connection.channel_id}`);
  if (connection.checked_at) parts.push(`Last checked ${date(connection.checked_at)}`);
  $('#youtube-connection').textContent = parts.join(' · ');
}
function renderOps() {
  $('#tasks-list').innerHTML=state.tasks.map(t=>`<div class="record-row"><div class="record-main"><h3>${esc(t.kind.replaceAll('_',' '))}</h3><p>${esc(t.status)} · ${date(t.created_at)}${t.error?` · ${esc(t.error)}`:''}${t.result?.moments?` · ${t.result.moments.length} candidate moments`:''}${Number.isInteger(t.result?.segment_count)?` · ${t.result.segment_count} speech segments`:''}</p></div><span class="tag ${['queued','running'].includes(t.status)?'orange':t.status==='completed'?'green':''}">${['detect_moments','transcribe_asset','render_clip'].includes(t.kind)?'VIDEO QUEUE':'MANUAL'}</span></div>`).join('');
  $('#permissions-list').innerHTML=state.permissions.length?state.permissions.map(p=>`<div class="record-row"><div class="record-main"><h3>${esc(p.source_name||p.asset_id||'Rights request')}${p.source_id&&p.asset_id?` → ${esc(p.asset_id)}`:''} <span class="tag ${p.effective_status==='pending'?'orange':p.effective_status==='approved'?'green':''}">${esc(p.effective_status||p.status)}</span></h3><p>${esc(p.rights_basis.replaceAll('_',' '))} · ${esc(p.scope)}${p.expires_at?` · Expires ${date(p.expires_at)}`:''}${p.evidence_url?` · <a href="${esc(p.evidence_url)}" target="_blank" rel="noreferrer">Evidence</a>`:' · Evidence required'}</p>${p.status==='pending'?`<div class="permission-edit"><input data-permission-scope="${esc(p.id)}" value="${esc(p.scope)}" aria-label="Permission scope" placeholder="Scope of permission"><input data-permission-evidence="${esc(p.id)}" value="${esc(p.evidence_url)}" type="url" aria-label="Permission evidence URL" placeholder="https:// evidence URL"><input data-permission-expiry="${esc(p.id)}" value="${p.expires_at?new Date(p.expires_at).toISOString().slice(0,16):''}" type="datetime-local" aria-label="Permission expiry"><button class="button secondary small" data-save-permission="${esc(p.id)}">Save evidence</button><button class="button secondary small" data-permission-decision="rejected" data-id="${esc(p.id)}">Reject</button><button class="button primary small" data-permission-decision="approved" data-id="${esc(p.id)}" ${!p.evidence_url||!p.scope?'disabled':''}>Approve rights</button></div>`:''}</div></div>`).join(''):'<div class="empty-state">No permission requests. Uploads remain unavailable for clipping until rights are approved.</div>';
  renderSourcePermissionsList($('#ops-source-permissions'));
  const renewals=state.permissions.filter(p=>['expired','rejected'].includes(p.effective_status||p.status));
  if(renewals.length) $('#permissions-list').insertAdjacentHTML('beforeend',renewals.map(p=>`<div class="record-row"><div class="record-main"><p>${esc(p.source_name||p.asset_id)} · permission ${esc(p.effective_status||p.status)}</p><button class="button secondary small" data-renew-permission="${esc(p.id)}">Request renewed permission</button></div></div>`).join(''));
  $('#approvals-list').innerHTML=state.approvals.map(a=>`<div class="record-row"><div class="record-main"><h3>${esc(a.kind)} <span class="tag ${a.status==='approved'?'green':'orange'}">${esc(a.status)}</span></h3><p>${approvalDescription(a)} · ${date(a.created_at)}</p></div>${a.status==='pending'?`<div class="record-actions"><button class="button secondary" data-decision="rejected" data-id="${esc(a.id)}">Reject</button><button class="button primary" data-decision="approved" data-id="${esc(a.id)}">Approve</button></div>`:''}</div>`).join('');
  $$('[data-decision]').forEach(btn=>btn.addEventListener('click',()=>decide(btn.dataset.id,btn.dataset.decision)));
  $$('[data-permission-decision]').forEach(btn=>btn.addEventListener('click',()=>decidePermission(btn.dataset.id,btn.dataset.permissionDecision)));
  $$('[data-save-permission]').forEach(btn=>btn.addEventListener('click',()=>savePermissionEvidence(btn.dataset.savePermission)));
  $$('[data-renew-permission]').forEach(btn=>btn.addEventListener('click',()=>renewPermission(btn.dataset.renewPermission)));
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
  $$('#activity-list [data-jump]').forEach(b=>b.addEventListener('click',()=>go(b.dataset.jump)));
}
function renderReviewSummary() {
  const requests = state.approvals.filter(item => item.status === 'pending').length
    + state.permissions.filter(item => item.status === 'pending').length
    + state.sourcePermissions.filter(item => item.status === 'pending').length;
  $('#overview-review-count').textContent = requests ? `${requests} pending review${requests === 1 ? '' : 's'}` : 'No pending reviews.';
}

function markPreviewControls() {
  $$('.page form:not(#twitch-form)').forEach(form => {
    form.title = 'Business changes are disabled in the read-only preview.';
    [...form.elements].forEach(control => { control.disabled = true; });
  });
  const actions = [
    '#run-discovery', '#new-approval', '#add-task', '[data-edit-campaign]', '[data-review-campaign]',
    '[data-accept-campaign]', '[data-exception-campaign]', '[data-source-permission-decision]',
    '[data-render]', '[data-approve]', '[data-cancel-distribution]', '[data-reconcile]', '[data-decision]',
    '[data-permission-decision]', '[data-save-permission]', '[data-renew-permission]',
  ];
  $$(actions.join(',')).forEach(button => {
    button.disabled = true;
    button.title = 'Business changes are disabled in the read-only preview.';
  });
}
async function refresh() {
  try {
    const [health,summary,sources,campaigns,clips,ledger,tasks,approvals,uploads,submissions,reconciliations,adapters,permissions,sourcePermissions,discoveries,distributionRequests,youtubeConnection,twitchConnection]=await Promise.all([
      api('/api/health'),api('/api/summary'),api('/api/sources'),api('/api/campaigns'),api('/api/clips'),api('/api/ledger'),api('/api/tasks'),api('/api/approvals'),api('/api/uploads'),api('/api/submissions'),api('/api/reconciliations'),api('/api/adapters'),api('/api/permissions'),api('/api/source-permissions'),api('/api/discoveries'),api('/api/distribution-requests'),api('/api/connections/youtube'),api('/api/connections/twitch')
    ]);
    Object.assign(state,{sources,campaigns,clips,ledger,tasks,approvals,uploads,submissions,reconciliations,adapters,permissions,sourcePermissions,discoveries,distributionRequests}); renderMetrics(summary); renderDiscover(); renderClips(); renderDistributionRequests(); renderLedger(); renderOps(); renderReviewSummary(); renderYouTubeConnection(youtubeConnection); renderTwitchConnection(twitchConnection); renderActivity();
    $('#test-preview-banner').hidden=health.mode!=='private_preview';
    if (health.mode==='private_preview') markPreviewControls();
    const caps=health.capabilities||{};
    const mediaImport = $('#media-import-field');
    mediaImport.hidden = !caps.video_import?.operational;
    $('input', mediaImport).disabled = mediaImport.hidden;
    $('#autopilot-state').textContent = caps.background_processing?.detail || 'Worker status is unavailable.';
    $('#feed-automation-state').textContent = caps.automatic_feed_clipping?.configured
      ? 'Automatic captioned drafts are configured for enabled feeds with direct video files.'
      : 'Automatic feed clipping is awaiting source and storage setup.';
    $('#health-pill').innerHTML=health.ok?'<i></i> System online':'<i style="background:#d8755b"></i> Storage unavailable';
    $('#health-app').textContent=`● ${caps.application?.state||'unknown'}`; $('#health-app').className=caps.application?.state==='operational'?'state-good':'state-warn';
    $('#health-storage').textContent=`${caps.persistent_storage?.state==='operational'?'●':'○'} ${caps.persistent_storage?.state||'unknown'}`; $('#health-storage').className=caps.persistent_storage?.state==='operational'?'state-good':'state-warn';
    const media=caps.video_rendering;
    $('#health-ffmpeg').textContent=`${health.ffmpeg?'● Installed':'○ Unavailable'}${media?.operational?' · operational':''}`; $('#health-ffmpeg').className=media?.operational?'state-good':health.ffmpeg?'state-warn':'state-muted';
    $('#health-ffprobe').textContent=`${health.ffprobe?'● Installed':'○ Unavailable'}${media?.operational?' · operational':''}`; $('#health-ffprobe').className=media?.operational?'state-good':health.ffprobe?'state-warn':'state-muted';
    const captions=caps.automatic_captions; $('#health-captions').textContent=`${captions?.state||'unavailable'}`; $('#health-captions').className=captions?.state==='operational'?'state-good':captions?.state==='ready'?'state-warn':'state-muted';
    $('#health-publishing').textContent=`${caps.publishing?.state||'unavailable'}`;
    $('#health-background').textContent=`${caps.background_processing?.state||'unavailable'}`;
  } catch (e) { if(e.status===401){$('#auth-gate').hidden=false;$('#health-pill').innerHTML='<i style="background:#d8755b"></i> Sign in required';}else{$('#health-pill').innerHTML='<i style="background:#d8755b"></i> API unavailable';toast(e.message,true);} }
}
async function postForm(form, endpoint, mapper) {
  const data=mapper?mapper(new FormData(form)):Object.fromEntries(new FormData(form));
  try { await api(endpoint,json(data)); form.reset(); await refresh(); toast('Saved to local workspace.'); }
  catch(e){toast(e.message,true);}
}
async function watchVideoTask(taskId, onComplete) {
  for(let attempt=0;attempt<600;attempt++) {
    await new Promise(resolve=>setTimeout(resolve,1000));
    try {
      const tasks=await api('/api/tasks'); const task=tasks.find(row=>row.id===taskId);
      if(!task) return;
      if(['completed','failed','blocked'].includes(task.status)) { await refresh(); if(task.status==='completed') onComplete?.(task); else toast(task.error||`Video task ${task.status}.`,true); return; }
    } catch(error) { if(error.status===401) return; }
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
async function decidePermission(id,decision) {
  if(decision==='approved'&&!confirm('Approve this documented permission for the recorded scope?'))return;
  try { await api(`/api/permissions/${encodeURIComponent(id)}/decide`,json({decision})); await refresh(); toast(`Rights request ${decision}.`); }
  catch(error) { toast(error.message,true); }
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
$$('[data-jump]').forEach(b=>b.addEventListener('click',()=>go(b.dataset.jump)));
window.addEventListener('hashchange',()=>setPage(location.hash.slice(1)));
$('#refresh').addEventListener('click',refresh);
$('#source-form').addEventListener('submit',e=>{e.preventDefault();postForm(e.currentTarget,'/api/sources',fd=>({name:fd.get('name'),kind:fd.get('kind'),url:fd.get('url'),authorized:fd.has('authorized'),permission_scope:fd.get('permission_scope'),evidence_url:fd.get('evidence_url'),expires_at:fd.get('expires_at')?new Date(fd.get('expires_at')).toISOString():'',notes:fd.get('notes')}));});
$('#source-permission-form').addEventListener('submit',e=>{e.preventDefault();postForm(e.currentTarget,'/api/source-permissions',fd=>({source_id:fd.get('source_id'),creator:fd.get('creator'),permission_type:fd.get('permission_type'),evidence_url:fd.get('evidence_url'),evidence_text:fd.get('evidence_text'),expires_at:fd.get('expires_at')?new Date(fd.get('expires_at')).toISOString():''}));});
$('#load-youtube-uploads').addEventListener('click', async event => {
  const button = event.currentTarget;
  const status = $('#youtube-uploads-status');
  const list = $('#youtube-uploads');
  const request = new AbortController();
  youtubeUploadRequest = request;
  button.disabled = true;
  list.replaceChildren();
  status.textContent = 'Checking your authorized channel…';
  try {
    const connection = await api('/api/connections/youtube/uploads', {...json({}), signal: request.signal});
    if (request.signal.aborted) return;
    renderYouTubeConnection(connection);
    if (connection.status !== 'connected') {
      status.textContent = connection.detail;
      return;
    }
    status.textContent = connection.uploads.length
      ? `${connection.uploads.length} recent uploads. Rights review required for each.`
      : 'The authorized channel returned no recent uploads.';
    list.innerHTML = connection.uploads.map(video => `<article class="record-card">
      <h3>${esc(video.title)}</h3><p>${date(video.published_at)}</p>
      <a href="${esc(video.url)}" target="_blank" rel="noopener noreferrer">Open on YouTube</a></article>`).join('');
  } catch (error) {
    if (!request.signal.aborted) status.textContent = error.message;
  } finally {
    youtubeUploadRequest = null;
    button.disabled = false;
  }
});
$('#run-discovery').addEventListener('click',async()=>{const button=$('#run-discovery');button.disabled=true;try{const report=await api('/api/discoveries/run',json({}));await refresh();toast(`Checked ${report.checked} feeds; found ${report.new_items} new items${report.errors.length?`; ${report.errors.length} feed errors`:''}.`);}catch(e){toast(e.message,true);}finally{button.disabled=false;}});
$('#campaign-form').addEventListener('submit',async e=>{e.preventDefault();const form=e.currentTarget;const fd=new FormData(form);let rules={};try{rules=fd.get('rules').trim()?JSON.parse(fd.get('rules')):{};}catch{toast('Structured rules must be valid JSON.',true);return;}if(fd.get('deadline_at'))fd.set('deadline_at',new Date(fd.get('deadline_at')).toISOString());for(const key of ['rate_cents','max_budget_cents','minimum_payout_cents','required_views'])fd.set(key,fd.get(key)===''?'':String(Number(fd.get(key))));const data=Object.fromEntries(fd);data.rules=rules;try{await api('/api/campaigns',json(data));form.reset();await refresh();toast('Campaign recorded. It remains unaccepted until its checks and human approvals pass.');}catch(error){toast(error.message,true);}});
$('#add-campaign-shortcut').addEventListener('click',()=>{go('campaigns');$('#campaign-form input[name="name"]').focus();});
$('#video-file').addEventListener('change',e=>$('#file-name').textContent=e.target.files[0]?.name||'Local upload only · max 500 MB');
$('#upload-form').addEventListener('submit', async event => {
  event.preventDefault();
  const form = event.currentTarget;
  const file = $('#video-file', form).files[0];
  const mediaUrl = val(form, 'media_url')?.trim();
  if (Boolean(file) === Boolean(mediaUrl)) {
    toast('Choose a local video or enter one approved video link.', true);
    return;
  }
  const button = $('button', form);
  button.disabled = true;
  button.textContent = mediaUrl ? 'Fetching video…' : 'Uploading…';
  try {
    const data = new FormData();
    if (mediaUrl) data.append('media_url', mediaUrl);
    else data.append('video', file);
    const discoveryId = val(form, 'discovery_id');
    if (discoveryId) data.append('discovery_id', discoveryId);
    data.append('rights_confirmed', $('[name="rights_confirmed"]', form).checked ? 'yes' : 'no');
    data.append('rights_basis', val(form, 'rights_basis'));
    data.append('rights_scope', val(form, 'rights_scope'));
    data.append('evidence_url', val(form, 'evidence_url'));
    const expiresAt = val(form, 'expires_at');
    data.append('expires_at', expiresAt ? new Date(expiresAt).toISOString() : '');
    const uploaded = await api('/api/upload', { method: 'POST', body: data });
    const m = uploaded.metadata;
    $('#upload-result').textContent = `${uploaded.filename} · ${(uploaded.bytes/1024/1024).toFixed(1)} MB · ${m.width}×${m.height} · ${Number(m.duration_seconds).toFixed(2)}s · ${m.video_codec}${m.audio_codec?` + ${m.audio_codec}`:''} · ${uploaded.validation} · rights review pending`;
    form.reset();
    $('#file-name').textContent = 'Local upload only · max 500 MB';
    await refresh();
    toast('Video validated and stored; clipping remains blocked until rights approval.');
  } catch (error) {
    toast(error.message, true);
  } finally {
    button.disabled = false;
    button.textContent = 'Upload and request rights review';
  }
});
$('#campaign-asset-permission-form').addEventListener('submit',e=>{e.preventDefault();postForm(e.currentTarget,'/api/permissions',fd=>({source_id:fd.get('source_id'),asset_id:fd.get('asset_id'),rights_basis:'creator_authorization',scope:fd.get('scope'),evidence_url:fd.get('evidence_url')}));});
$('#clip-form').addEventListener('submit',e=>{e.preventDefault();postForm(e.currentTarget,'/api/clips',fd=>({source_id:fd.get('source_id'),campaign_id:fd.get('campaign_id')||null,source_name:state.uploads.find(u=>u.id===fd.get('source_id'))?.filename||'Manual upload',title:fd.get('title'),moment_seconds:Number(fd.get('moment_seconds')),after_seconds:Number(fd.get('after_seconds')),caption:fd.get('caption')}));});
$('#suggest-moments').addEventListener('click',async()=>{const source_id=$('#clip-source').value;const campaign_id=$('#clip-campaign').value||null;if(!source_id){toast('Upload and select a source video first.',true);return;}const button=$('#suggest-moments');button.disabled=true;button.textContent='Queueing analysis…';try{const task=await api('/api/discover/moments',json({source_id,campaign_id}));$('#moment-suggestions').innerHTML='<div class="validation-note">Audio and visual scene analysis is running in the persistent video queue. Candidates require human review.</div>';toast('Moment analysis queued.');watchVideoTask(task.task_id,async()=>{const moments=await api(`/api/moments?source_id=${encodeURIComponent(source_id)}`);const items=moments.map(m=>`<div class="record-row"><div class="record-main"><h3>${Number(m.seconds).toFixed(1)} seconds · score ${Number(m.score).toFixed(2)}</h3><p>${esc(m.signals.join(' + '))} · FFmpeg detection suggests review only; it does not predict virality.</p></div><button class="button secondary" data-use-moment="${Number(m.seconds)}">Use moment</button></div>`).join('');$('#moment-suggestions').innerHTML=items||'<div class="validation-note">No candidate windows found. Mark a moment manually.</div>';$$('[data-use-moment]').forEach(el=>el.addEventListener('click',()=>{$('#clip-form [name="moment_seconds"]').value=el.dataset.useMoment;$('#clip-form [name="title"]').value=`Detected moment at ${Number(el.dataset.useMoment).toFixed(1)}s`;}));toast(`FFmpeg found ${moments.length} candidate(s). Review the source before clipping.`);});}catch(err){toast(err.message,true);}finally{button.disabled=false;button.textContent='Analyze audio and scene changes';}});
$('#submission-status').addEventListener('change',e=>{const needs=e.target.value!=='prepared';$('.evidence-field').classList.toggle('hidden',!needs);$('.confirm-field').classList.toggle('hidden',!needs);$$('.campaign-outcome-field').forEach(el=>el.classList.toggle('hidden',!needs));$('.evidence-field input').required=needs;$('.confirm-field input').required=needs;});
$('#check-youtube').addEventListener('click', async event => {
  const button = event.currentTarget;
  button.disabled = true;
  try { renderYouTubeConnection(await api('/api/connections/youtube/check', json({}))); }
  catch (error) { toast(error.message, true); }
  finally { button.disabled = false; }
});
$('#distribution-request-form').addEventListener('change', event => {
  if (event.target.name === 'clip_id') renderDistributionPermissions();
  if (['clip_id', 'platform', 'permission_id'].includes(event.target.name)) {
    event.currentTarget.elements.scope_confirmed.checked = false;
  }
});
$('#distribution-request-form').addEventListener('submit', async event => {
  event.preventDefault();
  const form = event.currentTarget;
  const data = new FormData(form);
  try {
    await api('/api/distribution-requests', json({
      clip_id: data.get('clip_id'), platform: data.get('platform'),
      permission_id: data.get('permission_id'), scope_confirmed: data.has('scope_confirmed'),
      scheduled_at: new Date(data.get('scheduled_at')).toISOString(),
    }));
    form.reset();
    await refresh();
    toast('Publishing request saved.');
  } catch (error) { toast(error.message, true); }
});
$('#submission-clip').addEventListener('change',e=>{const clip=state.clips.find(row=>row.id===e.target.value);const campaign=state.campaigns.find(row=>row.id===clip?.campaign_id);if(campaign)$('#submission-form [name="platform"]').value=campaign.platform||'';});
$('#submission-form').addEventListener('submit',e=>{e.preventDefault();postForm(e.currentTarget,'/api/submissions',fd=>{const clip=state.clips.find(row=>row.id===fd.get('clip_id'));const campaign_id=clip?.campaign_id||null;return {clip_id:fd.get('clip_id'),campaign_id,platform:fd.get('platform'),status:fd.get('status'),evidence_url:fd.get('evidence_url'),confirmed:fd.has('confirmed'),conditions_confirmed:fd.has('conditions_confirmed'),views_count:fd.get('views_count')===''?null:Number(fd.get('views_count')),views_evidence_url:fd.get('views_evidence_url'),confirmation_note:fd.get('confirmation_note')};});});
$('#ledger-form').addEventListener('submit',e=>{e.preventDefault();postForm(e.currentTarget,'/api/ledger',fd=>({kind:fd.get('kind'),amount_cents:fd.get('amount_cents')===''?null:Number(fd.get('amount_cents')),record_type:fd.get('record_type'),verification:fd.get('verification'),status:fd.get('status'),evidence_url:fd.get('evidence_url'),campaign_id:fd.get('campaign_id')||null,reference:fd.get('reference'),occurred_at:fd.get('occurred_at')?new Date(fd.get('occurred_at')).toISOString():undefined,notes:fd.get('notes')}));});
$('#ledger-form [name="verification"]').addEventListener('change',e=>{$('#ledger-form [name="evidence_url"]').required=e.target.value==='verified';});
$('#ledger-form').addEventListener('reset',()=>setTimeout(()=>{$('#ledger-form [name="evidence_url"]').required=$('#ledger-form [name="verification"]').value==='verified';},0));
$$('[data-open-ledger]').forEach(b=>b.addEventListener('click',()=>{$('#ledger-panel').scrollIntoView({behavior:'smooth'});$('#ledger-form input[name="amount_cents"]').focus();}));
$('#new-approval').addEventListener('click',async()=>{const kind=prompt('Approval type (e.g. rights_exception, licensing, paid_action):');if(!kind)return;const details=prompt('Describe the action and what must be reviewed:');if(!details)return;try{await api('/api/approvals',json({kind,details}));await refresh();toast('Approval request saved as pending.');}catch(e){toast(e.message,true);}});
$('#add-task').addEventListener('click',async()=>{const kind=prompt('Manual task type (e.g. review_clip, check_source, prepare_submission):');if(!kind)return;try{await api('/api/tasks',json({kind,payload:{created_manually:true}}));await refresh();toast('Manual task recorded. Video tasks are processed by the background worker.');}catch(e){toast(e.message,true);}});
async function initialize() {
  try {
    const session=await api('/api/auth/status');
    $('#logout').hidden=!session.required;
    $('#auth-gate').hidden=!session.required||session.authenticated;
    if(session.required&&!session.authenticated){clearYouTubeUploads('Sign in to check your recent uploads.');$('#health-pill').innerHTML='<i style="background:#e2aa54"></i> Sign in required';return;}
    setPage(location.hash.slice(1)||'command');
    await refresh();
  } catch(error) { $('#health-pill').innerHTML='<i style="background:#d8755b"></i> API unavailable';toast(error.message,true); }
}
$('#auth-form').addEventListener('submit', async event => {
  event.preventDefault();
  const form = event.currentTarget;
  const button = $('button', form);
  button.disabled = true;
  $('#auth-error').textContent = '';
  try {
    await api('/api/auth/session', json({ token: new FormData(form).get('token') }));
    form.reset();
    await initialize();
  } catch (error) {
    $('#auth-error').textContent = error.message;
  } finally {
    button.disabled = false;
  }
});
$('#logout').addEventListener('click',async()=>{try{await api('/api/auth/logout',json({}));await initialize();}catch(error){toast(error.message,true);}});
const contrast = $('#high-contrast');
try { contrast.checked = localStorage.getItem('clipit-high-contrast') === 'true'; } catch {}
document.documentElement.classList.toggle('high-contrast', contrast.checked);
contrast.addEventListener('change', () => {
  document.documentElement.classList.toggle('high-contrast', contrast.checked);
  try {
    localStorage.setItem('clipit-high-contrast', String(contrast.checked));
    $('#appearance-status').textContent = 'Appearance saved in this browser.';
  } catch {
    $('#appearance-status').textContent = 'Appearance changed for this session.';
  }
});
$('#mobile-more').addEventListener('keydown', event => {
  if (event.key !== 'Escape') return;
  event.currentTarget.open = false;
  $('summary', event.currentTarget).focus();
});
setPage(location.hash.slice(1)||'command'); initialize();

