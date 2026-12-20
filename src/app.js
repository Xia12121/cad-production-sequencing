'use strict';
const $ = id => document.getElementById(id);
const esc = text => String(text ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const num = (n, digits=1) => n.toLocaleString('en-US',{maximumFractionDigits:digits});
const pct = n => (100*n).toFixed(1)+'%';
const usd = n => n.toLocaleString('en-US',{style:'currency',currency:'USD',minimumFractionDigits:2,maximumFractionDigits:2});
const pad = n => String(n).padStart(2,'0');
const dot = color => '<span class="dot" style="--color:'+color+'"></span>';
const prop = (label,value) => '<div class="prop"><dt>'+esc(label)+'</dt><dd class="clip" title="'+esc(value)+'">'+esc(value)+'</dd></div>';
const colors = ['#4788f5','#29b49e','#f3a142','#9573ef','#ea7183','#46afd7','#dd7846','#7792b7'];
const silver = '#a6a6a6';
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
const demoLabels = ['Cup lid','Phone stand','Bottle','Desk tray','Drawer pull'];
// The STEP demo assigns colors by cluster discovery order, independently of names.
const demoPalette = [4,3,0,1,2,5,6,7].map(index=>colors[index]);
const familyNotes = {
  'Cup lid':'A shared 90 mm socket fits the same cup. The opening, grip and top profile vary.',
  'Bottle':'Each design has a neck and a larger body. The shoulders, grip and closure vary.',
  'Phone stand':'Each stand has a base and a front lip. The support behind the phone varies.',
  'Desk tray':'A shallow base holds different arrangements of pockets, channels and dividers.',
  'Drawer pull':'Two mounting points support different grip profiles, from an arch to a recessed scoop.'
};
function viewpoint(p) {
  const v=Viewer.initial();
  if(!isDemo)return v;
  const family=p.label||p.family;
  if(family==='Bottle') {v.el=.34;v.az=.46}
  if(family==='Drawer pull') {v.el=.48;v.az=.48}
  if(family==='Desk tray') {v.el=.82;v.az=.47}
  if(family==='Phone stand') {v.el=.5;v.az=.54}
  return v;
}

const data = JSON.parse($('data').textContent), demo = JSON.parse($('demo').textContent);
let original=[], optimized=[], order=[], settings={...Planner.defaults}, warnings=[], step=0;
let previewFocus=false;
let timer, asList=false, isDemo=true, mapInfo=new Map(), tiles=new Map(), selected, baseline, summary;
let sourceFiles=new Map();
let camera=Viewer.initial(), paintFrame, finalFrame, toastTimer;
let phase='original', flight=0, animations=[];
const processData = p => Boolean(p.material || p.fixture || p.tools?.length);

async function decompress(b64) {
  const bytes = Uint8Array.from(atob(b64), c=>c.charCodeAt(0));
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
  return new Response(stream).arrayBuffer();
}
async function init() {
  const meshes=JSON.parse($('meshes').textContent);
  await Promise.all(demo.parts.map(async p => {p.positions=new Float32Array(await decompress(meshes[p.id]));}));
  loadDemo();
}
function loadDemo(process=false) {
  const parts = process ? Cad.merge(data,demo.parts) : demo.parts;
  startBatch(parts,process?'Demo + process data':'STEP demo',true,[]);
}
function message(text) {
  clearTimeout(toastTimer);
  $('toast').textContent=text;
  $('toast').hidden=false;
  toastTimer=setTimeout(()=>{$('toast').hidden=true},3100);
}
function startBatch(parts,name,synthetic,issues,files=new Map()) {
  cancelFlight();
  sourceFiles=files;
  $('exportZip').hidden=!synthetic&&!files.size;
  stop();
  original=parts; isDemo=synthetic; warnings=issues; step=0; selected=null;
  $('compareOrders').hidden=!synthetic || parts.some(processData);
  $('batchName').textContent=name;
  $('batchName').title=name;
  $('notice').hidden=!issues.length;
  $('notice').innerHTML='<details><summary>'+issues.length+' import notes · Review skipped or incomplete tasks</summary>'+issues.map(esc).join('<br>')+'</details>';
  camera=Viewer.initial();
  mapInfo=annotate(parts);
  const labels=new Set(parts.map(p=>mapInfo.get(p).label));
  const groupWord=hasFamilyNames(parts)?'families':'shape groups';
  $('batchStats').innerHTML=parts.length+' parts <b>·</b> '+labels.size+' '+(labels.size===1?(groupWord==='families'?'family':'shape group'):groupWord);
  $('grid').replaceChildren();
  tiles=new Map();
  for (const p of parts) {
    const tile=document.createElement('button');
    tile.className='tile';
    if(isDemo && ['Drawer pull','Desk tray'].includes(p.label||p.family))tile.classList.add('wideProduct');
    tile.innerHTML='<span class="number"></span><canvas></canvas>';
    const info=mapInfo.get(p);
    if(p.variant) {
      const name=document.createElement('span');
      name.className='variant';
      name.textContent=p.variant;
      tile.append(name);
    }
    tile.onclick=()=>{stop(); select(order.indexOf(p),true)};
    // Cache both materials. The colored render stays outside the document
    // until the last moving part arrives at its destination.
    info.plain=tile.querySelector('canvas');
    info.tint=document.createElement('canvas');
    const small=parts.length<=35;
    for(const [canvas,color] of [[info.plain,silver],[info.tint,info.color]]) {
      Viewer.render(canvas,p,color,small?240:182,small?153:144,viewpoint(p),false,small ? .94 : info.size);
    }
    tiles.set(p,tile);
  }
  $('grid').classList.toggle('short',parts.length<=50);
  $('grid').classList.toggle('collection',parts.length>=22 && parts.length<=35);
  $('grid').classList.toggle('named',parts.every(p=>p.variant));
  recalculate(false);
  $('planRuns').disabled=false;
}
function hasFamilyNames(parts) {
  return parts.every(p=>mapInfo.get(p).label===(p.label||p.family));
}
// The geometry demo and unlabelled imports use average linkage for display.
// These assignments never feed back into the sequence optimizer.
function annotate(parts) {
  const info=new Map();
  function paint(items,color,label) {
    const max=Math.max(...items.map(p=>Math.max(...p.dimensions)));
    for(const p of items) {
      const ratio=Math.max(...p.dimensions)/max;
      info.set(p,{color,label,size:Math.max(.68,.93*Math.sqrt(ratio))});
    }
  }
  if(isDemo && !parts.some(processData)) {
    // Project to measured quantities only. Even file IDs and empty fields
    // stay outside the clustering input. Map references back after the cut.
    const models=new Map(parts.map(p=>{
      const {dimensions,area,volume,signature}=p;
      return [{dimensions,area,volume,signature},p];
    }));
    const groups=ShapeGroups.cluster([...models.keys()]).map((members,i)=>({
      color:demoPalette[i%demoPalette.length],
      items:members.map(m=>models.get(m))
    }));
    const names=groups.map(({items})=>{
      const name=items[0].label;
      return name && items.every(p=>p.label===name)?name:null;
    });
    groups.forEach(({items,color},i)=>{
      // Distinct clusters must remain distinct even if a reference name repeats.
      const name=names[i];
      const unique=name && names.indexOf(name)===names.lastIndexOf(name);
      paint(items,color,unique?name:'Group '+(i+1));
    });
    return info;
  }
  const groups=new Map(), unknown=[];
  function setLabel(p,label) {
    if(!groups.has(label)) groups.set(label,[]);
    groups.get(label).push(p);
  }
  for(const p of parts) {
    if(p.label || p.family) setLabel(p,p.label||p.family);
    else unknown.push(p);
  }
  if(unknown.length) {
    const clusters=ShapeGroups.cluster(unknown);
    clusters.forEach((c,i)=>c.forEach(p=>setLabel(p,'Group '+(i+1))));
  }
  let i=0;
  for(const [label,items] of groups) {
    const index = isDemo ? demoLabels.indexOf(label) : i;
    const color=colors[index%colors.length] || colors[0];
    paint(items,color,label);
    i++;
  }
  return info;
}
function recalculate(animate=true) {
  const active=animate && order===optimized;
  baseline=Report.summarize(original,settings);
  optimized=Planner.optimize(original,settings);
  summary=Report.summarize(optimized,settings);
  $('rate').textContent=usd(settings.rate)+'/hr · '+(original.some(processData)?'Process data included':'Geometry only');
  setOrder(active,animate);
}
function switches(list) {
  let count=0;
  for(let i=1;i<list.length;i++) if(mapInfo.get(list[i-1]).label!==mapInfo.get(list[i]).label) count++;
  return count;
}
// Compare the same jobs, without mutating the selected route or its exports.
$('compareOrders').onclick=()=>{
  stop();
  // Map insertion order preserves the first appearance of each inferred
  // cluster. Its members keep their input order, with no routing inside it.
  const groups=new Map();
  for(const p of original) {
    const key=mapInfo.get(p).label;
    if(!groups.has(key))groups.set(key,[]);
    groups.get(key).push(p);
  }
  const routes=[
    ['File order','Keep the input sequence.',original],
    ['Groups only','Keep file order within each group.',[...groups.values()].flat()],
    ['Nearest neighbor','Start at '+original[0].id+' and add the closest unused part.',Planner.nearestFirst(original,settings)],
    ['Multi-start + 2-opt','Try every start and reverse sections to reduce setup.',optimized]
  ].map(([name,note,parts])=>({
    name,note,parts,changes:switches(parts),...Planner.summarize(parts,settings),
    times:parts.slice(1).map((p,i)=>Planner.transition(parts[i],p,settings).minutes)
  }));
  const max=Math.max(...routes.flatMap(r=>r.times));
  const ceiling=max?Math.ceil(max*10)/10:0;
  $('ordersIntro').textContent=original.length+' parts at '+usd(settings.rate)+'/hr. Select a bar to inspect the changeover between two consecutive jobs.';
  $('profiles').innerHTML='<div class="profile head"><span>Order</span><span>Setup per changeover <small>0–'+num(ceiling)+' min</small></span><span>Group switches</span><span>Est. setup</span><span>Est. cost</span></div>';
  let active;
  const inspect=(route,i,bar)=>{
    active?.setAttribute('aria-pressed','false');
    active=bar;
    bar.setAttribute('aria-pressed','true');
    const a=route.parts[i], b=route.parts[i+1];
    const product=p=>'<div class="edgeProduct"><canvas></canvas><div>'+esc(p.variant)+'<small>'+esc(p.id)+'</small></div></div>';
    $('edgeDetail').innerHTML='<div class="edgeLabel">'+route.name+'<small>Positions '+pad(i+1)+' → '+pad(i+2)+'</small></div>'+
      '<div class="edgePair">'+product(a)+icon('arrow')+product(b)+'</div>'+
      '<div class="edgeValue">'+pct(Report.similarity(a,b))+' similar<small>'+route.times[i].toFixed(2)+' min · '+usd(route.times[i]*settings.rate/60)+'</small></div>';
    $('edgeDetail').querySelectorAll('canvas').forEach((canvas,j)=>{
      const info=mapInfo.get(j?b:a);
      canvas.width=240; canvas.height=153;
      canvas.getContext('2d').drawImage(phase==='optimized'?info.tint:info.plain,0,0);
    });
  };
  for(const [index,route] of routes.entries()) {
    const row=document.createElement('div');
    row.className='profile'+(index===3?' refined':'');
    row.innerHTML='<div class="method">'+route.name+'<small>'+route.note+'</small></div>'+
      '<div class="bars" role="group" aria-label="'+route.name+' changeovers"></div>'+
      '<div class="switchCount">'+route.changes+'<small> switches</small></div>'+
      '<strong>'+route.minutes.toFixed(2)+' <span>min</span></strong><div class="orderCost">'+usd(route.cost)+'</div>';
    const bars=row.querySelector('.bars');
    route.times.forEach((time,i)=>{
      const bar=document.createElement('button');
      bar.title=route.parts[i].id+' → '+route.parts[i+1].id+' · '+time.toFixed(2)+' min';
      bar.setAttribute('aria-label',route.name+' · '+bar.title);
      bar.setAttribute('aria-pressed','false');
      bar.tabIndex=i===0?0:-1;
      bar.style.setProperty('--level',(ceiling?100*time/ceiling:0)+'%');
      bar.onclick=()=>{
        bars.querySelector('[tabindex="0"]').tabIndex=-1;
        bar.tabIndex=0;
        inspect(route,i,bar);
      };
      bar.onkeydown=e=>{
        const next=e.key==='ArrowRight'?bar.nextElementSibling:e.key==='ArrowLeft'?bar.previousElementSibling:null;
        if(next){e.preventDefault();next.focus();next.click()}
      };
      bars.append(bar);
    });
    $('profiles').append(row);
  }
  const grouped=routes[1], refined=routes[3], saved=grouped.minutes-refined.minutes;
  const same=grouped.changes===refined.changes;
  $('orderInsight').innerHTML=saved>1e-6?
    (same?'Both grouping and the full search switch groups '+refined.changes+' times. ':'')+
      'Refining the order cuts estimated setup by another <b>'+saved.toFixed(2)+' minutes</b>.':
    'All changeovers have the same estimated duration at these settings. Group switches still count changes in shape group.';
  const lid=phase==='optimized'?optimized.findIndex(p=>p.variant==='Flip top'):-1;
  const first=lid>0?routes[3]:routes[0];
  inspect(first,Math.max(lid-1,0),$('profiles').querySelectorAll('.bars')[lid>0?3:0].children[Math.max(lid-1,0)]);
  $('ordersDialog').showModal();
};
function showMetrics(active) {
  const known=hasFamilyNames(original);
  const metric=(symbol,label,before,after,format,lower,tooltip) => {
    const a=format(before), b=format(after);
    const improvement=(lower?1:-1)*(before-after);
    let delta='';
    if(active && Math.abs(improvement)>1e-6 && before>0) {
      const trend=after<before?'fall':'rise';
      const value=symbol==='similar'?num(Math.abs(improvement*100),1)+' pp':num(Math.abs(improvement/before*100),1)+'%';
      delta='<span class="delta '+(improvement<0?'bad':'')+'">'+icon(trend)+value+'</span>';
    }
    const numbers=active?'<span class="before">'+a+'</span>'+icon('arrow')+'<strong>'+b+'</strong>'+delta:'<strong>'+a+'</strong>';
    return '<div class="metric" title="'+esc(tooltip)+'"><div class="metricLabel">'+icon(symbol)+label+'</div><div class="metricValues">'+numbers+'</div></div>';
  };
  const old=switches(original), next=switches(optimized);
  $('metrics').innerHTML=
    metric('layers',known?'Family changes':'Group changes',old,next,String,true,'Consecutive jobs in different '+(known?'families.':'display groups.'))+
    metric('similar','Avg. similarity',baseline.similarity,summary.similarity,pct,false,'Mean geometry similarity across adjacent jobs. The change is in percentage points.')+
    metric('clock','Est. setup time (min)',baseline.minutes,summary.minutes,n=>n.toFixed(1),true,'Estimated time spent on changeovers only.')+
    metric('cost','Est. setup cost',baseline.cost,summary.cost,n=>n>=1000?'$'+num(n,0):usd(n),true,'At the selected hourly rate, estimated savings are '+usd(baseline.cost-summary.cost)+'.');
}
function fitMetrics() {
  const cells=[...document.querySelectorAll('.metric')];
  for (const cell of cells) {
    cell.classList.remove('compact','less','small');
    const row=cell.querySelector('.metricValues');
    for(const cls of ['compact','less','small']) {
      if(row.scrollWidth<=row.clientWidth+1)break;
      cell.classList.add(cls);
    }
  }
}
new ResizeObserver(fitMetrics).observe($('metrics'));
// Motion and material are separate phases. A new selection invalidates
// every pending completion, including a reveal interrupted halfway through.
function cancelFlight() {
  flight++;
  for(const animation of animations) animation.cancel();
  animations=[];
  $('modelTint').hidden=true;
  $('modelTint').width=0;
}
function animateNode(node,frames,options) {
  const animation=node.animate(frames,{...options,fill:'backwards'});
  animations.push(animation);
  return animation.finished.catch(()=>{}); // Cancellation is expected on rapid toggles.
}
function presentation(state) {
  phase=state;
  $('grid').dataset.phase=state;
  const ready=state==='optimized', legend=new Map();
  order.forEach((p,i)=>{
    const tile=tiles.get(p), info=mapInfo.get(p);
    tile.title=[pad(i+1),p.id,ready?info.label:'',p.variant].filter(Boolean).join(' · ');
    tile.setAttribute('aria-label',tile.title);
    if(ready) {
      info.plain.replaceWith(info.tint);
      legend.set(info.label,info.color);
    } else {
      if(!info.plain.parentNode) info.tint.replaceWith(info.plain);
      else info.tint.remove();
    }
  });
  const hint=state==='moving'?(order===optimized?'Sequencing similar parts…':'Restoring the input order…'):
    state==='revealing'?'Revealing groups…':'Select Optimized to bring similar parts together.';
  if(!ready) {
    $('legend').innerHTML='<span class="orderHint">'+icon(state==='original'?'shuffle':'sort')+hint+'</span>';
  } else if(isDemo && hasFamilyNames(order)) {
    $('legend').innerHTML='<span class="compareLabel">Compare designs</span>';
    for(const [label,color] of legend) {
      const button=document.createElement('button');
      button.className='legendItem';
      button.title='Compare '+label.toLowerCase()+' designs';
      button.innerHTML=dot(color)+esc(label)+icon('right');
      button.onclick=()=>compareFamily(label);
      $('legend').append(button);
    }
  } else {
    $('legend').innerHTML=legend.size>10?'<span>Colors repeat across '+legend.size+' groups. Select any part for details.</span>':
      [...legend].map(([label,color])=>'<span class="legendItem">'+dot(color)+esc(label)+'</span>').join('');
  }
  if(asList) tableView();
  else $('rows').replaceChildren();
  showMetrics(ready);
  fitMetrics();
}
// A shallow perpendicular bend separates parts moving in opposite directions.
// Sequence numbers stay in place, so the destination grid remains readable.
function pathFrames(start,end,bounds) {
  const x=start.left-end.left+(start.width-end.width)/2;
  const y=start.top-end.top+(start.height-end.height)/2;
  const distance=Math.hypot(x,y);
  const bend=Math.min(.14,44/Math.max(1,distance));
  // Bend edge-to-edge paths inward to keep the silhouette inside the map.
  let bowX=-y*bend, bowY=x*bend;
  if(Math.max(start.left,end.left)<bounds.left+44) bowX=Math.abs(bowX);
  if(Math.min(start.right,end.right)>bounds.right-44) bowX=-Math.abs(bowX);
  if(Math.max(start.top,end.top)<bounds.top+44) bowY=Math.abs(bowY);
  if(Math.min(start.bottom,end.bottom)>bounds.bottom-44) bowY=-Math.abs(bowY);
  return Array.from({length:17},(_,i)=>{
    const t=i/16, arc=4*t*(1-t);
    const dx=x*(1-t)+bowX*arc, dy=y*(1-t)+bowY*arc;
    const scale=1-arc*Math.min(.24,distance/1300);
    return {transform:'translate3d('+dx+'px,'+dy+'px,0) scale('+scale+')',opacity:1-.13*arc};
  });
}
async function arrange(token,starts,active) {
  const bounds=$('grid').getBoundingClientRect();
  const frames=order.map(p=>mapInfo.get(p).plain.getBoundingClientRect());
  const moves=order.map((p,i)=>{
    const progress=i/(order.length-1);
    const node=mapInfo.get(p).plain;
    return animateNode(node,pathFrames(starts.get(p),frames[i],bounds),{
      duration:active?1100:470,delay:progress*(active?720:150),easing:'cubic-bezier(.38,0,.19,1)'
    });
  });
  await Promise.all(moves);
  if(token!==flight) return;
  if(active) {
    presentation('revealing');
    const groups=[...new Set(order.map(p=>mapInfo.get(p).label))];
    const delay=p=>360*groups.indexOf(mapInfo.get(p).label)/Math.max(1,groups.length-1);
    const fade=(node,p)=>animateNode(node,[{opacity:0},{opacity:1}],{
      delay:delay(p),duration:460,easing:'cubic-bezier(.28,0,.24,1)'
    });
    const canvas=$('model'), tint=$('modelTint');
    Viewer.render(tint,selected,mapInfo.get(selected).color,canvas.width,canvas.height,camera,false,.71);
    tint.hidden=false;
    const fades=order.map(p=>{
      const {plain,tint}=mapInfo.get(p);
      plain.after(tint);
      return fade(tint,p);
    });
    fades.push(fade(tint,selected));
    await Promise.all(fades);
    if(token!==flight) return;
    if(tint.width) canvas.getContext('2d').drawImage(tint,0,0);
    tint.hidden=true;
  }
  animations=[];
  presentation(active?'optimized':'original');
  select(step,false,true);
}
function setOrder(active,animate=true) {
  if(!original.length)return;
  stop();
  const target=active?optimized:original;
  const move=animate && !asList && !reducedMotion.matches &&
    (phase==='moving' || target.some((p,i)=>p!==order[i]));
  const starts=new Map();
  if(move) {
    for(const [p,tile] of tiles) starts.set(p,tile.querySelector('canvas').getBoundingClientRect());
  }
  cancelFlight();
  order=target;
  $('original').setAttribute('aria-pressed',!active);
  $('optimized').setAttribute('aria-pressed',active);
  $('exportLabel').textContent=(active?'Optimized':'Original')+' · '+order.length+' jobs';
  const fragment=document.createDocumentFragment();
  order.forEach((p,i)=>{
    const tile=tiles.get(p);
    tile.firstChild.textContent=pad(i+1);
    fragment.append(tile);
  });
  $('grid').append(fragment);
  $('scroller').scrollTop=0;
  presentation(move?'moving':active?'optimized':'original');
  // Paint the inspector in this frame too, including reduced-motion switches.
  const focus=isDemo && active && !asList?order.findIndex(p=>p.variant==='Flip top'):-1;
  select(Math.max(focus,0),false,false,true);
  previewFocus=focus>0;
  if(move) arrange(flight,starts,active);
}
reducedMotion.addEventListener('change',()=>{
  if(reducedMotion.matches && animations.length) setOrder(order===optimized,false);
});
function tableView() {
  const process=order.some(processData), ready=phase==='optimized';
  const titles=process?['#','Part ID','Family','Material','Fixture','Setup','Cost']:['#','Part ID','Group','Dimensions (mm)','Similarity','Setup','Cost'];
  if(!ready) titles[2]=order.some(p=>p.variant)?'Design':'Input position';
  $('table').tHead.rows[0].innerHTML=titles.map(t=>'<th>'+t+'</th>').join('');
  $('rows').innerHTML=order.map((p,i)=>{
    const info=mapInfo.get(p), e=Planner.transition(order[i-1],p,settings);
    const cols=process?[p.material||'—',p.fixture||'—']:[p.dimensions.map(d=>num(d)).join(' × '),i?pct(Report.similarity(order[i-1],p)):'—'];
    const detail=ready?[info.label,p.variant].filter(Boolean).join(' · '):p.variant||pad(original.indexOf(p)+1);
    return '<tr><td>'+pad(i+1)+'</td><td><button class="plain">'+(ready?dot(info.color):'')+esc(p.id)+'</button></td><td>'+esc(detail)+'</td><td>'+esc(cols[0])+'</td><td>'+esc(cols[1])+'</td><td>'+num(e.minutes,2)+' min</td><td>'+usd(e.minutes*settings.rate/60)+'</td></tr>';
  }).join('');
  Array.from($('rows').rows).forEach((row,i)=>row.onclick=()=>{stop(); select(i,true)});
}
function view(asTable) {
  asList=asTable; $('grid').hidden=asTable; $('table').hidden=!asTable;
  $('gridButton').setAttribute('aria-pressed',!asTable);
  $('listButton').setAttribute('aria-pressed',asTable);
  if(asTable) tableView();
  select(step);
}
$('gridButton').onclick=()=>view(false);
$('listButton').onclick=()=>view(true);
$('original').onclick=()=>{if(order!==original)setOrder(false)};
$('optimized').onclick=()=>{if(order!==optimized)setOrder(true)};

function select(index,byHand=false,refresh=false,immediate=false) {
  if(!order[index]) return;
  if(!refresh)previewFocus=false;
  if(selected) tiles.get(selected)?.setAttribute('aria-pressed',false);
  if(asList) $('rows').querySelector('.active')?.classList.remove('active');
  step=index;
  selected=order[index];
  const p=selected, info=mapInfo.get(p), tile=tiles.get(p);
  tile.setAttribute('aria-pressed',true);
  if(asList) $('rows').rows[index].classList.add('active');
  const scroller=$('scroller'), scroll=scroller.getBoundingClientRect();
  const rect=(asList?$('rows').rows[index]:tile).getBoundingClientRect();
  if(phase!=='moving' || asList || byHand) {
    if(index===0) scroller.scrollTop=0;
    else if(rect.bottom>scroll.bottom) scroller.scrollTop+=rect.bottom-scroll.bottom;
    else if(rect.top<scroll.top+(asList?39:0)) scroller.scrollTop+=rect.top-scroll.top-(asList?39:0);
  }
  $('prev').disabled=index===0; $('next').disabled=index===order.length-1;
  $('position').textContent=pad(index+1)+' / '+order.length;
  const filename=p.source?.split('/').pop();
  const badge=filename && filename.startsWith(p.id+'.')?filename:p.id;
  let props=(p.variant?prop('Design',p.variant):'')+prop('Dimensions',p.dimensions.map(v=>num(v,2)).join(' × ')+' mm');
  if(processData(p)) {
    props+=prop('Material',p.material||'Unknown')+prop('Fixture',p.fixture||'Unknown')+prop('Tool set',p.tools.join(', ')||'Unknown');
  } else {
    props+=prop('Volume',p.volume?num(p.volume/1000,2)+' cm³':'Unknown')+prop('Surface area',p.area?num(p.area/100,2)+' cm²':'Unknown');
    if(!p.positions) props+=prop('Holes',p.holes??'Unknown');
  }
  const heading=phase==='optimized'?dot(info.color)+'<strong>'+esc(info.label)+'</strong>':'<strong>Part '+pad(index+1)+'</strong>';
  $('partInfo').innerHTML='<div class="infoTitle">'+heading+'<span class="code" title="'+esc(p.source||p.id)+'">'+esc(badge)+'</span></div><dl>'+props+'</dl>';
  $('detailTitle').textContent=[phase==='optimized'?info.label:'',p.variant,p.id].filter(Boolean).join(' · ');
  $('envelope').hidden=!!p.positions;
  const j=index || 1, prev=order[j-1], next=order[j];
  const sim=Report.similarity(prev,next), e=Planner.transition(prev,next,settings);
  $('transition').innerHTML='<button id="pair"><div class="transitionTitle">'+(index?'From previous part':'To next part')+'<span class="spacer"></span>'+pad(j)+icon('arrow')+pad(j+1)+icon('right')+'</div>'+
    '<div class="transitionValues"><b class="sim '+(sim<.8?'low':'')+'">'+pct(sim)+' similar</b><span class="spacer"></span>'+num(e.minutes,2)+' min <span>·</span> '+usd(e.minutes*settings.rate/60)+'</div>'+
    '<div class="simBar"><span style="width:'+pct(sim)+';background:'+(sim<.8?'#eda74c':'#24b389')+'"></span></div></button>';
  $('pair').onclick=()=>breakdown(prev,next,e);
  if(!refresh) camera=viewpoint(p);
  draw(false,immediate);
  if(byHand && matchMedia('(max-width: 920px)').matches) $('inspector').scrollIntoView({behavior:reducedMotion.matches?'instant':'smooth',block:'center'});
}
// Compare two members of a displayed family without altering the schedule.
function compareFamily(label) {
  if(phase!=='optimized')return;
  stop();
  const family=order.filter(p=>mapInfo.get(p).label===label);
  const ids=family.map(p=>order.indexOf(p));
  const consecutive=ids.at(-1)-ids[0]===ids.length-1;
  const suffix=consecutive?' · Positions '+pad(ids[0]+1)+'–'+pad(ids.at(-1)+1):'';
  $('familyTitle').textContent=label+' · '+family.length+' designs'+suffix;
  $('familyIntro').textContent=familyNotes[label];
  $('familyBasis').textContent=original.some(processData)?'Geometry score including family and holes.':'Scores use shape and size only.';
  let reference=family.includes(selected)?selected:family[0];
  let comparison=family.filter(p=>p!==reference).sort((a,b)=>
    Report.similarity(reference,b)-Report.similarity(reference,a))[0];
  const strip=$('familyStrip');
  strip.replaceChildren();
  function update() {
    for(const [key,p] of [['reference',reference],['comparison',comparison]]) {
      $(key+'Name').textContent=p.variant;
      $(key+'Id').textContent='#'+pad(order.indexOf(p)+1)+'  ·  '+p.id+'.step';
      Viewer.render($(key+'Model'),p,mapInfo.get(p).color,540,348,viewpoint(p),false,.87);
    }
    $('pairRating').textContent=pct(Report.similarity(reference,comparison));
    $('compareHint').textContent='Select a design to compare with '+reference.variant+'.';
    [...strip.children].forEach((el,i)=>{
      const p=family[i];
      el.classList.toggle('reference',p===reference);
      el.setAttribute('aria-pressed',p===comparison);
      el.lastChild.textContent=p===reference?'Reference':pct(Report.similarity(reference,p));
    });
  }
  for(const p of family) {
    const btn=document.createElement('button');
    btn.innerHTML='<canvas></canvas><strong>'+esc(p.variant)+'</strong><small></small>';
    const thumb=btn.firstChild;
    thumb.width=240;thumb.height=153;
    thumb.getContext('2d').drawImage(tiles.get(p).querySelector('canvas'),0,0,240,153);
    btn.onclick=()=>{
      if(p===reference)[reference,comparison]=[comparison,reference];
      else comparison=p;
      update();
    };
    strip.append(btn);
  }
  $('swapPair').onclick=()=>{[reference,comparison]=[comparison,reference];update()};
  $('locate').onclick=()=>{$('familyDialog').close();select(order.indexOf(comparison),true)};
  update();$('familyDialog').showModal();
}

function breakdown(a,b,e) {
  stop();
  const row=(k,s)=>prop(k,num(e[s],3)+' min');
  $('breakdown').innerHTML='<p>'+esc(a.id)+' → '+esc(b.id)+'</p><dl>'+prop('Geometry similarity',pct(Report.similarity(a,b)))+
    row('Geometry','geometry')+(processData(a)||processData(b)?row('Material','material')+row('Fixture','fixture')+row('Tools','tools'):'')+
    '<hr style="border:0;border-top:1px solid var(--line)">'+prop('Estimated changeover',num(e.minutes,3)+' min')+
    prop('Estimated cost',usd(e.minutes*settings.rate/60))+'</dl><p class="callout">Geometry time equals the difference in shape and size multiplied by '+num(settings.geometry)+' minutes. '+(processData(a)||processData(b)?'Process changes are added when known.':'No process changes are assumed for this pair.')+'</p>';
  $('costDialog').showModal();
}
function stop() {
  if(!timer)return;
  clearInterval(timer); timer=null;
  $('play').innerHTML=icon('play')+'Play sequence';
}
$('play').onclick=()=>{
  if(timer)return stop();
  if(previewFocus || step===order.length-1) select(0);
  $('play').innerHTML=icon('pause')+'Pause';
  timer=setInterval(()=>{
    select(step+1);
    if(step===order.length-1) stop();
  },820);
};
$('prev').onclick=()=>{stop();select(step-1)};
$('next').onclick=()=>{stop();select(step+1)};
document.addEventListener('keydown',e=>{
  if(e.key==='Escape') closeMenus();
  if(document.querySelector('dialog[open]'))return;
  if(e.key==='ArrowRight' || e.key==='ArrowLeft') {
    e.preventDefault(); stop();select(step+(e.key==='ArrowRight'?1:-1));
  }
});

// Render on demand. During interaction skip occlusion and reduce resolution.
function draw(fast=false,immediate=false) {
  cancelAnimationFrame(paintFrame);
  function paint(){
    if(!selected)return;
    const canvas=$('model'), rect=canvas.getBoundingClientRect();
    if(!rect.width||!rect.height)return;
    const ratio=fast?Math.min(1,460/rect.width):Math.min(2.4,1200/rect.width);
    const color=mapInfo.get(selected).color;
    Viewer.render(canvas,selected,phase==='optimized'?color:silver,rect.width*ratio,rect.height*ratio,camera,fast,.71);
    if(phase==='revealing') {
      Viewer.render($('modelTint'),selected,color,canvas.width,canvas.height,camera,fast,.71);
    }
    Viewer.axes($('axes'),camera);
  }
  if(immediate) paint();
  else paintFrame=requestAnimationFrame(paint);
}
new ResizeObserver(()=>draw()).observe($('stage'));
let drag;
$('model').onpointerdown=e=>{
  stop(); drag=[e.clientX,e.clientY]; $('model').setPointerCapture(e.pointerId);
};
$('model').onpointermove=e=>{
  if(!drag)return;
  camera.az-=(e.clientX-drag[0])*.013;
  camera.el+=(e.clientY-drag[1])*.013;
  drag=[e.clientX,e.clientY];draw(true);
};
$('model').onlostpointercapture=()=>{drag=null;draw()};
$('model').onwheel=e=>{
  e.preventDefault(); camera.zoom=Math.max(.4,Math.min(3,camera.zoom*Math.exp(-e.deltaY*.0015)));
  draw(true);clearTimeout(finalFrame);finalFrame=setTimeout(()=>draw(),140);
};
$('resetView').onclick=$('model').ondblclick=()=>{camera=viewpoint(selected);draw()};
$('expand').onclick=()=>{
  stop();
  $('fullSlot').append($('stage')); $('detailDialog').showModal();draw();
};
$('detailDialog').onclose=()=>{$('stageSlot').append($('stage'));draw()};

// Settings and local downloads.
const fields={
  geometry:['Geometry','Time for a full shape and size change','min'],
  material:['Material','When materials differ','min'],
  fixture:['Fixture','When workholding changes','min'],
  tools:['Tool set','Scaled by the fraction of different tools','min'],
  rate:['Machine rate','Applied to changeover time only','USD/hr']
};
function editSettings(values) {
  const include=original.some(processData);
  $('fields').innerHTML=Object.entries(fields).filter(([k])=>include||['geometry','rate'].includes(k)).map(([key,[name,help,unit]])=>
    '<label class="field"><span>'+name+'<small>'+help+'</small></span><span class="input"><input required type="number" min="0" max="10000" step="any" name="'+key+'" value="'+values[key]+'">'+unit+'</span></label>').join('')+
    (include?'':'<p class="callout">STEP geometry is the only input here. The time factor scales the estimate. To weigh material, fixture or tool changes, include a process table at import.</p>');
}
$('settings').onclick=()=>{stop();editSettings(settings);$('settingsDialog').showModal()};
$('defaults').onclick=()=>editSettings(Planner.defaults);
$('costForm').onsubmit=e=>{
  e.preventDefault();
  for(const [k,v] of new FormData(e.target)) settings[k]=Number(v);
  $('settingsDialog').close();recalculate();
  message('Sequence recalculated');
};
function closeMenus() {
  for(const [button,menu] of [['batch','batchMenu'],['exportButton','exportMenu']]) {
    $(menu).hidden=true; $(button).setAttribute('aria-expanded',false);
  }
}
for(const [button,menu] of [['batch','batchMenu'],['exportButton','exportMenu']]) {
  $(button).onclick=e=>{
    e.stopPropagation();stop();
    const open=$(menu).hidden;closeMenus(); $(menu).hidden=!open;
    $(button).setAttribute('aria-expanded',open);
  };
}
document.addEventListener('click',closeMenus);
$('familyExample').onclick=()=>{window.location.href='demo.html'};
$('resetBatch').onclick=()=>{settings={...Planner.defaults};loadDemo()};
$('processBatch').onclick=()=>{settings={...Planner.defaults};loadDemo(true)};
$('help').onclick=()=>{stop();$('helpDialog').showModal()};
$('credits').onclick=()=>$('licenseDialog').showModal();
for(const el of document.querySelectorAll('button.close')) el.onclick=()=>el.closest('dialog').close();
for(const el of document.querySelectorAll('dialog')) el.addEventListener('click',e=>{
  if(e.target!==el)return;
  const r=el.getBoundingClientRect();
  if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)el.close();
});
function save(text, filename, type='text/csv') {
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob([text],{type}));a.download=filename;
  a.click();setTimeout(()=>URL.revokeObjectURL(a.href),5000);
}
$('template').onclick=()=>save(PartImport.toCSV(data),'example-parts.csv');
$('saveBatch').onclick=()=>save(PartImport.toCSV(original),'input-parts.csv');
function exportPlan() {
  const plan=Report.create(original,order,settings,warnings);
  plan.original.displayGroupChanges=switches(original);
  plan.selected.displayGroupChanges=switches(order);
  plan.parts.forEach((p,i)=>p.displayGroup=mapInfo.get(order[i]).label);
  return plan;
}
$('exportZip').onclick=async()=>{
  const plan=exportPlan(), files=sourceFiles;
  const originals=isDemo?JSON.parse($('steps').textContent):null;
  const filename=order===optimized?'optimized-models.zip':'original-models.zip';
  const encoder=new TextEncoder();
  $('exportZip').disabled=true;
  try {
    message('Preparing '+plan.parts.length+' numbered models…');
    const entries=[];
    for (const [i,p] of plan.parts.entries()) {
      const model=originals?await decompress(originals[p.id]):await files.get(p.id).arrayBuffer();
      p.outputFile=SequenceZip.filename(i,p.id,p.source);
      entries.push({name:p.outputFile,data:new Uint8Array(model)});
    }
    entries.push({name:'sequence.csv',data:encoder.encode(Report.toCSV(plan))});
    entries.push({name:'plan.json',data:encoder.encode(JSON.stringify(plan,null,2))});
    save(await SequenceZip.build(entries),filename,'application/zip');
    message('Archive ready · '+plan.parts.length+' models and two reports');
  } catch(err) {message('Export failed. '+err.message)}
  finally {$('exportZip').disabled=false}
};
$('exportCsv').onclick=()=>{
  const result=exportPlan();
  save(Report.toCSV(result),order===optimized?'optimized-sequence.csv':'original-sequence.csv');
};
$('exportJson').onclick=()=>{
  const result=exportPlan();
  save(JSON.stringify(result,null,2),order===optimized?'optimized-plan.json':'original-plan.json','application/json');
};

