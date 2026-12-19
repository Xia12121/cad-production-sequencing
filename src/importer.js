// Offline input adapters. All lengths are in mm and all tool lists are sets.
(function (root) {
  'use strict';

  const MAX_FACES = 1_000_000;
  const decimal = /^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$/;
  const columns = ['id', 'family', 'x', 'y', 'z', 'volume', 'area', 'holes', 'material', 'fixture', 'tools'];

  function label(value, name) {
    if (value == null) return '';
    if (typeof value !== 'string' && !Number.isSafeInteger(value)) {
      throw new Error(name + ' must be text or an integer.');
    }
    const s = String(value).trim();
    if (s.length > 255 || /[\x00-\x1f\x7f<>\u202a-\u202e\u2066-\u2069]/.test(s)) {
      throw new Error(name + ' contains invalid characters or exceeds 255 characters.');
    }
    return s;
  }

  function measurement(value, name, required = false, count = false) {
    if (typeof value === 'string') value = value.trim();
    if (!required && (value == null || value === '')) return null;
    const n = typeof value === 'string' && decimal.test(value) ? Number(value) : value;
    if (!Number.isFinite(n) || (count ? n < 0 || !Number.isSafeInteger(n) : n <= 0)) {
      throw new Error(name + ' must be a ' + (count ? 'nonnegative integer.' : 'positive number.'));
    }
    return n;
  }

  function normalize(row, index) {
    const where = 'Part ' + (index + 1);
    if (!row || typeof row !== 'object' || Array.isArray(row)) {
      throw new Error(where + ' must be an object.');
    }
    const id = label(row.id, where + ' ID');
    if (!id) throw new Error(where + ' is missing an ID.');
    const dims = row.dimensions ?? [row.x, row.y, row.z];
    if (!Array.isArray(dims) || dims.length !== 3) {
      throw new Error(id + ' needs three dimensions in mm.');
    }
    const dimensions = dims.map((v, i) => measurement(v, id + ' dimension ' + 'XYZ'[i], true));
    if (Math.max(...dimensions) > 1e9 || Math.min(...dimensions) < 1e-9) {
      throw new Error(id + ' has implausible dimensions. Check the units (mm).');
    }
    let tools = row.tools ?? [];
    if (typeof tools === 'string') tools = tools.split('|');
    if (!Array.isArray(tools)) throw new Error(id + ' needs a list of tools.');
    tools = tools.map(t => label(t, id + ' tool')).filter(Boolean);
    if (tools.some(t => t.includes('|'))) throw new Error(id + ' has a tool name containing "|".');
    return {
      id, dimensions,
      family: label(row.family, id + ' family'),
      volume: measurement(row.volume, id + ' volume'),
      area: measurement(row.area, id + ' surface area'),
      holes: measurement(row.holes, id + ' hole count', false, true),
      material: label(row.material, id + ' material'),
      fixture: label(row.fixture, id + ' fixture'),
      tools: [...new Set(tools)]
    };
  }

  function parseCSV(text) {
    let header, row = [], cell = '', quoted = false, closed = false;
    const rows = [];
    for (let i = 0; i <= text.length; i++) {
      const c = i === text.length ? '\n' : text[i];
      if (quoted) {
        if (c !== '"') cell += c;
        else if (text[i + 1] === '"') { cell += '"'; i++; }
        else { quoted = false; closed = true; }
      } else if (c === ',' || c === '\r' || c === '\n') {
        row.push(cell.trim());
        cell = '';
        closed = false;
        if (c === ',') continue;
        if (row.length === 1 && !row[0]) { row = []; continue; }
        if (!header) {
          header = row.map(key => key.toLowerCase());
          if (new Set(header).size !== header.length || header.includes('')) {
            throw new Error('CSV column names must be unique and nonempty.');
          }
          if (!['id', 'x', 'y', 'z'].every(key => header.includes(key))) {
            throw new Error('CSV must include id, x, y and z columns.');
          }
        } else {
          if (row.length !== header.length) {
            throw new Error('CSV row ' + (rows.length + 2) + ' has the wrong number of columns.');
          }
          rows.push(Object.fromEntries(header.map((key, j) => [key, row[j]])));
          if (rows.length > 300) throw new Error('Import up to 300 parts at a time.');
        }
        row = [];
      } else if (c === '"' && !closed && !cell.trim()) quoted = true;
      else if (c === '"' || (closed && !/\s/.test(c))) throw new Error('Invalid quoting in CSV.');
      else cell += c;
    }
    if (quoted) throw new Error('Unclosed quote in CSV.');
    return rows;
  }

  function parseTable(text) {
    if (typeof text !== 'string' || !text.trim()) throw new Error('The input table is empty.');
    text = text.trim();
    let rows;
    if (text[0] === '[' || text[0] === '{') {
      let data;
      try { data = JSON.parse(text); }
      catch { throw new Error('Invalid JSON. Check the field names, quotes and commas.'); }
      rows = Array.isArray(data) ? data : data.parts;
    } else rows = parseCSV(text);
    if (!Array.isArray(rows) || rows.length < 2 || rows.length > 300) {
      throw new Error('Provide an array or table with 2 to 300 parts.');
    }
    const seen = new Set();
    return rows.map((row, i) => {
      const part = normalize(row, i);
      if (seen.has(part.id)) throw new Error('Duplicate part ID: ' + part.id);
      seen.add(part.id);
      return part;
    });
  }

  function csvCell(value) {
    let s = String(value ?? '');
    if (/^\s*[=+@\-]/.test(s)) s = "'" + s; // Prevent formula evaluation in spreadsheet apps.
    return /[,"\r\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
  }

  function toCSV(parts) {
    const lines = parts.map(p => [
      p.id, p.family, ...p.dimensions, p.volume, p.area, p.holes, p.material, p.fixture,
      (p.tools || []).join('|')
    ].map(csvCell).join(','));
    return [columns.join(','), ...lines].join('\r\n') + '\r\n';
  }

  // A signed volume is meaningful only for a closed, coherently wound surface.
  // Match geometric edges, not array indices, since each STL face repeats its vertices.
  function closedSurface(p, min, span) {
    const vertices = new Map(), edges = new Map();
    const scale = 1e7 / span, stride = p.length / 3;
    function vertex(i) {
      const x = Math.round((p[i] - min[0]) * scale);
      const y = Math.round((p[i + 1] - min[1]) * scale);
      const z = Math.round((p[i + 2] - min[2]) * scale);
      const key = x + ',' + y + ',' + z;
      if (!vertices.has(key)) vertices.set(key, vertices.size);
      return vertices.get(key);
    }
    let open = 0;
    function edge(a, b) {
      const key = Math.min(a, b) * stride + Math.max(a, b);
      const sign = a < b ? 1 : -1;
      const prior = edges.get(key);
      if (prior === undefined) { open++; edges.set(key, sign); }
      else if (prior === -sign) { open--; edges.set(key, 0); }
      else return false;
      return true;
    }
    for (let i = 0; i < p.length; i += 9) {
      const a = vertex(i), b = vertex(i + 3), c = vertex(i + 6);
      if (a === b || b === c || c === a) continue; // Ignore collapsed seam triangles.
      if (!edge(a, b) || !edge(b, c) || !edge(c, a)) return false;
    }
    return open === 0 && edges.size > 0;
  }

  function fromTriangles(positions, id) {
    if (!positions || !positions.length || positions.length % 9 !== 0) {
      throw new Error('Expected complete triangles with three XYZ vertices each.');
    }
    if (positions.length > 9 * MAX_FACES) throw new Error('Limit each model to 1 million triangles.');
    const p = positions instanceof Float32Array ? positions : new Float32Array(positions);
    const min = [Infinity, Infinity, Infinity], max = [-Infinity, -Infinity, -Infinity];
    let twiceArea = 0, sixVolume = 0;
    for (let i = 0; i < p.length; i += 9) {
      for (let j = 0; j < 9; j++) {
        const x = p[i + j], axis = j % 3;
        if (!Number.isFinite(x)) throw new Error('Mesh coordinates must be finite numbers.');
        min[axis] = Math.min(min[axis], x);
        max[axis] = Math.max(max[axis], x);
      }
      const ax = p[i], ay = p[i + 1], az = p[i + 2];
      const ux = p[i + 3] - ax, uy = p[i + 4] - ay, uz = p[i + 5] - az;
      const vx = p[i + 6] - ax, vy = p[i + 7] - ay, vz = p[i + 8] - az;
      const nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
      twiceArea += Math.hypot(nx, ny, nz);
      // Use the first vertex as the reference point to limit cancellation far from the origin.
      sixVolume += nx * (ax - p[0]) + ny * (ay - p[1]) + nz * (az - p[2]);
    }
    const dimensions = max.map((v, axis) => v - min[axis]);
    const part = normalize({id, dimensions, area: twiceArea / 2}, 0);
    const volume = Math.abs(sixVolume) / 6;
    const box = dimensions[0] * dimensions[1] * dimensions[2];
    if (volume > 0 && volume <= box * (1 + 1e-6) && closedSurface(p, min, Math.max(...dimensions))) {
      part.volume = volume;
    }
    part.positions = p;
    return part;
  }

  function asciiTriangles(text) {
    const tokens = /\S+/g;
    const next = () => tokens.exec(text)?.[0].toLowerCase();
    function check(ok) { if (!ok) throw new Error('Malformed ASCII STL. Check the facet and vertex records.'); }
    function skipName() {
      while (tokens.lastIndex < text.length && !/[\r\n]/.test(text[tokens.lastIndex])) tokens.lastIndex++;
    }
    function coord() {
      const s = next();
      check(decimal.test(s) && Number.isFinite(Number(s)));
      return Number(s);
    }
    const count = (text.match(/\bfacet\b/gi) || []).length;
    if (count > MAX_FACES) throw new Error('Limit each model to 1 million triangles.');
    const out = new Float32Array(count * 9);
    let k = 0, token = next();
    while (token === 'solid') {
      skipName();
      token = next();
      while (token === 'facet') {
        token = next();
        if (token === 'normal') { coord(); coord(); coord(); token = next(); }
        check(token === 'outer' && next() === 'loop');
        for (let v = 0; v < 3; v++) {
          check(next() === 'vertex');
          out[k++] = coord(); out[k++] = coord(); out[k++] = coord();
        }
        check(next() === 'endloop' && next() === 'endfacet');
        token = next();
      }
      check(token === 'endsolid');
      skipName();
      token = next();
    }
    check(!token && k > 0);
    return out.subarray(0, k);
  }

  function parseSTL(buffer, id) {
    const data = ArrayBuffer.isView(buffer)
      ? new DataView(buffer.buffer, buffer.byteOffset, buffer.byteLength)
      : new DataView(buffer);
    const count = data.byteLength >= 84 ? data.getUint32(80, true) : 0;
    // Some binary exporters also begin the header with "solid".
    if (count && data.byteLength === 84 + 50 * count) {
      if (count > MAX_FACES) throw new Error('Limit each model to 1 million triangles.');
      const out = new Float32Array(count * 9);
      for (let i = 0; i < count; i++) {
        const offset = 84 + i * 50 + 12; // Omit the stored normal.
        for (let j = 0; j < 9; j++) out[i * 9 + j] = data.getFloat32(offset + j * 4, true);
      }
      return fromTriangles(out, id);
    }
    const decoder = new TextDecoder();
    const head = new Uint8Array(data.buffer, data.byteOffset, Math.min(256, data.byteLength));
    if (!/^\s*solid\b/i.test(decoder.decode(head)) || head.includes(0)) {
      throw new Error('Invalid or truncated STL file.');
    }
    return fromTriangles(asciiTriangles(decoder.decode(data)), id);
  }

  const api = { parseTable, parseSTL, fromTriangles, toCSV };
  root.PartImport = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
})(globalThis);
