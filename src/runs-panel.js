// Independent of the single-batch selection. Use the same costs and the
// same measured geometry as the main view. Only batch count multiplies jobs.
(() => {
  const dialog=$('runDialog'), grid=$('runGrid'), rows=$('runRows');
  const schedule=$('runSchedule'), replay=$('replayRuns');
  const fmt=n=>n.toFixed(2);
  const mark=(el,state)=>el.setAttribute('aria-pressed',String(state));
  let plan, at=0, timerId, paintId, connected=true, boundary=1;
  const previews=new Map();
  for(const [field,initial] of [['roundCount',6],['batchCount',3]]) {
    for(let n=1;n<=12;n++) $(field).add(new Option(n,n,false,n===initial));
    $(field).onchange=()=>calculate(false);
  }
  function drawPart(canvas,part,showColor){
    const asset=mapInfo.get(part)[showColor?'tint':'plain'];
    canvas.width=asset.width;canvas.height=asset.height;
    canvas.getContext('2d').drawImage(asset,0,0);
    canvas.title=[part.id,part.variant].filter(Boolean).join(' · ');
    canvas.setAttribute('aria-label',canvas.title);
  }
  function halt(){
    clearTimeout(timerId);timerId=null;
    replay.innerHTML=icon('play')+(plan && at===plan.rounds?'Replay rounds':'Play rounds');
  }
  function showRound(index,animate=false) {
    at=index;
    clearTimeout(paintId);
    const {minutes,order:route,method}=plan.trace[index];
    const end=index===plan.rounds;
    const moving=animate && !reducedMotion.matches;
    const before=new Map();
    for(const [part,canvas] of previews) {
      canvas.getAnimations().forEach(a=>a.cancel());
      if(moving)before.set(part,canvas.getBoundingClientRect());
      drawPart(canvas,part,false);
    }
    grid.replaceChildren(...route.map(p=>previews.get(p)));
    if(moving)route.forEach((part,j)=>{
      const canvas=previews.get(part), a=before.get(part), b=canvas.getBoundingClientRect();
      if(a.width && (a.left!==b.left||a.top!==b.top))canvas.animate([
        {transform:'translate('+(a.left-b.left)+'px,'+(a.top-b.top)+'px)'},
        {transform:'translate(0,0)'}],{duration:580,delay:110*j/route.length,easing:'cubic-bezier(.35,0,.19,1)'});
    });
    if(end){
      const paint=()=>{if(dialog.open && at===index)route.forEach(p=>drawPart(previews.get(p),p,true))};
      if(moving)paintId=setTimeout(paint,720);else paint();
    }
    [...rows.children].forEach((row,j)=>mark(row,j===index));
    if(moving) {
      const row=rows.children[index];
      if(row.offsetTop-rows.offsetTop+row.offsetHeight>rows.scrollTop+rows.clientHeight)
        rows.scrollTop=row.offsetTop-rows.offsetTop+row.offsetHeight-rows.clientHeight;
      if(!index) rows.scrollTop=0;
    }
    const prior=plan.trace[index-1];
    const delta=prior?prior.minutes-minutes:0;
    const detail=!prior?'Each input appears once.':delta>1e-7?
      fmt(delta)+' min saved in this round.':'No further gain. Keep the best order.';
    $('runReadout').innerHTML=(index?'Round '+index:'Input')+' · '+fmt(minutes)+' min per batch<small>'+detail+'</small>';
    $('runConclusion').innerHTML=esc(method)+'<small>'+route.length+' jobs · '+switches(route)+' group changes · '+usd(minutes*settings.rate/60)+' per batch</small>';
    if(!timerId)halt();
  }
  function play(resume=false){
    halt();
    if(!resume)showRound(0);
    replay.innerHTML=icon('pause')+'Pause';
    const next=()=>{
      showRound(at+1,true);
      if(at===plan.rounds)halt();
      else timerId=setTimeout(next,1400);
    };
    timerId=setTimeout(next,resume?300:1000);
  }
  replay.onclick=()=>{
    if(timerId){halt();replay.innerHTML=icon('play')+'Resume';return}
    play(at>0 && at<plan.rounds);
  };
  function metric(label,s){
    return '<div class="runMetric"><span>'+label+'</span><strong>'+fmt(s.minutes)+' <b>min</b></strong>'+
      '<b class="metricCost">'+usd(s.cost)+'</b><small>'+fmt(s.boundaryMinutes)+' min between batches</small></div>';
  }
  function calculate(auto){
    halt();clearTimeout(paintId);
    plan=Runs.plan(original,settings,+$('roundCount').value,+$('batchCount').value);
    const n=original.length;
    $('runScope').textContent=n+' parts × '+plan.batches+(plan.batches>1?' batches':' batch')+' = '+plan.best.order.length+' jobs · '+usd(settings.rate)+'/hr';
    $('runSummary').innerHTML=metric('File order',plan.baseline)+metric('Repeat forward',plan.repeat)+metric('Connected plan',plan.best);
    rows.replaceChildren();
    for(const item of plan.trace){
      const row=document.createElement('button');
      row.className='roundRow';
      row.dataset.round=item.round;
      const gain=item.round?plan.trace[item.round-1].minutes-item.minutes:0;
      row.innerHTML='<span>'+(item.round||'Input')+'</span><span>'+esc(item.method)+'</span><span>'+fmt(item.minutes)+'</span><span>'+
        (!item.round?'—':gain>1e-7?fmt(gain):'0.00')+'</span><i style="--width:'+100*item.minutes/(plan.trace[0].minutes||1)+'%"></i>';
      row.title=item.method+' · '+fmt(item.minutes)+' min setup per batch';
      row.onclick=()=>{halt();showRound(item.round,true)};
      rows.append(row);
    }
    const cols=n===35?7:Math.ceil(Math.sqrt(n*1.4));
    grid.style.setProperty('--columns',cols);
    grid.style.setProperty('--rows',Math.ceil(n/cols));
    connected=true;boundary=1;
    $('runsStatus').textContent='';
    if(!schedule.hidden&&!auto){showBatches(true);return}
    setTab(false,false);
    if(auto&&!reducedMotion.matches)play();else showRound(plan.rounds);
    if(!timerId)rows.scrollTop=rows.scrollHeight;
  }
  function strip(canvas,route){
    canvas.width=1740;canvas.height=98;
    const w=canvas.width/route.length, ctx=canvas.getContext('2d');
    route.forEach((p,i)=>{
      const info=mapInfo.get(p);
      const width=Math.min(w,123),h=width*info.tint.height/info.tint.width;
      if(w>15)ctx.drawImage(info.tint,(i+.5)*w-width/2,42-h/2,width,h);
      ctx.fillStyle=info.color;
      ctx.fillRect(i*w,w>15?83:28,Math.max(1,w-1),w>15?8:42);
    });
  }
  function showBoundary(index){
    const target=$('runBoundary'), choice=connected?plan.best:plan.repeat;
    if(plan.batches===1) {
      target.textContent='One batch has no joins. Choose two or more batches to compare the last job with the next first job.';
      return;
    }
    boundary=index;
    [...$('runStrips').children].forEach((el,i)=>mark(el,i===index));
    const left=choice.blocks[index-1].order.at(-1),right=choice.blocks[index].order[0];
    const cost=choice.blocks[index].boundaryMinutes;
    const name=p=>'<div class="partEdge"><canvas></canvas><span>'+esc(p.variant||p.id)+'<small>'+esc(p.variant?p.id:mapInfo.get(p).label)+'</small></span></div>';
    target.innerHTML='<span>Batch '+index+' → '+(index+1)+'<small>Last job → first job</small></span>'+name(left)+icon('arrow')+name(right)+
      '<div class="edgeTotal">'+fmt(cost)+' min<small>'+usd(cost*settings.rate/60)+' at this join</small></div>';
    target.querySelectorAll('canvas').forEach((canvas,i)=>drawPart(canvas,i?right:left,true));
  }
  function showBatches(best){
    connected=best;
    const choice=best?plan.best:plan.repeat;
    mark($('repeatBatches'),!best);mark($('connectBatches'),best);
    const diff=Math.max(0,plan.repeat.minutes-plan.best.minutes);
    $('runModeText').textContent=plan.batches===1?'Every part runs once.':
      best?'Keep the last setup when the next batch can start with the same part.':
      'Restart from the first part each time. Every restart counts toward setup.';
    const holder=$('runStrips');
    holder.replaceChildren();
    choice.blocks.forEach((block,i)=>{
      const el=document.createElement('button');
      el.className='runBlock';
      el.innerHTML='<span>Batch '+block.index+'<small>'+block.direction+'</small></span><canvas></canvas><span>'+fmt(block.cumulativeMinutes)+' min<small>'+(i?'Join +'+fmt(block.boundaryMinutes)+' min':'Running total')+'</small></span>';
      el.title='Batch '+block.index+' · '+block.firstId+' → '+block.lastId+' · '+fmt(block.minutes)+' min within batch';
      el.setAttribute('aria-label',el.title);
      strip(el.querySelector('canvas'),block.order);
      if(i)el.onclick=()=>showBoundary(i);
      else {el.setAttribute('aria-disabled','true');el.tabIndex=-1}
      holder.append(el);
    });
    showBoundary(boundary);
    const note=best?'Connected plan · '+choice.order.length+' jobs':'Preview · Repeat forward';
    $('runConclusion').innerHTML=note+' · '+fmt(choice.minutes)+' min<small>'+
      (diff<1e-8?'No extra setup saved at joins.':fmt(diff)+' min ('+usd(diff*settings.rate/60)+') saved by connecting batches.')+
      ' Estimates exclude production time.</small>';
    $('runExports').hidden=!best;
    $('goRuns').hidden=best;
    $('goRuns').innerHTML='Show connected plan '+icon('right');
  }
  function setTab(batches,restore=true){
    halt();clearTimeout(paintId);
    schedule.hidden=!batches;$('runSearch').hidden=batches;
    mark($('runFirst'),!batches);mark($('runSecond'),batches);
    replay.hidden=batches;
    $('runExports').hidden=!batches;
    $('goRuns').hidden=batches;
    $('runsZip').hidden=!isDemo&&!sourceFiles.size;
    if(batches)showBatches(true);
    else{
      $('goRuns').innerHTML='Connect batches '+icon('right');
      if(restore)showRound(Math.min(at,plan.rounds));
    }
  }
  $('runSecond').onclick=$('goRuns').onclick=()=>setTab(true);
  $('runFirst').onclick=()=>setTab(false);
  $('repeatBatches').onclick=()=>showBatches(false);
  $('connectBatches').onclick=()=>showBatches(true);
  $('planRuns').onclick=()=>{
    stop();
    previews.clear();
    for(const p of original)previews.set(p,document.createElement('canvas'));
    dialog.showModal();
    dialog.scrollTop=0;
    calculate(true);
  };
  dialog.addEventListener('close',()=>{halt();clearTimeout(paintId);previews.clear();grid.replaceChildren()});
  $('runsCsv').onclick=()=>save(plan.csv,'connected-sequence.csv');
  $('runsJson').onclick=()=>save(JSON.stringify(plan.report,null,2),'connected-plan.json','application/json');
  $('runsZip').onclick=async()=>{
    const current=plan, files=sourceFiles, originals=isDemo?JSON.parse($('steps').textContent):null;
    const report=structuredClone(current.report);
    const cache=new Map(),entries=[],enc=new TextEncoder();
    const status=msg=>{if(plan===current)$('runsStatus').textContent=msg};
    $('runsZip').disabled=true;
    try {
      status('Preparing '+report.parts.length+' numbered files…');
      for(const [i,step] of report.parts.entries()){
        const p=current.best.order[i];
        if(!cache.has(p))cache.set(p,new Uint8Array(originals?await decompress(originals[p.id]):await files.get(p.id).arrayBuffer()));
        // Reserve the longest prefix before truncating UTF-8 filenames.
        const name=SequenceZip.filename(report.parts.length-1,p.id,p.source);
        step.outputFile=name.replace(/^\d+/,prefix=>String(i+1).padStart(prefix.length,'0'));
        entries.push({name:step.outputFile,data:cache.get(p)});
      }
      entries.push({name:'sequence.csv',data:enc.encode(Runs.toCSV(report))},
        {name:'plan.json',data:enc.encode(JSON.stringify(report,null,2))});
      save(await SequenceZip.build(entries),'connected-models.zip','application/zip');
      status('Archive ready. Every production job has a numbered file.');
    }catch(e){status('Could not build the archive. '+e.message)}
    finally{$('runsZip').disabled=false}
  };
})();
