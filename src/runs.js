// A search round tries another ordering. A production batch makes another set
// of parts. Only the latter adds physical jobs to the output sequence.
(function (root) {
  'use strict';
  const planner = root.Planner || require('./optimizer.js');

  function checkCount(value, name) {
    if (!Number.isInteger(value) || value < 1 || value > 12) {
      throw new RangeError(name + ' must be an integer from 1 to 12.');
    }
  }

  function alternatives(trace) {
    // Equal scores prefer the latest round and then the forward direction.
    // Symmetry means reversal preserves the cost of every internal edge.
    const routes = [];
    for (let i = trace.length - 1; i >= 0; i--) {
      const { round, method, order, minutes } = trace[i];
      routes.push({ round, method, order, minutes, direction: 'Forward' });
      routes.push({ round, method, order: order.slice().reverse(), minutes, direction: 'Reverse' });
    }
    return routes;
  }

  // Solve the chain backwards. For each route, cache the best possible suffix
  // including the changeover from this route's last part to the next first.
  // Keeping earlier candidates lets a slightly costlier local path win when
  // its endpoints save more on the boundaries. Batch order remains fixed.
  function connect(options, settings) {
    const next = [];
    let suffix = options.at(-1).map(route => route.minutes);
    for (let b = options.length - 2; b >= 0; b--) {
      next[b] = [];
      suffix = options[b].map((route, i) => {
        let best = Infinity;
        for (let j = 0; j < options[b + 1].length; j++) {
          const join = planner.transition(route.order.at(-1), options[b + 1][j].order[0], settings);
          const total = join.minutes + suffix[j];
          if (total < best) {
            best = total;
            next[b][i] = j;
          }
        }
        return route.minutes + best;
      });
    }
    let index = suffix.indexOf(Math.min(...suffix));
    return options.map((routes, b) => {
      const route = routes[index];
      if (b < next.length) index = next[b][index];
      return route;
    });
  }

  function schedule(routes, settings, rows) {
    const order = [];
    let minutes = 0, withinMinutes = 0, boundaryMinutes = 0, familyChanges = 0;
    let prev, prevFamily;
    const blocks = routes.map((route, b) => {
      const { round, method, direction } = route;
      let join = 0, inside = 0;
      for (const [p, part] of route.order.entries()) {
        const boundary = b > 0 && p === 0;
        const setup = planner.transition(prev, part, settings).minutes;
        if (boundary) join = setup;
        else inside += setup;
        minutes += setup;
        const family = part.label || part.family;
        if (!family) familyChanges = null;
        if (familyChanges !== null && prev && family !== prevFamily) familyChanges++;
        order.push(part);
        if (rows) {
          rows.push({
            sequence: order.length, batch: b + 1, position: p + 1, id: part.id,
            occurrence: 'B' + String(b + 1).padStart(2, '0') + '-' + String(p + 1).padStart(3, '0'),
            previousId: prev?.id ?? null, previousOccurrence: rows.at(-1)?.occurrence ?? null,
            round, method, direction, boundary,
            setupMinutes: setup, setupCostUSD: setup * settings.rate / 60,
            cumulativeSetupMinutes: minutes, cumulativeCostUSD: minutes * settings.rate / 60
          });
        }
        prev = part;
        prevFamily = family;
      }
      withinMinutes += inside;
      boundaryMinutes += join;
      return {
        index: b + 1, round, method, direction, order: route.order.slice(),
        firstId: route.order[0].id, lastId: route.order.at(-1).id,
        minutes: inside, boundaryMinutes: join, cumulativeMinutes: minutes
      };
    });
    const cost = minutes * settings.rate / 60;
    if (!Number.isFinite(minutes) || !Number.isFinite(cost)) throw new RangeError('Setup estimate overflow.');
    return { minutes, cost, familyChanges, withinMinutes, boundaryMinutes, order, blocks };
  }

  function rollup({ order, blocks, ...totals }) {
    return { ...totals, jobs: order.length, blocks: blocks.map(({ order, ...block }) =>
      ({ ...block, jobs: order.length })) };
  }

  function csvCell(value) {
    let text = String(value ?? '');
    if (/^\s*[=+@\-]/.test(text) || /^[\t\r\n]/.test(text)) text = "'" + text;
    return /[,;"\r\n]/.test(text) ? '"' + text.replace(/"/g, '""') + '"' : text;
  }

  function toCSV(report) {
    const heading = 'sequence,batch,position,id,occurrence,previous_id,previous_occurrence,' +
      'rounds,selected_round,method,direction,boundary,setup_min,setup_cost_usd,' +
      'cumulative_setup_min,cumulative_cost_usd,output_file';
    const rows = report.parts.map(p => [
      p.sequence, p.batch, p.position, p.id, p.occurrence, p.previousId, p.previousOccurrence,
      report.rounds, p.round, p.method, p.direction, p.boundary,
      p.setupMinutes.toFixed(6), p.setupCostUSD.toFixed(6),
      p.cumulativeSetupMinutes.toFixed(6), p.cumulativeCostUSD.toFixed(6), p.outputFile
    ].map(csvCell).join(','));
    return [heading, ...rows, ''].join('\r\n');
  }

  function planBatches(inputs, preferences, rounds = 6) {
    checkCount(rounds, 'Rounds');
    if (!Array.isArray(inputs)) throw new TypeError('Expected an array of batches.');
    checkCount(inputs.length, 'Batches');
    const settings = {};
    for (const [key, value] of Object.entries(planner.defaults)) {
      const selected = preferences?.[key] ?? value;
      if (!Number.isFinite(selected) || selected < 0) throw new RangeError('Invalid setting: ' + key);
      settings[key] = selected;
    }

    // Repeated batches share the same input array. Refine and serialize its
    // trace once, without copying any source files or triangle buffers.
    const cache = new Map();
    const traces = [];
    const batches = Array.from(inputs, parts => {
      if (!Array.isArray(parts) || !parts.length) throw new RangeError('Each batch needs at least one part.');
      if (!cache.has(parts)) {
        for (const part of parts) {
          if (!(typeof part?.id === 'string' && part.id.trim()) && !Number.isFinite(part?.id)) {
            throw new TypeError('Each part needs an ID.');
          }
        }
        const trace = planner.refine(parts, settings, rounds);
        const routes = alternatives(trace);
        cache.set(parts, { trace, routes, traceIndex: traces.length });
        traces.push(trace.map(({ round, method, minutes, order }) => ({
          round, method, minutes, order: order.map(p => p.id)
        })));
      }
      return cache.get(parts);
    });
    const baseline = schedule(batches.map(b => b.routes.at(-2)), settings);
    const repeat = schedule(batches.map(b => b.routes[0]), settings);
    const rows = [];
    const best = schedule(connect(batches.map(b => b.routes), settings), settings, rows);
    const report = {
      basis: 'One machine, fixed batch order. Estimated changeovers include each batch boundary once. No first setup or final return.',
      settings, rounds, batches: batches.length,
      trace: traces[0], traces, batchTraceIndices: batches.map(b => b.traceIndex),
      baseline: rollup(baseline), repeat: rollup(repeat), best: rollup(best), parts: rows
    };
    return { rounds, batches: batches.length, trace: batches[0].trace, baseline, repeat, best, report, csv: toCSV(report) };
  }

  function plan(parts, settings, rounds = 6, batches = 3) {
    checkCount(batches, 'Batches');
    return planBatches(Array(batches).fill(parts), settings, rounds);
  }

  root.Runs = Object.freeze({ plan, planBatches, toCSV });
  if (typeof module !== 'undefined' && module.exports) module.exports = root.Runs;
})(globalThis);
