// Keep the family order fixed. A family's first and last jobs determine
// both of its external transitions, so internal setup alone is insufficient.
(function (root) {
  "use strict";
  const planner = root.Planner || require("./optimizer.js");

  // The film and the browser sample present the same five families. Compare
  // the unsupervised cut with known sample labels and report any fallback.
  // Imported jobs use plan() directly with their own partition and order.
  function demoGroups(parts) {
    const labels = ["Drawer pull", "Cup lid", "Phone stand", "Desk tray", "Bottle"];
    const clusters = (root.ShapeGroups || require("./groups.js")).cluster(parts);
    clusters.sort((a, b) => labels.indexOf(a[0].label) - labels.indexOf(b[0].label));
    if (clusters.length === labels.length &&
        clusters.every((group, i) => group.every(part => part.label === labels[i]))) {
      return { groups: clusters, groupSource: "geometry" };
    }
    const groups = labels.map(label => parts.filter(part => part.label === label));
    if (groups.some(group => !group.length) || groups.flat().length !== parts.length) {
      throw new RangeError("Expected the five labeled sample families");
    }
    return { groups, groupSource: "labels" };
  }

  function fileOrder(parts, groups) {
    if (!Array.isArray(parts) || !Array.isArray(groups)) {
      throw new TypeError("Expected arrays of parts and families");
    }
    const owner = new Map();
    const inputs = [];
    for (const group of groups) {
      if (!Array.isArray(group) || !group.length) throw new RangeError("Empty or invalid family");
      const input = [];
      for (const part of group) {
        if (!part || typeof part !== "object" || owner.has(part)) {
          throw new RangeError("Expected distinct part references in the families");
        }
        owner.set(part, input);
      }
      inputs.push(input);
    }
    for (const part of parts) {
      const input = owner.get(part);
      if (!input) throw new RangeError("Every part must appear in exactly one family");
      input.push(part);
      owner.delete(part);
    }
    if (owner.size) throw new RangeError("A family contains an unknown part");
    return inputs;
  }

  function alternatives(input, settings) {
    const n = input.length;
    if (n > 8) {
      // Multi-start nearest neighbor + 2-opt inside this family. Keep both
      // directions and the file order, excluding any internal regressions.
      const improved = planner.optimize(input, settings);
      const routes = [input, input.slice().reverse(), improved, improved.slice().reverse()].map(order => ({
        order, minutes: planner.summarize(order, settings).minutes
      }));
      return routes.filter(route => route.minutes <= routes[0].minutes);
    }
    // Evaluate n! permutations, retaining the cheapest per ordered pair of
    // endpoints. Seven jobs leave only 42 routes for the next stage.
    const costs = input.map(a => input.map(b => planner.transition(a, b, settings).minutes));
    const best = new Map();
    const path = [];
    function visit(used, minutes) {
      if (path.length === n) {
        const key = path[0] * n + path[n - 1];
        if (!best.has(key) || minutes < best.get(key).minutes) {
          best.set(key, { order: path.map(i => input[i]), minutes });
        }
        return;
      }
      for (let i = 0; i < n; i++) {
        if (used & (1 << i)) continue;
        const extra = path.length ? costs[path.at(-1)][i] : 0;
        path.push(i);
        visit(used | (1 << i), minutes + extra);
        path.pop();
      }
    }
    visit(0, 0);
    return best.values();
  }

  // Dynamic programming over consecutive families. Only the last job of a
  // completed prefix affects what follows. Keep one best prefix per last job.
  function connect(inputs, settings) {
    let frontier = new Map([[null, { minutes: 0 }]]);
    for (const input of inputs) {
      const arrivals = new Map(), next = new Map();
      for (const { order, minutes } of alternatives(input, settings)) {
        const first = order[0], last = order.at(-1);
        if (!arrivals.has(first)) {
          let best;
          for (const [prev, prefix] of frontier) {
            const cost = prefix.minutes + planner.transition(prev, first, settings).minutes;
            if (!best || cost < best.cost) best = { cost, prefix };
          }
          arrivals.set(first, best);
        }
        const { cost, prefix } = arrivals.get(first);
        const total = cost + minutes;
        if (!next.has(last) || total < next.get(last).minutes) {
          next.set(last, { minutes: total, order, prefix });
        }
      }
      frontier = next;
    }
    let winner;
    for (const path of frontier.values()) {
      if (!winner || path.minutes < winner.minutes) winner = path;
    }
    const orders = [];
    for (let path = winner; path.prefix; path = path.prefix) orders.push(path.order);
    return orders.reverse();
  }

  function plan(parts, settings, groups) {
    const inputs = fileOrder(parts, groups);
    const minutes = order => planner.summarize(order, settings).minutes;
    const grouped = inputs.flat();
    const before = minutes(grouped);
    if (!Number.isFinite(before)) throw new RangeError("Setup estimate overflow");
    const candidate = connect(inputs, settings);
    // Preserve file order on ties and guard against floating-point drift.
    const selected = minutes(candidate.flat()) < before ? candidate : inputs;
    const rows = inputs.map((input, i) => {
      const order = selected[i].slice();
      return { input, order, before: minutes(input), after: minutes(order) };
    });
    const order = selected.flat();
    return { grouped, order, before, after: minutes(order), rows };
  }

  root.FamilyRefine = Object.freeze({ plan, demoGroups });
  if (typeof module !== "undefined" && module.exports) module.exports = root.FamilyRefine;
})(globalThis);
