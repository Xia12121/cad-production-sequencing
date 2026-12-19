// Shared reporting for the browser and the batch CLI.
(function (root) {
  const planner = root.Planner || require('./optimizer.js');
  function similarity(a,b) {
    return 1 - planner.transition(a,b,{geometry:1}).geometry;
  }
  function summarize(order, settings) {
    const sum = planner.summarize(order, settings);
    let total = 0;
    for (let i=1; i<order.length; i++) total += similarity(order[i-1],order[i]);
    if (order.every(p=>p.label||p.family)) {
      sum.familyChanges=order.slice(1).filter((p,i)=>(p.label||p.family)!==(order[i].label||order[i].family)).length;
    } else sum.familyChanges = null;
    return {...sum, similarity: total / Math.max(1,order.length-1)};
  }
  function create(original, ordered, preferences, warnings = []) {
    const settings = { ...planner.defaults, ...preferences };
    const originalPos = new Map(original.map((p,i)=>[p.id,i+1]));
    const before = summarize(original,settings), after = summarize(ordered,settings);
    let cumulative = 0;
    const parts = ordered.map((part,i)=>{
      const {positions, ...plain} = part;
      const change = planner.transition(ordered[i-1],part,settings);
      cumulative += change.minutes;
      return {...plain, sequence:i+1, originalPosition:originalPos.get(part.id),
        previousId: ordered[i-1]?.id ?? null,
        similarity: i ? similarity(ordered[i-1],part) : null,
        setupMinutes:change.minutes, setupCostUSD:change.minutes*settings.rate/60,
        cumulativeSetupMinutes:cumulative, change};
    });
    return {
      basis: 'Single machine. Estimates for adjacent changeovers only. Unknown inputs are excluded.',
      settings, original:before, selected:after,
      savedMinutes: before.minutes-after.minutes, savedUSD:before.cost-after.cost, warnings, parts
    };
  }
  function cell(x) {
    let s=String(x ?? '');
    if (/^\s*[=+@\-]/.test(s)) s="'"+s;
    return /[,"\r\n]/.test(s) ? '"'+s.replace(/"/g,'""')+'"' : s;
  }
  function toCSV(result) {
    const heading='sequence,id,source,original_position,previous_id,similarity_pct,setup_min,setup_cost_usd,cumulative_setup_min,geometry_min,material_min,fixture_min,tools_min,x,y,z,volume,area,holes,family,material,fixture,tools,display_group,output_file,design';
    const lines = result.parts.map(p => [p.sequence,p.id,p.source,p.originalPosition,p.previousId,
      p.similarity==null?'':(p.similarity*100).toFixed(3),p.setupMinutes.toFixed(6),p.setupCostUSD.toFixed(6),
      p.cumulativeSetupMinutes.toFixed(6), ...['geometry','material','fixture','tools'].map(k=>p.change[k].toFixed(6)),
      ...p.dimensions,p.volume,p.area,p.holes,p.family,p.material,p.fixture,p.tools?.join('|'),p.displayGroup||p.label||p.family,p.outputFile,p.variant].map(cell).join(','));
    return [heading,...lines,''].join('\r\n');
  }
  root.Report={create, summarize, similarity, toCSV};
  if(typeof module!=='undefined') module.exports=root.Report;
})(globalThis);
