const officeForm=$('#office-form');
const officeHints={
  hq_research:['Search terms','Email marketing',100],
  hq_copy:['Text to edit','Paste your draft here',2000],
  hq_quote:['Price, costs and fees in USD','90, 25, 5',48],
  hq_motion:['Title for a 3-second MP4','New ideas in motion',72],
  hq_audit:['','',0]
};
const drafts={};
let previousKind='hq_research';
officeForm.elements.kind.onchange=()=>{
  const field=officeForm.elements.brief, kind=officeForm.elements.kind.value;
  drafts[previousKind]=field.value;
  previousKind=kind;
  const [label,example,max]=officeHints[kind];
  field.disabled=$('#office-field').hidden=!max;
  field.maxLength=max;
  field.placeholder=example;
  field.value=drafts[kind]||'';
  $('#office-label').textContent=label;
  $('#office-feedback').textContent='';
};
officeForm.onsubmit=e=>{
  e.preventDefault();
  const status=$('#office-feedback');
  busyAction($('button',officeForm),'Assigning…',async()=>{
    try {
      const task=await api('/api/hq/assign',json(Object.fromEntries(new FormData(officeForm))));
      status.textContent='Assigned job '+task.task_id.slice(0,8)+'.';
      await refresh();
      focusTarget($('#hq-history'));
    } catch(error){status.textContent=error.message;}
  });
};
let officePage=0,officeQuery='',requestNumber=0;
async function findTools(page){
  const number=++requestNumber;
  $('#office-count').textContent='Searching…';
  $('#office-next').disabled=$('#office-prev').disabled=true;
  $('#office-results').replaceChildren();
  try {
    const result=await api('/api/hq/tools?q='+encodeURIComponent(officeQuery)+'&page='+page);
    if (number!==requestNumber) return;
    officePage=page;
    $('#office-count').textContent=result.projects+' projects · '+result.skills+' skill files · '+result.count+' matches'+(result.count?' · Page '+(page+1):'');
    for(const item of result.items){
      const a=document.createElement('a');
      a.href=item.url;
      a.target='_blank';
      a.rel='noopener noreferrer';
      a.textContent=item.name+(item.skill?' / '+item.skill:'')+' ↗';
      $('#office-results').append(a);
    }
    $('#office-prev').disabled=!page;
    $('#office-next').disabled=(page+1)*15>=result.count;
  } catch(error){if(number===requestNumber) $('#office-count').textContent=error.message;}
}
$('#office-library').ontoggle=e=>{if(e.target.open)findTools(officePage);};
$('#office-search').onsubmit=e=>{e.preventDefault();officeQuery=e.target.elements.q.value;findTools(0);};
$('#office-prev').onclick=()=>findTools(officePage-1);
$('#office-next').onclick=()=>findTools(officePage+1);