// Local-only, atomic imports. A dedicated STEP worker isolates the CAD kernel.
let task, worker;
function readSTEP(buffer,wasm) {
  return new Promise((resolve,reject)=>{
    const timeout=setTimeout(()=>reject(Error('STEP processing timed out. Try simplifying this model.')),60000);
    worker.onmessage=({data})=>{
      clearTimeout(timeout);
      if(data.error)reject(Error(data.error));else resolve(data.positions);
    };
    worker.onerror=()=>{clearTimeout(timeout);reject(Error('Could not read the STEP file.'))};
    worker.postMessage({buffer,wasm},wasm?[buffer,wasm]:[buffer]);
  });
}
function status(text,error=false) {
  $('progress').classList.toggle('error',error);
  $('progress').textContent=text;$('progress').hidden=false;
}
function cancelImport() {
  if(task) {
    task.cancelled=true; task=null;
    if(worker){worker.onerror?.();worker.terminate();worker=null;}
  }
  $('folderButton').disabled=$('drop').disabled=false;
}
$('importButton').onclick=()=>{stop();$('progress').hidden=true;$('importDialog').showModal()};
$('importDialog').onclose=cancelImport;
$('drop').onclick=()=>$('files').click();
$('folderButton').onclick=()=>$('folder').click();
for(const id of ['files','folder']) $(id).onchange=e=>{
  const files=Array.from(e.target.files);e.target.value='';
  if(files.length) importFiles(files,id==='folder');
};
$('drop').ondragover=e=>{e.preventDefault();$('drop').classList.add('over')};
$('drop').ondragleave=()=>$('drop').classList.remove('over');
$('drop').ondrop=e=>{
  e.preventDefault();$('drop').classList.remove('over');
  if([...e.dataTransfer.items].some(item=>item.webkitGetAsEntry?.()?.isDirectory)) {
    status('Select a directory with the Choose folder button below.',true);return;
  }
  if(e.dataTransfer.files.length)importFiles([...e.dataTransfer.files],false);
};
async function importFiles(files,folder) {
  if(task)return;
  const job=task={cancelled:false};
  $('folderButton').disabled=$('drop').disabled=true;
  status('Checking files…');
  try {
    const tables=folder?[]:files.filter(f=>/\.(csv|json)$/i.test(f.name));
    if(tables.length>1)throw Error('Select only one CSV or JSON file.');
    if(tables[0]?.size>5e6)throw Error('The part table must be under 5 MB.');
    if(!folder && files.some(f=>!/.+\.(csv|json|stl|stp|step)$/i.test(f.name)))throw Error('Choose STEP, STP, STL, CSV or JSON files.');
    const table=tables.length?PartImport.parseTable(await tables[0].text()):null;
    const entries=files.filter(f=>!tables.includes(f)).map(file=>({path:file.webkitRelativePath||file.name,file,text:()=>file.text()}));
    const {models,warnings:issues,evolve}=await BatchFiles.select(entries);
    if(job.cancelled)return;
    if(!models.length&&folder) throw Error('No usable CAD models found. '+(issues[0]||'Select a folder of STEP files or one EvolveCAD stage.'));
    if(!models.length&&!table || models.length===1 || models.length>300) throw Error('Choose 2–300 parts. '+(issues[0]||''));
    if(models.reduce((n,m)=>n+m.entry.file.size,0)>4e8)throw Error('Limit this batch to 400 MB.');
    const parts=[];
    let total=0;
    for(const model of models) {
      if(job.cancelled)return;
      const {entry,id,path}=model;
      status('Reading '+(parts.length+1)+' of '+models.length+' · '+id);
      try {
        if(entry.file.size>60e6)throw Error('Limit each file to 60 MB.');
        const buffer=await entry.file.arrayBuffer();
        if(job.cancelled)return;
        let part;
        if(/\.stl$/i.test(path)) {
          part=PartImport.parseSTL(buffer,id);
        } else {
          let wasm;
          if(!worker) {
            wasm=await decompress($('wasm').textContent);
            if(job.cancelled)return;
            const url=URL.createObjectURL(new Blob([$('worker').textContent],{type:'text/javascript'}));
            worker=new Worker(url);URL.revokeObjectURL(url);
          }
          part=PartImport.fromTriangles(await readSTEP(buffer,wasm),id);
        }
        if(job.cancelled)return;
        total+=part.positions.length;
        if(total>36e6)throw Error('This batch exceeds 4 million triangles. Import a smaller batch.');
        part.signature=Planner.signature(part.positions);part.source=path;
        parts.push(part);
        if(parts.length%4===0) await new Promise(r=>setTimeout(r,0));
      } catch (error) {throw Error(id+' — '+error.message)}
    }
    const merged=Cad.merge(table,parts);
    status('Optimizing '+merged.length+' jobs…');
    await new Promise(r=>setTimeout(r,25));
    if(job.cancelled)return;
    const name=evolve?'EvolveCAD batch':folder?entries[0].path.split('/')[0]:tables[0]?.name||'Imported parts';
    startBatch(merged,name,false,issues,new Map(models.map(m=>[m.id,m.entry.file])));
    $('importDialog').close();message('Loaded '+merged.length+' parts');
  } catch(error) {
    if(!job.cancelled)status(error.message,true);
  } finally {if(task===job)cancelImport()}
}
init().catch(error=>{
  $('notice').textContent='Could not load previews. Please open this file in a recent Chrome, Edge or Safari browser. '+error.message;
  $('notice').hidden=false;
});
