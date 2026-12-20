// Single-machine sequencing. Every edge is one changeover, in minutes.
// The first job has no predecessor and the final job has no return trip.
(function (root) {
  "use strict";

  const defaults = Object.freeze({ material: 10, fixture: 8, tools: 5, geometry: 6, rate: 90 });

  function parameters(settings) {
    const result = {};
    for (const key of Object.keys(defaults)) {
      const value = settings?.[key] ?? defaults[key];
      if (!Number.isFinite(value) || value < 0) {
        throw new RangeError(key + " must be a finite non-negative number");
      }
      result[key] = value;
    }
    return result;
  }

  // A signature has four rotation-invariant moments followed by a distribution
  // on 17 equally spaced points (16 intervals) from 0 to 2 RMS radii.
  const INTERVALS = 16;
  const unit = x => Math.max(0, Math.min(x, 1));

  function addMoment(tensor, x, y, z, w) {
    tensor[0] += w * x*x;
    tensor[1] += w * y*y;
    tensor[2] += w * z*z;
    tensor[3] += w * x*y;
    tensor[4] += w * x*z;
    tensor[5] += w * y*z;
  }

  // Two coefficients of the characteristic polynomial after scaling the
  // tensor to trace 1. Both reach 1 for an isotropic distribution.
  function invariants(tensor) {
    const trace = tensor[0] + tensor[1] + tensor[2];
    const [x, y, z, xy, xz, yz] = tensor.map(v => v / trace);
    return [
      unit(3 * (x*y + y*z + x*z - xy*xy - xz*xz - yz*yz)),
      unit(27 * (x*y*z + 2*xy*xz*yz - x*yz*yz - y*xz*xz - z*xy*xy))
    ];
  }

  // Pure triangle-soup descriptor. All integrals use surface area, so splitting
  // a flat face, reversing its winding, or reordering triangles has no effect.
  function signature(p) {
    if (!p || !p.length || p.length % 9) return [];
    const areas = new Float64Array(p.length / 9);
    const offsets = new Float64Array(areas.length);
    const normals = [0, 0, 0, 0, 0, 0], positions = [0, 0, 0, 0, 0, 0];
    let total = 0, cx = 0, cy = 0, cz = 0;
    let nx, ny, nz;
    function normal(i) {
      const ux = p[i+3]-p[i], uy = p[i+4]-p[i+1], uz = p[i+5]-p[i+2];
      const vx = p[i+6]-p[i], vy = p[i+7]-p[i+1], vz = p[i+8]-p[i+2];
      nx = uy*vz - uz*vy;
      ny = uz*vx - ux*vz;
      nz = ux*vy - uy*vx;
    }
    for (let i = 0; i < p.length; i += 9) {
      normal(i);
      const w = Math.sqrt(nx*nx + ny*ny + nz*nz); // twice the area
      if (w === 0) continue;
      areas[i/9] = w;
      total += w;
      addMoment(normals, nx, ny, nz, 1 / w);
      cx += w * (p[i] + p[i+3] + p[i+6]) / 3;
      cy += w * (p[i+1] + p[i+4] + p[i+7]) / 3;
      cz += w * (p[i+2] + p[i+5] + p[i+8]) / 3;
    }
    if (!(total > 0) || !Number.isFinite(total)) return [];
    cx /= total;
    cy /= total;
    cz /= total;
    for (let i = 0; i < p.length; i += 9) {
      const w = areas[i/9];
      if (!w) continue;
      normal(i);
      offsets[i/9] = Math.abs(nx*(p[i]-cx) + ny*(p[i+1]-cy) + nz*(p[i+2]-cz)) / w;
      // The three edge midpoints integrate quadratic moments exactly.
      for (let j = 0; j < 9; j += 3) {
        const u = i + j, v = i + (j + 3) % 9;
        addMoment(positions, (p[u] + p[v]) / 2 - cx, (p[u+1] + p[v+1]) / 2 - cy,
          (p[u+2] + p[v+2]) / 2 - cz, w / 3);
      }
    }
    const radius = Math.sqrt((positions[0] + positions[1] + positions[2]) / total);
    if (!(radius > 0) || !Number.isFinite(radius)) return [];
    const hist = Array(INTERVALS + 1).fill(0);
    for (let i = 0; i < areas.length; i++) {
      // Interpolate between bins for stability under small changes in shape.
      const x = INTERVALS * unit(offsets[i] / (2 * radius));
      const k = Math.min(INTERVALS - 1, Math.floor(x));
      hist[k] += areas[i] * (1 - (x - k)) / total;
      hist[k + 1] += areas[i] * (x - k) / total;
    }
    return [...invariants(positions), ...invariants(normals), ...hist];
  }

  function shapeDistance(a, b) {
    let moments = 0, variation = 0, transport = 0, cumulative = 0;
    for (let i = 0; i < 4; i++) moments += Math.abs(a[i] - b[i]);
    for (let i = 4; i < a.length; i++) {
      variation += Math.abs(a[i] - b[i]);
      cumulative += a[i] - b[i];
      transport += Math.abs(cumulative);
    }
    // 50% mean moment difference, 25% total variation, 25% normalized
    // 1D earth mover's distance. Each component is bounded by one.
    return unit(0.5 * moments / 4 + 0.25 * variation / 2 + 0.25 * transport / INTERVALS);
  }

  // Prepare once per part. Axis permutations should not change the shape score.
  function prepare(part) {
    const label = value => typeof value === "string" ? value.trim() : "";
    const positive = value => Number.isFinite(value) && value > 0;
    const p = {
      family: label(part.family), material: label(part.material), fixture: label(part.fixture),
      tools: new Set(Array.isArray(part.tools) ? part.tools.map(label).filter(Boolean) : []),
      holes: Number.isFinite(part.holes) && part.holes >= 0 ? part.holes : null
    };
    const s = part.signature;
    if (Array.isArray(s) && s.length === 5 + INTERVALS && s.every(Number.isFinite)) {
      p.signature = s;
      if (positive(part.area)) {
        p.scale = Math.sqrt(part.area);
        if (positive(part.volume)) p.compactness = part.volume / part.area ** 1.5;
      }
    }
    const d = part.dimensions;
    if (Array.isArray(d) && d.length === 3 && d.every(positive)) {
      p.size = [...d].sort((a, b) => a - b);
      const [x, y, z] = p.size;
      if (positive(part.volume)) p.fill = part.volume / (x * y * z);
      if (positive(part.area)) p.surface = part.area / (2 * (x*y + x*z + y*z));
    }
    return p;
  }

  const relative = (a, b) => a === b ? 0 : Math.abs(a - b) / Math.max(a, b);
  const changed = (a, b) => a && b && a !== b ? 1 : 0;

  // Weighted mean over features known on both jobs. A mesh alone can be scored
  // without inferring its family, material, tooling, or manufacturing process.
  function geometry(a, b) {
    let sum = 0, weight = 0;
    if (a.family && b.family) {
      sum += 30 * changed(a.family, b.family);
      weight += 30;
    }
    if (a.signature && b.signature) {
      // Mesh pairs use orientation-independent size and compactness in place
      // of axis-aligned bounding boxes. Registration is unnecessary.
      sum += 60 * shapeDistance(a.signature, b.signature);
      weight += 60;
      if (a.scale && b.scale) {
        sum += 25 * relative(a.scale, b.scale);
        weight += 25;
      }
      if (a.compactness && b.compactness) {
        sum += 15 * relative(a.compactness, b.compactness);
        weight += 15;
      }
    } else {
      if (a.size && b.size) {
        for (let i = 0; i < 3; i++) sum += (35 / 3) * relative(a.size[i], b.size[i]);
        weight += 35;
      }
      if (a.fill != null && b.fill != null) {
        sum += 15 * relative(a.fill, b.fill);
        weight += 15;
      }
      if (a.surface != null && b.surface != null) {
        sum += 10 * relative(a.surface, b.surface);
        weight += 10;
      }
    }
    if (a.holes != null && b.holes != null) {
      sum += 10 * relative(a.holes, b.holes);
      weight += 10;
    }
    return weight ? sum / weight : 0;
  }

  // An empty tool list represents missing metadata. Otherwise use Jaccard distance.
  function tooling(a, b) {
    if (!a.size || !b.size) return 0;
    let shared = 0;
    for (const tool of a) if (b.has(tool)) shared++;
    return 1 - shared / (a.size + b.size - shared);
  }

  function edge(a, b, weights) {
    if (!a || !b) return { minutes: 0, material: 0, fixture: 0, tools: 0, geometry: 0 };
    const material = changed(a.material, b.material) * weights.material;
    const fixture = changed(a.fixture, b.fixture) * weights.fixture;
    const tools = tooling(a.tools, b.tools) * weights.tools;
    const shape = geometry(a, b) * weights.geometry;
    return { minutes: material + fixture + tools + shape, material, fixture, tools, geometry: shape };
  }

  function transition(a, b, settings) {
    return edge(a && prepare(a), b && prepare(b), parameters(settings));
  }

  function summarize(parts, settings) {
    const weights = parameters(settings);
    const total = {
      minutes: 0, cost: 0, material: 0, fixture: 0, tools: 0, geometry: 0,
      materialChanges: 0, fixtureChanges: 0, toolChanges: 0, familyChanges: 0
    };
    let prev;
    for (const part of parts) {
      const next = prepare(part);
      if (prev) {
        const e = edge(prev, next, weights);
        for (const key of ["minutes", "material", "fixture", "tools", "geometry"]) total[key] += e[key];
        // Count physical changes even if the corresponding time weight is zero.
        total.materialChanges += changed(prev.material, next.material);
        total.fixtureChanges += changed(prev.fixture, next.fixture);
        total.toolChanges += Number(tooling(prev.tools, next.tools) > 0);
        total.familyChanges += changed(prev.family, next.family);
      }
      prev = next;
    }
    total.cost = total.minutes * weights.rate / 60;
    return total;
  }

  const EPS = 1e-9;

  function nearest(matrix, start) {
    const n = matrix.length - 1;
    const used = new Uint8Array(n);
    const path = [start];
    used[start] = 1;
    while (path.length < n) {
      const row = matrix[path[path.length - 1]];
      let best = -1;
      for (let j = 0; j < n; j++) {
        if (!used[j] && (best === -1 || row[j] < row[best] - EPS)) best = j;
      }
      used[best] = 1;
      path.push(best);
    }
    return path;
  }

  // Symmetric costs leave interior edges unchanged on reversal. A zero-cost
  // sentinel at index n lets a reversal move either endpoint of this open path.
  function improve(path, matrix, limit = 2 * path.length, canonical = true) {
    const n = path.length;
    for (let pass = 0; pass < limit; pass++) {
      let gain = 0, lo, hi;
      for (let i = n - 2; i >= 0; i--) {
        const left = matrix[i ? path[i - 1] : n];
        const first = path[i];
        for (let j = i + 1; j < n; j++) {
          const last = path[j], right = j + 1 < n ? path[j + 1] : n;
          const saved = left[first] + matrix[last][right] - left[last] - matrix[first][right];
          if (saved > gain + EPS) {
            gain = saved;
            lo = i;
            hi = j;
          }
        }
      }
      if (!gain) break;
      while (lo < hi) {
        const swap = path[lo];
        path[lo++] = path[hi];
        path[hi--] = swap;
      }
    }
    if (canonical && path[0] > path[n - 1]) path.reverse();
    return path;
  }

  function earlier(a, b) {
    for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return a[i] < b[i];
    return false;
  }

  function costMatrix(parts, weights) {
    const n = parts.length;
    const prepared = parts.map(prepare);
    const matrix = Array.from({ length: n + 1 }, () => new Float64Array(n + 1));
    for (let i = 0; i < n; i++) {
      for (let j = i + 1; j < n; j++) {
        matrix[i][j] = matrix[j][i] = edge(prepared[i], prepared[j], weights).minutes;
      }
    }
    return matrix;
  }

  // A single unrefined seed for comparing against the full search.
  function nearestFirst(parts, settings) {
    if (!parts.length) return [];
    return nearest(costMatrix(parts, parameters(settings)), 0).map(i => parts[i]);
  }

  function length(path, matrix) {
    let sum = 0;
    for (let i = 1; i < path.length; i++) sum += matrix[path[i - 1]][path[i]];
    return sum;
  }

  // Try every starting job for typical batches. Limit work on larger imports.
  function startCount(n) {
    if (n < 3) return 0;
    return Math.min(n, Math.max(12, Math.floor(80 * (80 / n) ** 2)));
  }

  function greedySeed(matrix, i, starts) {
    const n = matrix.length - 1;
    return nearest(matrix, Math.round(i * (n - 1) / (starts - 1)));
  }

  // Finish every candidate in place. Keep the input in the comparison so
  // that an already optimized order cannot get worse.
  function finish(input, candidates, matrix, remaining) {
    let best = input;
    let score = length(best, matrix);
    for (const path of candidates) {
      const candidate = improve(path, matrix, remaining);
      const cost = length(candidate, matrix);
      if (cost < score - EPS || (Math.abs(cost - score) <= EPS && earlier(candidate, best))) {
        best = candidate;
        score = cost;
      }
    }
    return best;
  }

  // Multi-start nearest neighbor + best-improvement 2-opt.
  function optimize(parts, settings) {
    const weights = parameters(settings);
    const n = parts.length;
    if (n < 3) return parts.slice();
    const matrix = costMatrix(parts, weights);
    const input = parts.map((_, i) => i);
    if (length(input, matrix) === 0) return parts.slice();
    const starts = startCount(n);
    const candidates = [input.slice()];
    for (let i = 0; i < starts; i++) candidates.push(greedySeed(matrix, i, starts));
    return finish(input, candidates, matrix, 2 * n).map(i => parts[i]);
  }

  // Or-opt: move a contiguous block to a different gap, in either orientation.
  // Only three edges change. The zero-cost sentinel handles both open ends.
  // Score the O(n²) moves without copying a path for every possible insertion.
  function relocate(path, matrix, size) {
    const n = path.length;
    let gain = 0, from, to, reverse;
    for (let i = 0; i + size <= n; i++) {
      const a = path[i - 1] ?? n, b = path[i], c = path[i + size - 1], d = path[i + size] ?? n;
      const removed = matrix[a][b] + matrix[c][d] - matrix[a][d];
      for (let j = 0; j <= n; j++) {
        if (j >= i && j <= i + size) continue;
        const l = path[j - 1] ?? n, r = path[j] ?? n;
        const forward = matrix[l][b] + matrix[c][r];
        const backward = matrix[l][c] + matrix[b][r];
        const saved = removed + matrix[l][r] - Math.min(forward, backward);
        if (saved > gain + EPS) {
          gain = saved;
          from = i;
          to = j;
          reverse = backward < forward;
        }
      }
    }
    if (!gain) return;
    const block = path.splice(from, size);
    path.splice(to > from ? to - size : to, 0, ...(reverse ? block.reverse() : block));
    improve(path, matrix);
  }

  // Each entry is the best complete order found through that round. Compute
  // stages on a shared population, keeping snapshots separate from working paths.
  function refine(parts, settings, rounds = 6) {
    if (!Number.isInteger(rounds) || rounds < 1 || rounds > 12) {
      throw new RangeError("rounds must be an integer from 1 to 12");
    }
    const matrix = costMatrix(parts, parameters(settings));
    const n = parts.length, starts = startCount(n);
    const input = parts.map((_, i) => i);
    const candidates = [input.slice()];
    let best = input, minutes = length(input, matrix);
    const trace = [];
    function record(method) {
      trace.push({ round: trace.length, order: best.map(i => parts[i]), minutes, method });
    }
    function consider(path) {
      const cost = length(path, matrix);
      if (cost < minutes - EPS) {
        best = path.slice();
        minutes = cost;
      }
    }
    record("File order");
    for (let round = 1; round <= rounds; round++) {
      if (round <= 2) {
        if (n >= 3 && minutes > 0) {
          const count = round === 1 ? 1 : starts;
          for (let i = round - 1; i < count; i++) {
            const seed = greedySeed(matrix, i, starts);
            candidates.push(seed);
            consider(seed);
          }
        }
        record(round === 1 ? "Nearest neighbor" : "Multi-start search");
      } else if (round <= 4) {
        for (const path of candidates) consider(improve(path, matrix, 1, false));
        record("2-opt pass " + (round - 2));
      } else if (round === 5) {
        // Two passes have already run. Canonicalize ties exactly as optimize().
        const winner = finish(input, candidates, matrix, 2 * n - 2);
        const cost = length(winner, matrix);
        if (cost <= minutes + EPS) {
          best = winner.slice();
          // Canonical reversal sums the same edges in the opposite order.
          // Keep a round-off difference from looking like a regression.
          minutes = Math.min(cost, minutes);
        }
        record("Complete 2-opt");
      } else {
        const size = round - 5;
        for (const path of candidates) {
          relocate(path, matrix, size);
          consider(path);
        }
        record(size < n ? "Test " + size + "-job moves" : "No larger blocks");
      }
    }
    return trace;
  }

  root.Planner = Object.freeze({ defaults, optimize, refine, transition, summarize, signature, nearestFirst });
  if (typeof module !== "undefined" && module.exports) module.exports = root.Planner;
})(globalThis);
