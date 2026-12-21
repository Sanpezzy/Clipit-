// Procedural artwork, independent of the workspace's real metrics.
function drawSignal() {
  const canvas = document.getElementById('signal');
  const w = canvas.clientWidth, h = canvas.clientHeight;
  if (!w || !h) return;
  const scale = Math.min(devicePixelRatio, 2);
  canvas.width = w * scale;
  canvas.height = h * scale;
  const ctx = canvas.getContext('2d');
  ctx.scale(w / 720 * scale, h / 400 * scale);
  for (let x=24; x<720; x+=18) {
    for (let y=12; y<400; y+=18) {
      ctx.fillStyle = 'rgba(207,255,184,' + x/5000 + ')';
      ctx.fillRect(x,y,1.3,1.3);
    }
  }
  const light = ctx.createLinearGradient(0,0,720,0);
  ['#abff4400','#baff55aa','#eeffb6','#aaff35','#efffb0','#aaff4b55'].forEach((color,i)=>light.addColorStop(i/5,color));
  ctx.strokeStyle = light;
  for (let i=0; i<90; i++) {
    ctx.globalAlpha = .16 + .42*Math.pow(Math.cos(i/29),8);
    ctx.beginPath();
    const t = i/90;
    for (let x=0; x<=720; x+=3) {
      const amplitude = 100*Math.sin(x/210)**2 + 27;
      const y = 205 + amplitude*Math.sin(x/74+t*2.6)*Math.cos(x/154-t*1.4) + 28*Math.cos(x/38+t*3);
      ctx.lineTo(x,y);
    }
    ctx.stroke();
  }
  ctx.globalAlpha = 1;
  ctx.translate(395,202);
  ctx.transform(1,-.18,0,1,0,0);
  for (const n of [-3,3,-2,2,-1,1,0]) {
    ctx.save();
    ctx.translate(n*55,n*6);
    ctx.scale(1,1-Math.abs(n)*.105);
    const glass = ctx.createLinearGradient(-75,-128,75,128);
    glass.addColorStop(0,n?'#dbffb625':'#d9ff9577');
    glass.addColorStop(.48,n?'#16201b55':'#152011eb');
    glass.addColorStop(1,n?'#91de3722':'#93dd274d');
    ctx.fillStyle=glass;
    ctx.strokeStyle=n?'#ccff9466':'#e0ffb1';
    ctx.lineWidth=n?1:2;
    ctx.beginPath();
    ctx.roundRect(-75,-128,150,256,18);
    ctx.fill();
    ctx.stroke();
    ctx.restore();
  }
  ctx.fillStyle='#c1ff59';
  ctx.shadowColor='#baff42';
  ctx.shadowBlur=25;
  ctx.beginPath();
  ctx.moveTo(-19,-33);
  ctx.lineTo(35,0);
  ctx.lineTo(-19,33);
  ctx.closePath();
  ctx.fill();
  ctx.shadowBlur=0;
  for(let i=-10;i<=10;i++){
    const height=5+19*Math.sin(i*1.82)**2*Math.cos(i*.2)**2;
    ctx.fillRect(i*5-1,88-height/2,2,height);
  }
  ctx.font='bold 12px monospace';
  ctx.fillText('9 : 16',-21,-91);
}
new ResizeObserver(drawSignal).observe(document.getElementById('signal'));

function updateQueue() {
  const counts = {
    rights: state.permissions.filter(p=>p.effective_status==='pending').length,
    analysis: state.uploads.filter(u=>u.rights_status==='approved').length,
    review: state.clips.filter(c=>c.status==='needs_review' && c.output_path && c.quality==='passed').length,
    delivery: state.clips.filter(c=>c.status==='approved').length
  };
  for(const [stage,count] of Object.entries(counts)){
    document.querySelector('[data-stage="'+stage+'"] b').textContent=count;
  }
}

function openPanel(route, selector) {
  go(route);
  const panel=document.querySelector(selector);
  focusTarget(panel);
  panel.scrollIntoView({block:'center'});
}

document.getElementById('start-video').onclick=()=>openPanel('clips','#upload-form');
document.getElementById('review-upload').onclick=()=>openPanel('operations','#permissions-list');
document.querySelector('[data-stage="rights"]').onclick=()=>openPanel('operations','#permissions-list');
document.querySelector('[data-stage="review"]').onclick=()=>openPanel('clips','#clips-list');
function prepareDelivery(clipId) {
  const form = document.getElementById('distribution-request-form');
  const clips = form.elements.clip_id;
  if (clipId || (!clips.value && clips.options.length===2)) {
    clips.value = clipId || clips.options[1].value;
    clips.dispatchEvent(new Event('change', {bubbles:true}));
    const rights = form.elements.permission_id;
    if (rights.options.length===2) rights.selectedIndex=1;
  }
  openPanel('distribution','#distribution-request-form');
}
document.querySelector('[data-stage="delivery"]').onclick=()=>prepareDelivery();
document.querySelector('[data-stage="analysis"]').onclick=()=>{
  openPanel('clips','#clip-form');
  const approved=state.uploads.filter(u=>u.rights_status==='approved');
  const input=document.getElementById('clip-source');
  if(!input.value && approved.length===1){
    input.value=approved[0].id;
    input.dispatchEvent(new Event('change'));
  }
  input.focus();
};
