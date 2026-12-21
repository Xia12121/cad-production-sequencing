'use strict';
const $ = id => document.getElementById(id);
const data = JSON.parse($('record').textContent);
const verified = data.standard.status.changes[0];
const {comparison, batches} = data.plan;
const state = {lang:location.hash === '#zh' || (!location.hash && navigator.language.startsWith('zh')) ? 'zh':'en',
  locked:false, round:0, selected:'C', exploded:false, after:false};
const zh = () => state.lang === 'zh';
const t = (en,cn) => zh()?cn:en;
const run = () => state.locked ? data.locked : data.standard;
const names = {A:['Gym','健身'],B:['Office','办公'],C:['Travel','旅行'],D:['Kids','儿童'],E:['Event','赠品']};
const lids = {straw:['Straw','吸管盖'],screw:['Screw','旋盖'],flip:['Flip','翻盖']};
const esc = v => String(v).replace(/[&<>"']/g,m=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
const btn = (id, active, label) => '<button id="'+id+'" aria-pressed="'+active+'">'+label+'</button>';
const click = (id,fn) => { $(id).onclick = fn; };
const facts = pairs => '<dl class="facts">'+pairs.map(([k,v])=>'<div><dt>'+k+'</dt><dd>'+v+'</dd></div>').join('')+'</dl>';
const angles = {A:-.43,B:-.2,C:-.3,D:-.1,E:.01};
function heading(){
  document.documentElement.lang=zh()?'zh-CN':'en';
  $('language').textContent=t('中文','English');
  $('heading').innerHTML='<div class="lead"><div><div class="kicker">'+t('Recorded run · DeepSeek V4 Pro','运行回放 · DeepSeek V4 Pro')+'</div><h1>'+
    (state.locked?t('What if the neck must stay at 62.7 mm?','客户要求保留 62.7 mm 时，能改吗？'):t('Five bottles, one undersized neck','五款水杯，一个偏小的杯口'))+
    '</h1></div><div class="choices">'+btn('normal',!state.locked,t('Five orders','五款订单'))+btn('locked',state.locked,t('Locked neck','客户锁定杯口'))+'</div></div>';
  for(const id of ['normal','locked'])click(id,()=>{
    Object.assign(state,{locked:id==='locked',round:0,selected:'C',after:false,exploded:false});render();
  });
}
function geometry(p){
  return state.after && p.id===verified.id && !state.locked ? {...p,neck:verified.after_mm} : p;
}
function draw(){
  for(const p of run().products){
    const c=$('model-'+p.id);
    if(c)BottleView.draw(c,geometry(p),{spread:state.exploded ? .9:0,angle:angles[p.id]});
  }
}
function inspect(){
  const r=run(), p=r.products.find(x=>x.id===state.selected), v=geometry(p);
  const flag=Math.abs(v.neck-v.target) > r.evidence.tolerance_mm+1e-8;
  const lines = [
    [t('Material','杯身'),p.material==='steel'?t('Steel','不锈钢'):t('Plastic','塑料')],
    [t('Lid','杯盖'),t(...lids[p.lid])],
    [t('Neck','杯口'),'<span class="'+(flag?'bad':'ok')+'">'+v.neck+' mm</span>'],
    [t('Target','目标'),p.target+' mm'],
    [t('Seal','密封圈'),p.gasket+' mm'],
    [t('Solids','实体数'),r.readings.find(m=>m.id===p.id).solids]
  ];
  $('details').innerHTML='<div class="kicker">'+t('Order ','订单 ')+p.id+' · '+p.qty+t(' units',' 件')+'</div><h2>'+
   t(...names[p.id])+t(' bottle','杯')+'</h2><p>'+
   (flag?(state.locked?t('Hold for review. The customer locked the neck.','客户锁定杯口，需人工复核。'):
   t('0.3 mm below target. The allowed deviation is ±0.1 mm.','低于目标 0.3 mm，超出 ±0.1 mm 公差。')):
   (p.id==='C'?t('Verified after rebuilding. The flip lid and finish are unchanged.','重建复检通过，翻盖和涂层保持不变。'):t('The measured neck matches the specified interface.','实测杯口与指定接口一致。')))+'</p>'+facts(lines);
  for(const b of document.querySelectorAll('.bottle'))b.setAttribute('aria-pressed',String(b.dataset.id===p.id));
}
function stage(){
  const r=run();
  const row=r.products.map(p=>{
    const n=geometry(p).neck;
    return '<button class="bottle" data-id="'+p.id+'"><canvas aria-hidden="true" id="model-'+p.id+'"></canvas><span class="name"><span class="num">'+p.id+'</span>'+t(...names[p.id])+'</span><span class="measure '+(n!==p.target?'bad':'')+'">'+n+' mm</span><span class="barline"></span></button>';
  }).join('');
  $('stage').innerHTML='<div class="lineup"><div class="visual"><div class="spread"><div class="choices">'+
    btn('together',!state.exploded,t('Assembled','装配'))+btn('apart',state.exploded,t('Exploded','拆解'))+
    '</div>'+(state.locked?'<span class="small">'+t('Originals retained','保留原件')+'</span>':'<div class="choices">'+
    btn('before',!state.after,t('Before','修复前'))+btn('after',state.after,t('After repair','修复后'))+'</div>')+
    '</div><div class="bottles">'+row+'</div><div class="spread"><small>'+
    (BottleView.hasGL?t('Select a bottle or drag to rotate','选择杯子，拖动可旋转'):t('Schematic preview','简化示意图'))+
    '</small><small>'+t('Neck diameter · mm','杯口直径 · mm')+'</small></div></div><div class="inspector" id="details" aria-live="polite"></div></div>';
  for(const b of document.querySelectorAll('.bottle')){
    b.onclick=()=>{state.selected=b.dataset.id;inspect()};
    const c=b.querySelector('canvas'), id=b.dataset.id;
    let start;
    c.onpointerdown=e=>{start=[e.clientX,angles[id]];c.setPointerCapture(e.pointerId)};
    c.onpointermove=e=>{if(start){angles[id]=start[1]+(e.clientX-start[0])*.025;draw()}};
    c.onlostpointercapture=c.onpointercancel=c.onpointerup=()=>{start=null};
  }
  for(const id of ['together','apart'])click(id,()=>{state.exploded=id==='apart';stage()});
  if(!state.locked)for(const id of ['before','after'])click(id,()=>{
    state.after=id==='after';
    state.selected='C';
    state.round=state.after?Math.max(3,state.round):Math.min(2,state.round);
    stage();trace();$(id).focus({preventScroll:true});
  });
  inspect();draw();
}
function notes(){
  const r=run(), ev=r.evidence, ids=ev.peers.map(p=>p.id).join(', '), lock=state.locked;
  const n=r.readings.reduce((sum,p)=>sum+p.solids,0);
  const platform=r.platforms.map(g=>g.join(' + ')).join(' / ');
  const total=r.products.reduce((a,v)=>a+v.qty,0);
  return [
    [t('Inspect','检查'),lock?t('Generate and inspect B and C','生成并检查 B、C 两款水杯'):t('Read the STEP assemblies','读取 STEP 装配体'),
     lock?t('The CAD tool builds two assemblies from the B and C recipes, exports STEP files and reads them back to measure the parts.','本地 CAD 工具根据 B、C 两款配方建模，导出 STEP 并重新读取，测量各个零件。'):
     t('The local CAD kernel measures every part, checks the named template and compares the files with the supplied design parameters.','本地 CAD 工具测量各实体，并将具名 STEP 与参数模板交叉核对。'),
     t('Only inspection is enabled. DeepSeek receives the counts, while the STEP files stay local.','此时只能调用检查工具。模型获得款数和实体数，三维文件留在本地。'),
     r.products.length+t(' designs · ',' 款 · ')+n+t(' solids',' 个实体')],
    [t('Group','分组'),t('Group by the intended interface','按目标接口分组'),
     t('The code matches material, diameter, height and target opening. C stays with its 63 mm peers while its measured neck is flagged.','代码按材料、杯身直径、高度和目标接口匹配。C 与同平台的 63 mm 杯子归在一组，实测杯口单独标记异常。'),
     t('Grouping is the only enabled tool. The code has already identified C.','分组是本轮唯一可用的工具。C 的异常由代码判定。'),
     platform+' · '+t('Pending C','待核验 C')],
    [t('Evidence','查证'),t('Check the mating parts and the brief','检查配合件和客户要求'),
     t('C measures 62.7 mm. Its lid, seal and body port all specify 63 mm. The code selects verified peers on the same platform.','C 的杯口实测 62.7 mm。杯盖、密封圈和杯身接口均为 63 mm。程序筛出同一平台的合格参照件。'),
     lock?t('The customer requires exactly 62.7 mm. The structured lock prevents a repair call.','客户要求保留 62.7 mm。结构化锁定字段禁止调用修复工具。'):
     t('The brief specifies 63 mm. Code permits edits to the neck or seal and flags only the neck.','客户明确指定 63 mm。代码允许修改杯口或密封圈，检测到的偏差只有杯口。'),
     t('References ','参考款 ')+ids+' · '+(lock?'customer_lock':t('No blockers','无阻塞项'))],
    [lock?t('Review','复核'):t('Repair','修复'),lock?t('Escalate the conflicting requirements','提交人工复核'):t('Repair one parameter on C','只改 C 的一个参数'),
     lock?t('The measured neck conflicts with the required mating size. DeepSeek requested review and gave a reason.','实测杯口与配合尺寸冲突。DeepSeek 请求复核并说明原因。'):
     t('DeepSeek chose repair over review and named A. The code accepts only the declared target, rebuilds C and checks the other components.','DeepSeek 选择修复并指定 A。代码只接受预设的目标值，重建 C 并比对其他零件。'),
     lock?t('The repair tool was unavailable. No production plan was issued.','修复工具不可用，系统没有发布生产计划。'):
     t('DeepSeek could also recheck the evidence or request review. A and B both qualify as references. The code logs the choice and uses C’s own target.','DeepSeek 也可以再次查证或提交复核。A 和 B 都符合条件。代码记录所选参照，按 C 自己的目标值重建。'),
     lock?t('Review required · no edit','转人工 · 无修改'):'62.7 → 63 mm · '+t('Verified','已验证')],
    [t('Plan','排产'),t('Batch compatible parts, then sequence them','按兼容规格合批，再优化顺序'),
     t('Local software groups the seals into two sizes. The three lid styles need five distinct specifications. Printing and accessories come later.','本地算法将密封圈分为两批。三种杯盖款式因接口不同要备五种规格。印刷和选配在后段处理。'),
     t('DeepSeek initiates planning. Python fixes the operation order and computes quantities, setup and cost.','DeepSeek 触发排产。Python 按既定工序计算数量、换型时间和成本。'),
     total+t(' units · ',' 件 · ')+batches.length+t(' lots',' 个作业批次')]
  ].slice(0,r.status.rounds);
}
function showRound(i){
  state.round=i;state.selected='C';state.after=i>=3&&!state.locked;state.exploded=i===2||i===3;
  stage();trace();$('step'+i).focus({preventScroll:true});
}
function trace(){
  const r=run(),all=notes(),i=state.round;
  const [label,title,task,role,output]=all[i];
  const call=r.calls[i], use=r.tokens[i];
  const args=['','','id="C"',state.locked?'id="C", reason='+JSON.stringify(r.status.reviews[0].reason):'id="C", field="'+verified.field+'", value_mm='+verified.after_mm+', reference_id="'+verified.reference_id+'"',''];
  $('trace').innerHTML='<div class="section-head"><div class="spread"><h2>'+t('Tool calls','工具调用过程')+'</h2><small>'+r.status.model+' · '+r.status.usage.total_tokens+' tokens</small></div><p>'+
    t('Select a round to see what the model could choose and what the software computed.','选择轮次，查看模型的选择范围和代码执行的计算。')+'</p></div><div class="steps">'+
    all.map((step,j)=>btn('step'+j,i===j,'<b>'+(j+1)+'</b>'+step[0])).join('')+
    '</div><div class="call" aria-live="polite"><div><h3>'+title+'</h3><p>'+task+'</p>'+
    (i===2?'<blockquote>'+esc(r.evidence.prompt)+'</blockquote>':'')+'<p class="verdict">'+role+
    '</p></div><div class="code"><small>'+t('Round ','第 ')+(i+1)+t(' · ',' 轮 · ')+use+' tokens</small><pre>'+esc(call+'('+args[i]+')')+'</pre><span class="output">'+esc(output)+'</span></div></div>';
  all.forEach((_,j)=>click('step'+j,()=>showRound(j)));
}
function result(){
  if(state.locked){
    $('result').innerHTML='<div class="section-head"><h2>'+t('Production on hold','整批暂停排产')+'</h2></div><div class="onhold">'+
      (zh()?esc(run().status.reviews[0].reason):'The customer explicitly locked the neck at 62.7 mm, conflicting with the 63 mm interface. The original model is retained.')+'</div>';
    return;
  }
  const key=['original','batched','optimized'],lbl=zh()?['逐单完成','规格合批','组内排序']:['Order by order','Batched','Sequenced'];
  const bars=key.map((k,i)=>'<div class="metric"><span>'+lbl[i]+'</span><span class="track"><i style="width:'+comparison[k].setup_min/comparison.original.setup_min*100+'%"></i></span><strong>'+comparison[k].setup_min+t(' min',' 分钟')+'</strong></div>').join('');
  const ops=zh()?['杯身','杯口','密封圈','杯盖','表面处理','配件','装配']:['Bodies','Necks','Seals','Lids','Finishes','Sleeves','Assembly'];
  $('result').innerHTML='<div class="section-head"><div class="spread"><h2>'+t('Estimated setup time','模拟换型时间')+'</h2><button class="primary" id="csv">'+t('Download CSV','下载 CSV')+'</button></div><p>'+
    t('Single-line illustration. The planner assumes 12 minutes per operation change. Processing time and deadlines are excluded.','示例为单条产线，跨工序切换按 12 分钟计，不含加工时间和交期。')+'</p></div><div class="metrics"><div>'+bars+
    '<p class="small">'+t('Sequencing saves 3 minutes by putting screw lids together and flip lids together.','将旋盖和翻盖分别排在一起，杯盖工序再节省 3 分钟。')+
    '</p></div><div class="comparison"><h3>'+t('Rules-only comparison','纯规则对照')+'</h3><p>'+
    t('With the same five recipes, the offline rules produced the same repair record and the same 21 batches. The timing differences compare scheduling strategies.','输入同样的五款配方，纯规则也得到相同的修复记录和 21 个批次。时间差来自不同的排产策略。')+'</p></div></div>'+
    '<details><summary>'+t('Inspect all 21 batches','查看全部 21 个作业批次')+'</summary><div class="rows"><table><thead><tr>'+
    (zh()?['批次','工序','规格','订单','件数','换型 / 分钟']:['Lot','Operation','Specification','Orders','Qty','Setup · min']).map((v,j)=>'<th class="'+(j>=4?'num':'')+'">'+v+'</th>').join('')+
    '</tr></thead><tbody>'+batches.map((x,j)=>'<tr><td>'+(j+1)+'</td><td>'+ops[x.step-1]+'</td><td>'+esc(x.spec)+'</td><td>'+esc(x.ids.join(' + '))+'</td><td class="num">'+x.quantity+'</td><td class="num">'+x.setup_min+'</td></tr>').join('')+'</tbody></table></div></details>';
  click('csv',()=>{
    const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([data.csv],{type:'text/csv;charset=utf-8'}));a.download='sequence.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000);
  });
}
function render(){
  heading();stage();trace();result();
  $('footer').innerHTML='<p>'+t('This offline replay uses recorded calls and measurements. The interactive models illustrate the CAD parameters. No API requests are made.','离线回放使用已记录的调用和测量结果。三维模型按参数示意，页面不会调用模型 API。')+'</p>'+
   '<p>'+t('Research example only. Actual fit, sealing and shop performance require engineering validation.','研究样例。实际装配、防漏和产线性能需要工程验证。')+'</p>';
}
click('language',()=>{state.lang=zh()?'en':'zh';location.hash=state.lang;render()});
new ResizeObserver(draw).observe($('stage'));
render();
