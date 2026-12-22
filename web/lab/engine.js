// Browser equivalent of scripts/simulate_schedule.py, with optional lot limits and time changes.
;(() => {
  'use strict';

  const roles = Object.freeze(['Body', 'Neck', 'Seal', 'Lid', 'Sleeve', 'Engraving', 'Assembly and inspection']);
  const defaults = Object.freeze({mode: 'batched', limit: 0, setupScale: 1, bodyTime: 2, assemblyTime: 2});
  const compare = (a, b) => a < b ? -1 : a > b ? 1 : 0;
  // Round off numerical noise so equal kit times stay tied when using decimal minutes.
  const minutes = n => Math.round(n * 1e8) / 1e8;

  function plan(parts, options = {}) {
    const {mode, limit, setupScale, bodyTime, assemblyTime} = {...defaults, ...options};
    if (!['batched', 'individual'].includes(mode) || !Number.isSafeInteger(limit) || limit < 0 ||
        ![setupScale, bodyTime, assemblyTime].every(Number.isFinite) ||
        setupScale < 0 || bodyTime <= 0 || assemblyTime <= 0) {
      throw new RangeError('Invalid scheduling policy, batch size or machine times');
    }
    const times = new Map([
      ['Body', [4, bodyTime]], ['Neck', [3, 1]], ['Seal', [2, 0.5]], ['Lid', [3, 1]], ['Sleeve', [2, 1]]
    ]);
    const orders = Object.create(null);
    const groups = new Map();
    const seen = new Set();

    // Only a recorded geometry batch can combine parts. Family membership alone is insufficient.
    for (const p of [...parts].sort((a, b) => compare(a.order, b.order))) {
      const {order, part, role, shape, batch} = p;
      if (!times.has(role) || !/^O\d+$/.test(order) || !/^P\d+$/.test(part) || seen.has(part) ||
          !/^[GU]\d+$/.test(shape) || (batch && !/^B\d+$/.test(batch))) {
        throw new Error('Invalid or duplicate part ' + part);
      }
      seen.add(part);
      const id = mode === 'batched' && batch ? batch : part;
      if (!groups.has(id)) groups.set(id, {role, shape, members: []});
      const group = groups.get(id);
      if (group.role !== role || group.shape !== shape) throw new Error('Incompatible parts in ' + id);
      group.members.push(p);
      if (!orders[order]) orders[order] = {ready: 0, parts: {}};
    }

    // Split first, then dispatch by the smallest order number in each resulting lot.
    const queues = new Map([...times.keys()].map(role => [role, []]));
    for (const [id, {role, shape, members}] of groups) {
      const size = limit || members.length;
      for (let i = 0; i < members.length; i += size) {
        const task = size < members.length ? id + '.' + (1 + i / size) : id;
        queues.get(role).push({task, shape, members: members.slice(i, i + size)});
      }
    }

    const jobs = [];
    let setups = 0;
    for (const [station, queue] of queues) {
      const [change, unit] = times.get(station);
      let start = 0, previous = null;
      queue.sort((a, b) => compare(a.members[0].order, b.members[0].order));
      for (const {task, shape, members} of queue) {
        const setup = shape === previous ? 0 : minutes(change * setupScale);
        const quantity = members.length;
        const finish = minutes(start + setup + quantity * unit);
        const job = {station, task, start, setup, unit, finish, quantity, shape,
          orders: members.map(p => p.order), parts: members.map(p => p.part)};
        jobs.push(job);
        if (setup > 0) setups++;
        for (const {order, part} of members) {
          const kit = orders[order];
          kit.parts[part] = job;
          kit.ready = Math.max(kit.ready, finish); // Whole lot released at once.
        }
        start = finish;
        previous = shape;
      }
    }

    const stats = {first: 0, last: 0, setups, batches: jobs.length};
    const sequence = Object.keys(orders).sort((a, b) => orders[a].ready - orders[b].ready || compare(a, b));
    const free = {engrave: 0, assembly: 0};
    const stages = [['engrave', roles[5], 1], ['assembly', roles[6], assemblyTime]];
    for (const task of sequence) {
      const kit = orders[task];
      let available = kit.ready;
      for (const [step, station, unit] of stages) {
        const start = Math.max(available, free[step]);
        const finish = minutes(start + unit);
        kit[step] = {station, task, start, setup: 0, unit, finish, quantity: 1,
          shape: '', orders: [task], parts: []};
        jobs.push(kit[step]);
        free[step] = available = finish;
      }
      kit.finish = available;
      if (task === sequence[0]) stats.first = available;
      stats.last = available;
    }
    return {jobs, orders, stats};
  }

  function clock(elapsed) {
    const sec = Math.round(elapsed * 60);
    const two = n => String(n).padStart(2, '0');
    return two(8 + Math.floor(sec / 3600)) + ':' + two(Math.floor(sec / 60) % 60) +
      (sec % 60 ? ':' + two(sec % 60) : '');
  }

  function csv({jobs}) {
    const lines = ['station,task,start,setup_min,run_start,finish,unit_min,quantity,shape,orders,parts'];
    for (const j of jobs) {
      lines.push([j.station, j.task, clock(j.start), j.setup, clock(j.start + j.setup), clock(j.finish),
        j.unit, j.quantity, j.shape, j.orders.join(' '), j.parts.join(' ')].join(','));
    }
    return lines.join('\n') + '\n';
  }

  globalThis.Factory = Object.freeze({plan, clock, csv, roles, defaults});
})();
