// The recorded analysis is immutable. The simulated queues are rebuilt in this tab.
;(() => {
'use strict';
const $=id=>document.getElementById(id);
const repo='https://github.com/Xia12121/cad-production-sequencing';
const offline=location.protocol==='file:';
const ids=Array.from(new Set(PARTS.map(p=>p.order))).sort();
const {roles,clock}=Factory;
const byOrder=new Map(ids.map(id=>[id,PARTS.filter(p=>p.order===id).sort((a,b)=>roles.indexOf(a.role)-roles.indexOf(b.role))]));
const paths={
  prev:'M15 5l-7 7 7 7',next:'M9 5l7 7-7 7',down:'M5 9l7 7 7-7',
  play:'M8 5l11 7-11 7Z',pause:'M8 6v12 M16 6v12',
  sound:'M3 9h4l5-4v14l-5-4H3Z M16 8a6 6 0 0 1 0 8 M19 5a10 10 0 0 1 0 14',
  muted:'M3 9h4l5-4v14l-5-4H3Z M16 9l6 6m0-6-6 6',
  film:'M3 6a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z M10 9l5 3-5 3Z',
  book:'M12 6V21 M12 6Q8 3 2 5v14q6-2 10 1 4-3 10-1V5q-6-2-10 1Z',
  download:'M12 3v12 M7 10l5 5 5-5 M3 15v4q0 2 2 2h14q2 0 2-2v-4',
  settings:'M3 6h3m4 0h11M3 12h11m4 0h3M3 18h5m4 0h9 M10 6a2 2 0 1 1-4 0 2 2 0 0 1 4 0 M18 12a2 2 0 1 1-4 0 2 2 0 0 1 4 0M12 18a2 2 0 1 1-4 0 2 2 0 0 1 4 0',
  reset:'M3 4v6h6 M3 10a9 9 0 1 1 1 7',close:'M5 5l14 14 M19 5 5 19',
  time:'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0 M12 7v5l3 2',
  info:'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0 M12 8h.1 M12 12v5',
  go:'M5 19 19 5 M7 5h12v12',lang:'M21.5 12a9.5 9.5 0 1 1-19 0 9.5 9.5 0 0 1 19 0 M2.5 12h19 M12 2.5Q3.5 12 12 21.5Q20.5 12 12 2.5Z',
  Body:'M8 3h8v2l2 2v12q0 2-2 2H8q-2 0-2-2V7l2-2Z M6 8h12',
  Neck:'M4 7c0-4 16-4 16 0v10c0 4-16 4-16 0Z M4 7c0 4 16 4 16 0',
  Seal:'M2 12a10 5 0 1 0 20 0 10 5 0 1 0-20 0 M6 12a6 2 0 1 0 12 0 6 2 0 1 0-12 0',
  Lid:'M3 9c0-5 18-5 18 0v6c0 5-18 5-18 0Z M3 9c0 5 18 5 18 0 M7 12v5m4-5v6m5-6v5',
  Sleeve:'M4 6q8-4 16 0v12q-8 4-16 0Z M4 6q8 4 16 0M4 15q8 4 16 0',
  batch:'M3 7l9-5 9 5-9 5ZM3 12l9 5 9-5M3 17l9 5 9-5',single:'M4 7l8-5 8 5v10l-8 5-8-5ZM4 7l8 5 8-5 M12 12v10'
};
function ico(name,size=17){return '<svg aria-hidden="true" width="'+size+'" height="'+size+'" viewBox="0 0 24 24" fill="'+(name==='play'?'currentColor':'none')+'" stroke="currentColor" stroke-width="'+(name==='pause'?3:1.75)+'" stroke-linecap="round" stroke-linejoin="round"><path d="'+paths[name]+'"/></svg>'}
function btn(action,text,css='',hint='',attrs=''){
 return '<button type="button" data-action="'+action+'" class="'+css+'" '+(hint?'title="'+hint+'" aria-label="'+hint+'" ':'')+attrs+'>'+text+'</button>';
}
const square=(cmd,icon,hint)=>btn(cmd,ico(icon),'square',hint);
const toggle=(cmd,text,yes)=>btn(cmd,text,yes?'active':'','','aria-pressed="'+yes+'"');
const range=(id,min,max,step,value,disabled=false)=>'<input class="range" type="range" id="'+id+'" min="'+min+'" max="'+max+'" step="'+step+'" value="'+value+'" style="--pos:'+100*(value-min)/(max-min)+'%" '+(disabled?'disabled':'')+'>';
const el=(c,s)=>'<div class="'+c+'">'+s+'</div>';
const pair=(a,b)=>el('pair',a+b);
const tag=(s,c='')=>'<span class="tag '+c+'">'+s+'</span>';
const modes=['batched','individual'];
const params=new URLSearchParams(location.search);
let zh=params.get('lang')==='zh', order=ids.find(i=>i.slice(1)===params.get('order'))||ids[0];
let active='Body', exploded=true,orderView=false,options={...Factory.defaults},plan,base,current,timer=0,minute=0,bound,offset,selectedJob=null;
const say=(en,cn)=>zh?cn:en;
const name=m=>say(['Body','Neck','Seal','Lid','Sleeve','Engraving','Assembly'][roles.indexOf(m)],['杯身','瓶颈','密封圈','杯盖','护套','刻字','装配检查'][roles.indexOf(m)]);
const orderLabel=o=>say('Order '+o.slice(1),o.slice(1)+' 号订单');
const viewer=BottleStudio.mount($('model'),id=>{const p=byOrder.get(order).find(p=>p.part===id);if(p)pick(p.role);});
function calc(){
 plan=Factory.plan(PARTS,options);
 base=Factory.plan(PARTS,{...options,mode:'individual'});
 current=plan.orders[order];
 selectedJob=null;
}
function head(){
 $('nav').innerHTML=btn('guide',ico('book',18)+'<span class="txt">'+say('How it works','原理说明')+'</span>','',say('How it works','原理说明'))+
 btn('film',ico('film',19)+'<span class="txt">'+say('Watch film','观看视频')+'</span>','',say('Watch film','观看视频'))+
 btn('language',ico('lang')+say('中文','EN'),'language',say('切换到中文','Switch to English'))+
 '<a href="'+repo+'" target="_blank" rel="noopener" title="GitHub" aria-label="GitHub"><svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor"><path d="M12 .7a11.6 11.6 0 0 0-3.67 22.6c.58.1.79-.25.79-.56v-2.23c-3.23.7-3.91-1.38-3.91-1.38-.53-1.34-1.29-1.7-1.29-1.7-1.06-.73.08-.71.08-.71 1.17.08 1.78 1.19 1.78 1.19 1.04 1.78 2.72 1.26 3.39.97.1-.75.41-1.26.74-1.55-2.58-.3-5.29-1.29-5.29-5.73 0-1.27.45-2.3 1.2-3.11-.12-.3-.52-1.48.12-3.07 0 0 .98-.32 3.2 1.18a11.1 11.1 0 0 1 5.82 0c2.23-1.5 3.2-1.18 3.2-1.18.64 1.59.24 2.77.12 3.07a4.47 4.47 0 0 1 1.19 3.11c0 4.45-2.72 5.43-5.31 5.72.42.36.79 1.07.79 2.16v3.23c0 .31.21.67.8.56A11.6 11.6 0 0 0 12 .7Z"/></svg></a>';
 $('title').innerHTML='<h1>'+say('Production simulator','生产排程模拟')+'</h1><p>'+say('100 custom orders · 432 parts · 7 stations','100 份定制订单 · 432 个零件 · 7 个工位')+'</p>';
 $('actions').innerHTML=btn('settings',ico('settings',18)+'<span class="txt">'+say('Machine times','工时设置')+'</span>','btn',say('Machine times','工时设置'))+
 btn('csv',ico('download',18)+'<span class="txt">'+say('Export CSV','导出 CSV')+'</span>','btn primary',say('Export schedule as CSV','导出排产表'));
 $('foot').innerHTML='<div class="source">'+ico('info',16)+'<span>'+say('The agent analyzed 100 synthetic STEP files. The simulator uses the recorded results, assumes engineering approval and applies hypothetical machine times.','智能体分析了 100 份合成 STEP 文件。模拟器使用这次分析结果，假设候选件已通过工程复核，工时可调。')+'</span></div><a href="'+repo+'/blob/main/docs/scheduling-100.md" target="_blank" rel="noopener">'+say('Assumptions','查看假设')+ico('go',13)+'</a>';
 document.documentElement.lang=zh?'zh-CN':'en';
 document.title=say('100 Bottles · Production simulator','100 款水杯 · 生产排程模拟');
}
function drawModel(){
 const items=byOrder.get(order);
 const p=items.find(v=>v.role===active);
 viewer.show(items,p.part,exploded);
 $('picker').innerHTML='<label class="selectOrder">'+orderLabel(order)+ico('down',16)+'<select aria-label="'+say('Choose order','选择订单')+'" id="order">'+ids.map(o=>'<option value="'+o+'" '+(o===order?'selected':'')+'>'+orderLabel(o)+'</option>').join('')+'</select></label>'+
 el('steps',square('prev','prev',say('Previous order','上一单'))+square('next','next',say('Next order','下一单')));
 $('viewTools').innerHTML=el('switch',toggle('exploded',say('Exploded','拆解'),exploded)+toggle('whole',say('Assembled','组装'),!exploded))+square('resetView','reset',say('Reset view','重置视角'));
 $('model').title=say('Drag to rotate. Select a part to trace it.','拖动旋转，点选零件查看对应批次。');
}
function chips(list){
 return el('chips',list.map(o=>btn('order-'+o,o.slice(1),'chip'+(o===order?' active':''),orderLabel(o))).join(''));
}
const m=n=>n+say(' min',' 分钟');
function drawDetail(){
 const rows=byOrder.get(order),p=rows.find(v=>v.role===active),job=current.parts[p.part];
 const head=pair('<h2>'+say('Order breakdown','订单拆解')+'</h2>',tag(ico('time',14)+say('Done ','完工 ')+clock(current.finish)));
 const cols=el('part label',[say('Part','零件'),say('Task','任务'),say('Qty','数量'),say('Ready','到件时间')].map(x=>'<span>'+x+'</span>').join(''));
 const parts=rows.map(v=>{
   const j=current.parts[v.part];
   return btn('pick-'+v.role, '<span class="row">'+ico(v.role,19)+name(v.role)+'</span><span>'+j.task+'</span><span>'+j.quantity+'</span><span>'+clock(j.finish)+'</span>', 'part'+(v.role===active?' active':''), v.part+' · '+v.shape,'aria-pressed="'+(v.role===active)+'"');
 }).join('');
 const intro=pair('<h3>'+name(active)+say(' · ',' · ')+job.task+'</h3>',btn('why',say('Why this batch?','为什么这样分？')+ico('next',13),'link'));
 const math=say(m(job.setup)+' setup + '+job.quantity+' × '+m(job.unit),'准备 '+m(job.setup)+' + '+job.quantity+' × '+m(job.unit))+' = <b>'+m(job.finish-job.start)+'</b>';
 const members=job.orders.length>6?chips(job.orders.slice(0,5).includes(order)?job.orders.slice(0,5):[order,...job.orders.filter(o=>o!==order).slice(0,4)]).replace('</div>',btn('why','+'+(job.quantity-5),'chip',say('See all orders','查看全部订单'))+'</div>'):chips(job.orders);
 $('detail').innerHTML=head+el('parts',cols+parts)+el('insight',intro+'<div class="small" style="margin-top:6px">'+say(job.quantity===1?'This task serves one order.':'Orders sharing this batch',job.quantity===1?'本次任务仅对应一单。':'本批次对应的订单')+'</div>'+members+el('math',math));
}
function drawStrategy(){
 const batched=options.mode==='batched',limit=options.limit||18;
 $('strategy').innerHTML=pair('<h2>'+say('Production strategy','生产策略')+'</h2>',btn('reset',ico('reset',13)+say('Reset','重置'),'mini'))+
 el('switch',toggle('batched',ico('batch',16)+say('Batch parts','合批生产'),batched)+toggle('individual',ico('single',16)+say('One by one','逐件生产'),!batched))+
 '<div id="limitWrap">'+pair('<label for="cap">'+say('Max batch size','每批数量上限')+'</label>','<span id="capLabel"></span>')+
 range('cap',1,18,1,limit,!batched)+el('ticks','<span>1</span><span>6</span><span>12</span><span>18</span>')+'</div><div id="impact"></div>';
 drawImpact();
}
function drawImpact(){
 const cap=$('cap');
 cap.style.setProperty('--pos',100*(cap.value-1)/17+'%');
 $('capLabel').innerHTML=tag(cap.disabled?say('Off','未启用'):cap.value+say(cap.value==='1'?' part':' parts',' 件'),'blue');
 const {last,first,batches,setups}=plan.stats,diff=base.stats.last-last;
 const duration=n=>Math.floor(n/60)+say('h ',' 小时 ')+(n%60)+say('m',' 分钟');
 const bar=(txt,val,blue=false)=>el('compare','<span>'+txt+'</span><div class="track"><i class="'+(blue?'strong':'')+'" style="width:'+100*val/Math.max(base.stats.last,last)+'%"></i></div><b>'+clock(val)+'</b>');
 const comp=options.mode==='individual'?Factory.plan(PARTS,{...options,mode:'batched'}).stats.last:last;
 $('impact').innerHTML=el('small',say('All orders complete','全部订单完工'))+
 el('row result','<span class="bigtime">'+clock(last)+'</span>'+(diff?tag((zh?(diff>0?'提前 ':'延后 ')+duration(Math.abs(diff)):duration(Math.abs(diff))+(diff>0?' earlier':' later')),diff<0?'blue':''):tag(options.mode==='individual'?say('Individual baseline','逐件生产基准'):say('Same finish','相同完工时间'),'blue')))+
 bar(say('Batched','合批'),comp,options.mode==='batched')+bar(say('Individual','逐件'),base.stats.last,options.mode==='individual')+
 el('stats',[[say('First bottle','首件完工'),clock(first)],[say('Part batches','零件批次'),batches],[say('Setups','设备准备'),setups]].map(([t,v])=>'<div><div class="small">'+t+'</div><b>'+v+'</b></div>').join(''));
}
const palette=['#f6a253','#4487ef','#14a795'];
function stop(){
 if(timer){cancelAnimationFrame(timer);timer=0}
 if($('play')){$('play').innerHTML=ico('play',17);$('play').title=say('Play production','播放生产过程');$('play').setAttribute('aria-label',$('play').title)}
}
function run(){
 if(timer)return stop();
 if(minute>=bound)minute=offset;
 const start=performance.now(),from=minute;
 $('play').innerHTML=ico('pause',16);
 $('play').title=say('Pause','暂停');$('play').setAttribute('aria-label',$('play').title);
 const step=now=>{
   minute=Math.min(bound,from+(now-start)*(bound-offset)/25000);
   updateClock();
   if(minute<bound)timer=requestAnimationFrame(step);
   else stop();
 };
 timer=requestAnimationFrame(step);
}
function updateClock(){
 minute=Math.min(Math.max(minute,offset),bound);
 const t=(minute-offset)/(bound-offset),x=100*t;
 $('scrub').style.setProperty('--pos',x+'%');
 $('scrub').value=minute;
 const ts=clock(Math.floor(minute*2)/2);
 $('scrub').setAttribute('aria-valuetext',ts);
 $('at').textContent=ts;
 const done=Object.values(plan.orders).filter(v=>v.finish<=minute).length;
 $('done').textContent=done+say(' / 100 done',' / 100 完成');
 $('cursor').style.left='calc('+x+'% + '+(1-t)+' * var(--axis) - '+(22*t)+'px)';
 if(orderView){
   const k=Object.values(current.parts).filter(j=>j.finish<=minute).length;
   const status=minute>=current.finish?say('Complete','已完工'):minute>=current.assembly.start?say('Assembling','装配中'):minute>=current.engrave.finish?say('Waiting for assembly','等待装配'):minute>=current.engrave.start?say('Engraving','刻字中'):minute>=current.ready?say('Waiting for engraving','等待刻字'):k+'/'+Object.keys(current.parts).length+say(' parts ready',' 件到齐');
   $('liveStatus').textContent=status;
 }
}
function pointerLabel(j){
 return name(j.station)+' · '+j.task+'   '+clock(j.start)+' – '+clock(j.finish);
}
function timeline(resetTime=false){
 stop();
 $('tooltip').hidden=true;
 const selected=byOrder.get(order).find(v=>v.role===active);
 const focus=selectedJob||current.parts[selected.part];
 const jobs=plan.jobs.filter(j=>!orderView || j.orders.includes(order));
 const key=[say('Setup','准备'),say('Production','加工'),say('Finishing','刻字和装配')].map((txt,i)=>'<span><i style="background:'+palette[i]+'"></i>'+txt+'</span>').join('');
 $('lineTop').innerHTML=el('row','<h2>'+say('Machine schedule','设备时间表')+'</h2>'+el('legend',key))+
 el('switch',toggle('all',say('All orders','全部订单'),!orderView)+toggle('only',orderLabel(order),orderView));
 offset=orderView?Math.floor(Math.min(...jobs.map(j=>j.start))):0;
 bound=orderView?current.finish:plan.stats.last;
 if(resetTime)minute=offset;
 const span=bound-offset;
 const left=t=>(t-offset)/span*100;
 const marks=[offset],delta=[1,2,3,5,10,15,20,30,60,90,120,180].find(n=>n>=span/7)||240;
 for(let n=Math.ceil((offset+span*.10)/delta)*delta; n<bound-span*.105; n+=delta)marks.push(n);
 marks.push(bound);
 const lines=marks.slice(1,-1).map(t=>'<i style="left:'+left(t)+'%"></i>').join('');
 let markup='<div id="scale"><span>'+say('Station','工位')+'</span>'+el('axis',marks.map(t=>'<span style="left:'+left(t)+'%">'+clock(t)+'</span>').join(''))+'</div>';
 roles.forEach((role,index)=>{
   const row=jobs.filter(j=>j.station===role);
   if(orderView&&!row.length)return;
   const bars=row.map(j=>{
    const pct=j.setup/(j.finish-j.start)*100;
    const bg=index>=5?palette[2]:'linear-gradient(to right,'+palette[0]+' '+pct+'%,'+palette[1]+' '+pct+'%)';
    const target=plan.jobs.indexOf(j);
    const hot=j===focus;
    const pos='left:'+left(j.start)+'%;width:'+(j.finish-j.start)/span*100+'%;background:'+bg;
    return '<button aria-label="'+pointerLabel(j)+'" class="job'+(hot?' hot':'')+'" data-job="'+target+'" style="'+pos+'" tabindex="'+(hot||row[0]===j||orderView?'0':'-1')+'"></button>';
   }).join('');
   markup+=el('lane','<span>'+name(role)+'</span>'+el('band',lines+bars));
 });
 $('plot').innerHTML=markup+'<div id="cursor"></div>';
 $('transport').innerHTML=el('transport',btn('play',ico('play',17),'play',say('Play production','播放生产过程'),'id="play"')+'<label for="scrub" class="clock" id="at"></label>'+range('scrub',offset,bound,.5,minute)+'<span id="done" class="small"></span>');
 const delay=current.assembly.start-current.engrave.finish;
 $('note').innerHTML=orderView?'<div>'+orderLabel(order)+' · <strong id="liveStatus"></strong></div><div>'+say('Kit ready ','零件到齐 ')+clock(current.ready)+say(' · Assembly wait ',' · 装配等待 ')+m(delay)+say(' · Done ',' · 完工 ')+clock(current.finish)+'</div>':
 '<div><strong>'+pointerLabel(focus)+'</strong> · '+say('Setup ','准备 ')+m(focus.setup)+say(' · Run ',' · 加工 ')+m(focus.finish-focus.start-focus.setup)+'</div>'+btn('trace',say('Trace '+orderLabel(order),'追踪 '+orderLabel(order))+ico('next',13),'link');
 updateClock();
}
function partFor(j){return byOrder.get(order).find(p=>j.parts.includes(p.part))}
function chooseJob(j){
 const me=j.orders.includes(order)?order:j.orders[0];
 if(me!==order){order=me;current=plan.orders[me];if(!byOrder.get(me).some(v=>v.role===active))active='Body'}
 const p=partFor(j);
 if(p)active=p.role;
 selectedJob=j;minute=j.start;
 drawModel();drawDetail();timeline();
}
function tip(b){
 const j=plan.jobs[+b.dataset.job],box=b.getBoundingClientRect(),t=$('tooltip');
 t.innerHTML='<b>'+pointerLabel(j)+'</b><br>'+say('Quantity ','数量 ')+j.quantity+' · '+say('Setup ','准备 ')+m(j.setup)+' · '+say('Run ','加工 ')+m(j.finish-j.start-j.setup)+'<br>'+say('Orders ','关联订单 ')+j.orders.slice(0,6).map(o=>o.slice(1)).join(', ')+(j.quantity>6?' …':'');
 t.hidden=false;t.style.left=Math.max(6,Math.min(innerWidth-t.offsetWidth-8,box.x+box.width/2-t.offsetWidth/2))+'px';
 t.style.top=(box.top<t.offsetHeight+20?box.bottom+6:box.top-t.offsetHeight-7)+'px';
}
for(const event of ['pointerover','focusin'])$('plot').addEventListener(event,e=>{const b=e.target.closest('.job');if(b)tip(b)});
for(const event of ['pointerout','focusout'])$('plot').addEventListener(event,()=>$('tooltip').hidden=true);
$('plot').addEventListener('keydown',e=>{
 const direction=e.key==='ArrowRight'?1:e.key==='ArrowLeft'?-1:0;
 if(!direction||!e.target.matches('.job'))return;
 e.preventDefault();
 (direction>0?e.target.nextElementSibling:e.target.previousElementSibling)?.focus();
});
function showModal(title,html,css=''){
 stop();
 $('modal').className=css;
 $('modal').style.fontFamily=css==='film'?'Arial, sans-serif':'';
 $('contents').innerHTML=pair('<h2>'+title+'</h2>',square('close','close',say('Close','关闭')))+html;
 if(!$('modal').open)$('modal').showModal();
 $('modal').scrollTop=0;
}
$('modal').addEventListener('close',()=>{
 if($('modal').open)return;
 $('modal').querySelector('video')?.pause();
 $('contents').innerHTML='';
});
$('modal').addEventListener('click',e=>{if(e.target===$('modal'))$('modal').close()});
function guide(){
 const items=[
 [say('Measure the CAD files','测量已有 CAD'),say('Each of the 100 STEP files represents one order. The software measures 432 solids and groups similar observations by shape, proportions and position.','每份 STEP 对应一张订单。程序测量 432 个实体，根据形状、比例和相对位置整理成 15 组观察。')],
 [say('Infer each part’s function','推断零件用途'),say('The agent inferred five component families from 15 groups of observations. A ring near the lid is a seal. A wide ring around the body is a sleeve.','智能体根据 15 组观察识别了 5 个零件家族。例如，杯盖下的薄环是密封圈，杯身外的宽环是护套。')],
 [say('Check which parts can share a run','检查能否合批'),say('The agent grouped 409 matching parts into 66 batches for review. Another 23 run alone. Nine items await review. For this simulation we assume an engineer cleared the materials, fit, tolerances and tooling.','智能体找出 66 组重复几何，覆盖 409 个零件，另有 23 件单做。实际分析仍有 9 项待复核，模拟假设材料、配合、公差和工装均已核实。')],
 [say('Assign machines and finish orders','按机器排队，再按订单装配'),say('The simulator schedules seven stations from 08:00. Batches with lower order IDs go first. Parts leave together when the whole batch is done. Complete kits queue for engraving, then assembly and inspection. Each operation waits for both the parts and the machine.','模拟器从 08:00 开始安排 7 个工位。按批内最小订单号排序，整批完工后取件。齐套的订单依次刻字、装配和检查。零件和设备都就绪才能开工。')]
 ];
 showModal(say('How it works','计算原理'),items.map(([h,t],i)=>el('guideStep','<i>'+(i+1)+'</i><div><h3>'+h+'</h3><p>'+t+'</p></div>')).join('')+
 el('bottom',btn('example',say('Compare two seals','对比两种密封圈'),'btn')+btn('lesson',say('Trace order 001','追踪 001 号'),'btn primary')));
}
function section(points,x,color){
 const start=Math.min(...points.map(v=>v[0])),low=Math.min(...points.map(v=>v[1]));
 const corners=points.map(([r,z])=>(x+(r-start)*48)+','+(117-(z-low)*48)).join(' ');
 return '<polygon points="'+corners+'" fill="'+color+'" fill-opacity=".15" stroke-width="2.6" stroke="'+color+'"/>';
}
function evidence(){
 const p=byOrder.get(order).find(p=>p.role===active);
 const radii=p.rz.map(v=>v[0]),z=p.rz.map(v=>v[1]);
 const height=Math.round((Math.max(...z)-Math.min(...z))*100)/100;
 const job=current.parts[p.part],matches=PARTS.filter(v=>p.role===v.role&&p.shape===v.shape);
 const trace=say('This task contains ','本次任务包含 ')+job.quantity+say(' of '+matches.length+' matching parts.',' 件。同规格共 '+matches.length+' 件。');
 const approval=say('An engineer still has to check materials, tolerances and tooling. This simulation assumes those checks passed.','模拟假设材料、公差和工装已通过复核。仅凭几何吻合还不能投产。');
 const reason=options.mode==='individual'?say('One-by-one mode releases each part separately.','逐件模式下，每件单独加工并交付。'):job.quantity<matches.length?say('The current batch limit splits matching parts in order number sequence.','按当前批量上限和订单编号，匹配零件分批加工。'):say('The software groups parts by function and 3D shape, including small features.','程序在功能家族内按三维形状分组，局部细节也要匹配。');
 const outside=Math.round(Math.max(...radii)*200)/100;
 let html='<p>'+orderLabel(order)+' · '+name(active)+' '+p.part+' · '+say('Shape ','形状 ')+p.shape+'</p>';
 html+=el('equation',say('Outer diameter ','外径 ')+outside+' mm &nbsp; · &nbsp; '+say('Height ','高度 ')+height+' mm')+
 '<p>'+reason+' '+trace+'</p><h3>'+say('Orders in ','对应订单 · ')+job.task+'</h3>'+chips(job.orders)+'<p>'+approval+'</p>';
 if(active==='Seal'){
   const flat=PARTS.find(v=>v.part==='P3'),grooved=PARTS.find(v=>v.part==='P65');
   html+='<h3>'+say('Same dimensions, different profiles','标称尺寸相同，剖面不同')+'</h3><p>'+say('Both seals measure 48 × 44 × 2 mm. P65 has a groove 0.5 mm deep. The two seals belong to different batches.','两款都是 48 × 44 × 2 毫米。P65 多了 0.5 毫米深的槽，要分批加工。')+'</p>';
   html+=el('profile','<svg viewBox="0 0 440 151" role="img" aria-label="P3 and P65"><g>'+section(flat.rz,54,'#165ce8')+section(grooved.rz,277,'#df7415')+'</g><g fill="#304768" font-size="13" text-anchor="middle"><text x="102" y="141">P3 · B003</text><text x="325" y="141">P65 · B042</text></g></svg>')+el('bottom',btn('seal-O001',say('Inspect P3','查看 P3'),'btn')+btn('seal-O015',say('Inspect P65','查看 P65'),'btn primary'));
 }else html+=el('bottom',btn('example',say('See why two seals differ','比较两款密封圈'),'btn')+btn('trace',say('Trace order','追踪订单'),'btn primary'));
 showModal(say('Why this batch?','为什么这样分批？'),html);
}
function settings(){
 const input=(id,txt,min,max,step,conv)=>el('timing',pair('<label for="'+id+'">'+txt+'</label>','<b id="v-'+id+'">'+conv(options[id])+'</b>')+range(id,min,max,step,options[id]));
 showModal(say('Machine times','调整设备工时'),'<p>'+say('Adjust the simulated shop. Both strategies use the same times.','修改模拟工厂工时，合批和逐件两种方案使用相同设置。')+'</p>'+
 input('setupScale',say('Setup time multiplier','设备准备时间倍数'),0,1.5,.25,v=>v+'×')+input('bodyTime',say('Run time per body','单件杯身时间'),1,3,.5,m)+input('assemblyTime',say('Assembly and inspection per bottle','每只装配和检查时间'),1,4,.5,m)+
 '<p>'+say('Standard setup takes 4 minutes for bodies, 3 for necks and lids, and 2 for seals and sleeves. Consecutive identical shapes reuse the setup.','标准准备工时为杯身 4 分钟，瓶颈和杯盖 3 分钟，密封圈和护套 2 分钟。相邻相同规格可沿用上次准备。')+'</p>'+
 el('bottom',btn('restore',say('Defaults','默认值'),'btn')+btn('apply',say('Apply & recalculate','应用并重新排程'),'btn primary')));
}
function video(start=false){
 const path='media/100-bottles-en.mp4';
 const chapters=[
   [0,'Agent-based production planning','智能体辅助生产计划'],
   [6,'Decomposing CAD assemblies','CAD 装配体分解'],
   [24,'Inferring component families','推断零件家族'],
   [42,'Measuring commonality','度量家族共性'],
   [54,'Verifying solid geometry','核验实体几何'],
   [75,'Reviewing local design features','局部特征复核'],
   [89,'Forming production batches','形成生产批次'],
   [110,'Sequencing machine setups','工序排序与换型'],
   [131,'Scheduling parallel operations','并行工位排产'],
   [152,'Synchronizing final assembly','齐套与最终装配'],
   [173,'Explaining the simulated makespan','仿真总工期分析']
 ];
 const options=chapters.map(([t,en,cn],i)=>'<option value="'+i+'">'+String(i+1).padStart(2,'0')+' · '+say(en,cn)+'</option>').join('');
 const player='<div id="screen"><div class="filmframe"><video playsinline preload="metadata" '+(offline?'':'poster="media/bottles-cover.jpg"')+'></video><button id="startFilm"></button></div>'+
 '<div class="filmbar"><button id="videoToggle"></button><button id="sound"></button><span id="runtime">0:00</span><input type="range" min="0" max="194" step="0.1" value="0" id="seek" aria-label="'+say('Seek','视频进度')+'"><span id="filmDuration">3:14</span>'+
 '<button id="full" aria-label="'+say('Full screen','全屏')+'"><svg viewBox="0 0 24 24" width="19" height="19" stroke="currentColor" stroke-width="2" fill="none"><path d="M3 9V3h6m6 0h6v6m0 6v6h-6m-6 0H3v-6"/></svg></button></div></div>'+
 '<select id="chapter" aria-label="'+say('Chapter','章节')+'">'+options+'</select>';
 showModal(say('Agent-Based Production Planning for Customized CAD Assemblies','基于智能体的定制 CAD 装配体生产规划'),player+
 '<p>'+say('3:14 · English narration and captions. From component families to a simulated schedule.','3 分 14 秒 · 英文旁白与字幕。解析零件家族识别、合批与并行排产算法。')+
 '</p><a class="btn" id="saveFilm" href="'+path+'" download="100-bottles-en.mp4">'+ico('download')+say('Download MP4','下载视频')+'</a>','film');
 const v=$('screen').querySelector('video'),sw=$('videoToggle'),chap=$('chapter'),seek=$('seek'),time=$('runtime'),full=$('full'),total=$('filmDuration');
 const sound=$('sound'),intro=$('startFilm');
 const stamp=t=>Math.floor(t/60)+':'+String(Math.floor(t%60)).padStart(2,'0');
 function duration(){
   if(!Number.isFinite(v.duration))return;
   seek.max=v.duration;
   total.textContent=stamp(v.duration);
 }
 v.ondurationchange=duration;duration();
 function state(){
   if(!v.paused)intro.hidden=true;
   sw.innerHTML=ico(v.paused?'play':'pause',18);
   sw.title=v.paused?say('Play','播放'):say('Pause','暂停');
   sw.setAttribute('aria-label',sw.title);
 }
 function audioState(){
   const muted=v.muted||v.volume===0;
   sound.title=muted?say('Unmute','取消静音'):say('Mute','静音');
   sound.setAttribute('aria-label',sound.title);
   sound.innerHTML=ico(muted?'muted':'sound',19)+'<span>'+sound.title+'</span>';
   intro.innerHTML=ico('play',18)+(muted?say('Play muted','静音播放'):say('Play with sound','有声播放'));
 }
 function playFilm(){
   intro.hidden=true;
   v.play().catch(err=>{
     if(err.name==='AbortError'||!v.isConnected)return;
     intro.hidden=false;
     state();
   });
 }
 function toggleVideo(){if(v.paused)playFilm();else v.pause()}
 function progress(){
    const t=v.currentTime;
    seek.value=t;
    time.textContent=stamp(t);
    chap.selectedIndex=chapters.filter(c=>c[0]<=t+.001).length-1;
 }
 function unavailable(){
   if(!v.isConnected)return;
   $('screen').remove();
   if(offline)$('saveFilm').remove();
   chap.replaceWith(Object.assign(document.createElement('p'),{id:'filmUnavailable',textContent:
     offline?say('The local film is missing or cannot play. Open index.html in the full offline package and keep its media folder beside it.','本地影片缺失或无法播放。请打开完整离线包中的 index.html，并将 media 文件夹保留在同一目录下。'):
     say('The film could not load. You can download the MP4 below.','影片加载失败，可以在下方下载 MP4。')}));
 }
 v.onerror=unavailable;
 v.src=path;
 state();v.onplay=state;v.onpause=state;v.ontimeupdate=progress;
 audioState();v.onvolumechange=audioState;
 sound.onclick=()=>{
   v.muted=!(v.muted||v.volume===0);
   if(v.volume===0)v.volume=1;
 };
 intro.onclick=playFilm;
 sw.onclick=toggleVideo;v.onclick=toggleVideo;
 seek.oninput=()=>{v.currentTime=Number(seek.value)};
 chap.onchange=()=>{v.currentTime=chapters[Number(chap.value)][0]};
 full.onclick=()=>{
    if(document.fullscreenElement){document.exitFullscreen();return}
    if($('screen').requestFullscreen)$('screen').requestFullscreen().catch(()=>v.webkitEnterFullscreen?.());
    else if(v.webkitEnterFullscreen)v.webkitEnterFullscreen();
    else v.controls=true;
 };
 // A direct film link needs a gesture. Watch film already provides one.
 if(start)playFilm();
}
function draw(resetTime=true){head();drawModel();drawDetail();drawStrategy();timeline(resetTime)}
function refresh(){calc();drawDetail();drawStrategy();timeline(true)}
function pick(role){
 active=role;selectedJob=null;
 drawModel();drawDetail();timeline();
}
function choose(id,role=active){
 order=id;current=plan.orders[id];
 pick(byOrder.get(id).some(p=>p.role===role)?role:'Body');
}
function trace(){
 if($('modal').open)$('modal').close();
 orderView=true;timeline(true);
 document.querySelector('.timeline').scrollIntoView({behavior:'smooth',block:'nearest'});
}
function dispatch(a){
 if(a==='language'){zh=!zh;draw(false)}
 else if(a==='prev'||a==='next')choose(ids[(ids.indexOf(order)+(a==='prev'?-1:1)+ids.length)%ids.length]);
 else if(a==='whole'||a==='exploded'){exploded=a==='exploded';drawModel()}
 else if(a==='resetView')viewer.reset();
 else if(a.startsWith('pick-'))pick(a.slice(5));
 else if(a.startsWith('order-')||a.startsWith('seal-')){
   if($('modal').open)$('modal').close();
   const [what,id]=a.split('-');choose(id,what==='seal'?'Seal':active);
 }
 else if(modes.includes(a)){options.mode=a;refresh()}
 else if(a==='reset'){options={...Factory.defaults};refresh()}
 else if(a==='only'||a==='all'){orderView=a==='only';timeline(true)}
 else if(a==='trace')trace();
 else if(a==='play')run();
 else if(a==='settings')settings();
 else if(a==='why')evidence();
 else if(a==='example'){choose('O001','Seal');evidence()}
 else if(a==='guide')guide();
 else if(a==='film')video(true);
 else if(a==='close')$('modal').close();
 else if(a==='lesson'){options={...Factory.defaults};calc();drawStrategy();choose('O001','Body');trace()}
 else if(a==='restore'){
   for(const field of $('contents').querySelectorAll('input')){field.value=Factory.defaults[field.id];field.dispatchEvent(new Event('input',{bubbles:true}))}
 }
 else if(a==='apply'){
   for(const field of $('contents').querySelectorAll('input'))options[field.id]=Number(field.value);
   $('modal').close();refresh();
 }
 else if(a==='csv'){
   const url=URL.createObjectURL(new Blob([Factory.csv(plan)],{type:'text/csv;charset=utf-8'}));
   const link=document.createElement('a');link.href=url;link.download='100-bottles-'+options.mode+'.csv';document.body.append(link);link.click();link.remove();
   setTimeout(()=>URL.revokeObjectURL(url),3000);
 }
}
document.addEventListener('click',e=>{
 const b=e.target.closest('button');if(!b)return;
 if(b.dataset.action)dispatch(b.dataset.action);
 else if(b.dataset.job)chooseJob(plan.jobs[+b.dataset.job]);
});
document.addEventListener('change',e=>{if(e.target.id==='order'){choose(e.target.value);$('order').focus({preventScroll:true})}});
document.addEventListener('input',e=>{
 const b=e.target;
 if(b.id==='cap'){
   options.limit=b.value==='18'?0:Number(b.value);
   calc();drawDetail();drawImpact();timeline(true);
 }else if(b.id==='scrub'){
   stop();minute=Number(b.value);updateClock();
 }else if(b.matches('#contents .timing input[type=range]')){
   b.style.setProperty('--pos',100*(b.value-b.min)/(b.max-b.min)+'%');
   $('v-'+b.id).textContent=b.id==='setupScale'?b.value+'×':m(b.value);
 }
});
calc();draw();
if(params.get('film')==='1')video();
})();
