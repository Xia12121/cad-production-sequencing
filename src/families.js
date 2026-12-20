// The same STEP-derived geometry and changeover model drive the thumbnails,
// the three displayed totals, the selected-pair explanation and the CSV.
(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const {parts} = JSON.parse($('parts').textContent);
  const {groups, groupSource} = FamilyRefine.demoGroups(parts);
  const settings = Planner.defaults;
  const plan = FamilyRefine.plan(parts, settings, groups);
  const size = groups[0].length;
  const routes = [parts, plan.grouped, plan.order];
  const totals = routes.map(order => Report.summarize(order, settings));
  const colors = ['#ea7183', '#4788f5', '#29b49e', '#9573ef', '#f3a142'];
  const silver = '#a6a6a6';
  const images = new Map(), tiles = new Map(), lanes = [];
  const reduced = matchMedia('(prefers-reduced-motion: reduce)');
  const fmt = x => x.toFixed(2);
  const money = minutes => '$' + fmt(minutes * settings.rate / 60);
  const label = i => groups[i][0].label + 's';
  const names = ['File order', 'Grouped by family', 'Refined order'];
  const tasks = ['Group by family', 'Refine within families', 'Replay both rounds'];
  const prose = [
    'Start with the mixed STEP files. Read each row from left to right, then move down.',
    'Each family has its own row. The designs still follow their original file order.',
    'The families stay in place. Similar designs now run closer together within each row.'
  ];
  const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
  let stage = 0, busy = false;

  function cameraFor(part) {
    const view = Viewer.initial();
    const angles = {'Bottle':[.34,.46], 'Drawer pull':[.48,.48], 'Desk tray':[.82,.47], 'Phone stand':[.5,.54]};
    if (angles[part.label]) [view.el, view.az] = angles[part.label];
    return view;
  }

  async function unpack(b64) {
    const bytes = Uint8Array.from(atob(b64), c => c.charCodeAt(0));
    const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));
    return new Float32Array(await new Response(stream).arrayBuffer());
  }

  function renderPart(part, color) {
    const canvas = document.createElement('canvas');
    Viewer.render(canvas, part, color, 182, 157, cameraFor(part), false, .93);
    return canvas;
  }

  function partButton(part, action) {
    const button = document.createElement('button');
    button.className = 'part';
    button.dataset.id = part.id;
    button.title = part.id + ' · ' + part.variant;
    button.setAttribute('aria-label', button.title);
    const text = document.createElement('span');
    text.textContent = part.id;
    button.append(text);
    button.onclick = action;
    return button;
  }

  function paint(color) {
    for (const [part, button] of tiles) {
      const img = images.get(part)[color ? 'tint' : 'plain'];
      button.replaceChildren(img, button.lastChild);
    }
    $('board').dataset.finish = color ? 'family' : 'silver';
  }

  function colorLane(lane, n) {
    lane.style.setProperty('--paint', colors[n]);
    lane.style.setProperty('--tint', colors[n] + '14');
  }

  function rowInfo(index, mode) {
    const lane = lanes[index], badge = lane.firstChild;
    if (mode) colorLane(lane, index);
    else lane.removeAttribute('style');
    const first = index * size;
    const title = mode ? label(index) : 'Jobs ' + String(first+1).padStart(2,'0') + '–' + String(first + size).padStart(2,'0');
    const row = plan.rows[index];
    const subtitle = !mode ? 'Mixed designs' : mode === 1 ? fmt(row.before) + ' min' :
      fmt(row.before) + ' → ' + fmt(row.after) + ' min';
    badge.innerHTML = '<span><i></i>' + title + '</span><small>' + subtitle + '</small>';
    badge.title = 'Inspect ' + title.toLowerCase();
  }

  function arrange(mode) {
    const route = routes[mode];
    lanes.forEach((lane, i) => {
      lane.replaceChildren(lane.firstChild, ...route.slice(i*size, (i+1)*size).map(p => tiles.get(p)));
    });
  }

  function show(mode) {
    stage = mode;
    $('board').dataset.stage = mode;
    $('boardTitle').textContent = ['Mixed input', 'Family groups', 'Production order'][mode];
    $('description').textContent = prose[mode];
    $('helpText').textContent = mode ? 'Select a family to compare its two orders.' : 'Select a model to inspect its setup.';
    $('next').innerHTML = tasks[mode] + icon(mode === 2 ? 'reset' : 'arrow');
    $('changes').textContent = totals[mode].familyChanges + ' family changes';
    const inside = plan.rows.reduce((sum, row) => sum + (mode === 1 ? row.before : row.after), 0);
    const minutes = totals[mode].minutes, delta = totals[0].minutes - minutes;
    $('within').innerHTML = mode ? 'Within families <b>' + fmt(inside) + ' min</b>' :
      'Adjacent pairs <b>' + (parts.length-1) + '</b>';
    $('joins').innerHTML = mode ? 'Between families <b>' + fmt(minutes - inside) + ' min</b>' :
      'Estimated setup cost <b>' + money(minutes) + '</b>';
    $('saving').textContent = mode ? fmt(delta) + ' min saved vs file order · ' + money(delta) :
      'One job per STEP file';
    [...$('stages').children].forEach((button, i) => button.setAttribute('aria-pressed', i === mode));
    lanes.forEach((_, i) => rowInfo(i, mode));
  }

  function lock(value) {
    busy = value;
    $('board').setAttribute('aria-busy', value);
    $('board').inert = value;
    $('next').disabled = value;
    $('reset').disabled = value || stage === 0;
    for (const button of $('stages').children) button.disabled = value;
  }

  // Move the actual rendered objects. Round two uses only horizontal
  // translations inside each lane, with a short stagger between families.
  async function animate(mode) {
    const before = new Map();
    if (!reduced.matches) {
      for (const [part, tile] of tiles) before.set(part, tile.getBoundingClientRect());
    }
    if (mode === 0) paint(false);
    arrange(mode);
    if (before.size) {
      const refining = mode && stage;
      const motions = routes[mode].map((part, j) => {
        const tile = tiles.get(part), a = before.get(part), b = tile.getBoundingClientRect();
        const x = a.left - b.left, y = refining ? 0 : a.top - b.top;
        const delay = refining ? Math.floor(j / size)*400 : 300*j/parts.length;
        const run = tile.animate([
          {transform:'translate(' + x + 'px,' + y + 'px)'},
          {transform:'translate(' + .5*x + 'px,' + .5*y + 'px) scale(.84)', offset:.5},
          {transform:'translate(0,0)'}
        ], {duration:refining ? 860 : 1140, delay, fill:'backwards', easing:'cubic-bezier(.46,0,.16,1)'});
        return run.finished;
      });
      if (refining) {
        lanes.forEach((lane,i) => motions.push((async () => {
          await wait(i * 400);
          lane.classList.add('lit');
          await wait(860);
          rowInfo(i, mode);
          lane.classList.remove('lit');
        })()));
      }
      await Promise.all(motions);
    }
    // Keep every model silver until the last grouping move has landed.
    if (mode && stage === 0) {
      paint(true);
      if (!reduced.matches) {
        for (const {tint} of images.values()) tint.animate(
          [{filter:'saturate(0)'}, {filter:'saturate(1)'}], {duration:360}
        );
      }
    }
    show(mode);
  }

  async function go(target, replay=false) {
    if (busy || (target === stage && !replay)) return;
    lock(true);
    try {
      if (replay) {
        await animate(0);
        if (!reduced.matches) await wait(650);
      }
      if (stage === 0 && target === 2) {
        await animate(1);
        if (!reduced.matches) await wait(950);
      }
      await animate(target);
    } finally { lock(false); }
  }

  // Inspect either the initial row or the same family before and after
  // refinement. Use the full route for the incoming edge, including joins.
  let selected, view, dragging, frame;
  function draw(fast=false) {
    if (!$('detail').open) return;
    Viewer.render($('model'), selected, stage ? images.get(selected).color : silver,
      fast ? 460 : 880, fast ? 270 : 516, view, fast, .88);
  }
  function inspect(part, mode) {
    selected = part;
    view = cameraFor(part);
    const route = routes[mode], index = route.indexOf(part), previous = route[index-1];
    const change = Planner.transition(previous, part, settings);
    $('modelName').textContent = part.id + ' · ' + part.variant;
    $('dimensions').textContent = part.label + ' · ' + part.dimensions.map(x => +x.toFixed(1)).join(' × ') + ' mm';
    const entries = [
      [names[mode], 'Job ' + (index+1) + ' of ' + parts.length],
      ['Previous job', previous ? previous.id : 'First job'],
      ['Similarity', previous ? (Report.similarity(previous, part)*100).toFixed(1) + '%' : '—'],
      ['Incoming setup', fmt(change.minutes) + ' min · ' + money(change.minutes)]
    ];
    $('partStats').replaceChildren();
    for (const [key,value] of entries) {
      const row = document.createElement('div');
      for (const [tag,text] of [['dt',key],['dd',value]]) {
        const el = document.createElement(tag);
        el.textContent = text;
        row.append(el);
      }
      $('partStats').append(row);
    }
    for (const button of $('comparisons').querySelectorAll('.part')) {
      button.setAttribute('aria-pressed', button.dataset.id === part.id && +button.dataset.mode === mode);
    }
    draw();
  }

  function details(part) {
    const i = Math.floor(routes[stage].indexOf(part)/size);
    $('detailTitle').textContent = stage ? label(i) : 'File order';
    const {before, after} = plan.rows[i];
    $('detailSummary').textContent = stage ?
      'Within this family, ' + fmt(before) + ' min → ' + fmt(after) + ' min. Select a design to see its incoming changeover.' :
      'Select any part to check its predecessor and estimated setup.';
    $('comparisons').replaceChildren();
    for (const mode of stage ? [1,2] : [0]) {
      const lane = document.createElement('div');
      lane.className = 'lane';
      if (stage) colorLane(lane,i);
      const badge = document.createElement('div');
      badge.className = 'badge';
      badge.innerHTML = ['Input','Grouped','Refined'][mode] + '<small>' +
        (mode ? fmt(mode===1 ? before : after) + ' min' : size + ' designs') + '</small>';
      lane.append(badge);
      for (const item of routes[mode].slice(i*size,(i+1)*size)) {
        const button = partButton(item, () => inspect(item,mode));
        const copy = document.createElement('canvas'), src = images.get(item)[stage ? 'tint' : 'plain'];
        copy.width = src.width;
        copy.height = src.height;
        copy.getContext('2d').drawImage(src,0,0);
        button.prepend(copy);
        button.dataset.mode = mode;
        lane.append(button);
      }
      $('comparisons').append(lane);
    }
    $('detail').showModal();
    inspect(part, stage);
    $('comparisons').querySelector('[aria-pressed=true]').scrollIntoView({block:'nearest', inline:'nearest'});
  }
  const canvas = $('model');
  canvas.onpointerdown = e => {
    dragging = {x:e.clientX, y:e.clientY, ...view};
    canvas.setPointerCapture(e.pointerId);
  };
  canvas.onpointermove = e => {
    if (!dragging) return;
    view.az = dragging.az + (e.clientX - dragging.x)*.012;
    view.el = Math.max(-1.52, Math.min(1.52, dragging.el + (e.clientY-dragging.y)*.012));
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(() => draw(true));
  };
  canvas.onlostpointercapture = () => {dragging=null; cancelAnimationFrame(frame); draw()};
  $('detail').onclose = () => {dragging=null; cancelAnimationFrame(frame); $('comparisons').replaceChildren()};
  document.querySelectorAll('[data-close]').forEach(b => {b.onclick = () => b.closest('dialog').close()});
  $('guide').onclick = () => $('method').showModal();
  $('export').onclick = () => {
    const csv = Report.toCSV(Report.create(parts, plan.order, settings));
    const link = document.createElement('a');
    link.href = URL.createObjectURL(new Blob([csv], {type:'text/csv;charset=utf-8'}));
    link.download = 'refined-sequence.csv';
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 2000);
  };

  async function start() {
    $('scope').textContent = parts.length + ' STEP models · 1 batch';
    const geometry = groupSource === 'geometry';
    $('source').textContent = geometry ? 'Families detected from geometry' : 'Families from sample labels';
    $('groupMethod').textContent = geometry ?
      'The algorithm starts with one group per design and merges the nearest groups by average distance. Two thirds of each distance comes from D and one third from the stock dimensions. A silhouette score favors groups that are tight and well separated. Each family keeps its file order.' :
      'The automatic geometry clusters differ from the five known sample families. This demonstration uses the sample labels to form the rows. Within each row the parts keep their original file order.';
    const [a,b] = plan.order, d = 1 - Report.similarity(a,b);
    $('worked').textContent = 'For example, ' + a.id + ' → ' + b.id + ' has D = ' + d.toFixed(4) +
      '. This adds ' + fmt(d * settings.geometry) + ' minutes across one of ' + (parts.length-1) + ' transitions.';
    const meshes = JSON.parse($('meshes').textContent);
    await Promise.all(parts.map(async p => {p.positions = await unpack(meshes[p.id])}));
    $('meshes').remove();
    $('parts').remove();
    document.documentElement.style.setProperty('--n', size);
    names.forEach((name, i) => {
      const button = document.createElement('button');
      button.className = 'stage';
      button.innerHTML = icon(['shuffle','layers','sort'][i]) + '<div><span>' +
        (i ? 'Round ' + i + ' · ' : '') + name + '</span><strong>' +
        fmt(totals[i].minutes) + ' <small>min<em> setup</em></small></strong></div>';
      if (i) {
        const percent = (1 - totals[i].minutes / totals[i-1].minutes)*100;
        const badge = document.createElement('b');
        badge.innerHTML = icon('fall') + percent.toFixed(1) + '%';
        badge.title = fmt(totals[i-1].minutes-totals[i].minutes) + ' min saved vs ' + names[i-1].toLowerCase();
        button.append(badge);
      }
      button.onclick = () => go(i);
      $('stages').append(button);
    });
    for (const [i, group] of groups.entries()) {
      if (group.length !== size) throw new Error('Sample families must have equal sizes');
      const lane = document.createElement('div');
      lane.className = 'lane';
      const badge = document.createElement('button');
      badge.className = 'badge';
      badge.onclick = () => details(routes[stage][i*size]);
      lane.append(badge);
      lanes.push(lane);
      $('board').append(lane);
      for (const part of group) {
        const color = colors[i];
        images.set(part, {plain:renderPart(part,silver), tint:renderPart(part,color), color});
        tiles.set(part,partButton(part, () => details(part)));
      }
      await wait(0);
    }
    $('next').onclick = () => go(Math.min(2,stage+1), stage===2);
    $('reset').onclick = () => go(0);
    paint(false);
    arrange(0);
    show(0);
    lock(false);
    $('export').disabled = false;
    $('loading').hidden = true;
    $('studio').hidden = false;
  }

  start().catch(error => {
    $('loading').textContent = 'Unable to render STEP models. ' + error.message;
    console.error(error);
  });
})();
