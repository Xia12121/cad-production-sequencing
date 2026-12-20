#!/usr/bin/env node
'use strict';

// Use the same import, scoring and report code as the offline browser demo.
const fs = require('node:fs');
const path = require('node:path');
const { parseArgs } = require('node:util');
const Cad = require('./src/cad.js');
const PartImport = require('./src/importer.js');
const Planner = require('./src/optimizer.js');
const { filename } = require('./src/zip.js');

const help = [
  'Usage: node sequence.js <input> --out <new-folder> [options]',
  '',
  'Input: a folder containing STEP, STP or STL models, an EvolveCAD run folder,',
  '       or a CSV / JSON table of 2–300 parts. STL lengths are assumed to be mm.',
  '--families    Group one batch, then refine the order inside each family.',
  '              Uses a complete family column if supplied, otherwise geometry.',
  '              Cannot be combined with --rounds, --batches or --next.',
  '--family-order ID,ID,...  With --families, give one part ID per family in the',
  '              desired family order. Defaults to first appearance in the input.',
  '--rounds N    Search 1–12 rounds per batch, starting with nearest neighbor.',
  '              Round 5 completes the original search. Later rounds try moving blocks.',
  '--batches N   Produce the same input 1–12 times, including the setup between batches.',
  '--next INPUT  Add another folder or table in production order, up to 12 batches total.',
  '              Repeat --next for more batches. Do not combine with --batches.',
  '              Multi-batch plans default to 6 rounds. --rounds alone plans one batch.',
  '--table       Optional matching CSV or JSON table. Supply one per model folder in order.',
  '--settings    JSON object with any of material, fixture, tools, geometry and rate.',
  '--copy-step   Copy each occurrence into ordered/ with a unique sequence prefix.',
  '--out         Write plan.json and sequence.csv to a new folder. Existing folders are refused.'
].join('\n');

function readText(file) {
  if (!fs.lstatSync(file).isFile()) throw Error('Expected a regular file: ' + file);
  return fs.readFileSync(file, 'utf8');
}

function listEntries(root, dir = '') {
  const files = [];
  for (const item of fs.readdirSync(path.join(root, dir), { withFileTypes: true })) {
    if (item.name.startsWith('.')) continue;
    const rel = path.posix.join(dir, item.name);
    // Only traverse actual directories. Symlinks and special files are skipped.
    if (item.isDirectory()) files.push(...listEntries(root, rel));
    else if (item.isFile() && /\.(stp|step|stl)$|^(result|check)\.json$/i.test(item.name)) {
      const abs = path.join(root, rel);
      files.push({ path: rel, abs, text: async () => readText(abs) });
    }
  }
  return files;
}

async function load(input, tablePath) {
  const info = fs.lstatSync(input);
  if (info.isFile()) {
    if (tablePath) throw Error('--table requires a folder of models as input.');
    if (!/\.(csv|json)$/i.test(input)) throw Error('Pass a folder of models or a CSV / JSON table.');
    return { parts: PartImport.parseTable(readText(input)), warnings: [], evolve: false };
  }
  if (!info.isDirectory()) throw Error('Expected a directory or regular file: ' + input);
  const rows = tablePath ? PartImport.parseTable(readText(tablePath)) : null;
  const entries = listEntries(input);
  const natural = new Intl.Collator('en', { numeric: true, sensitivity: 'base' });
  entries.sort((a, b) => natural.compare(a.path, b.path) || (a.path < b.path ? -1 : a.path > b.path ? 1 : 0));
  const { models, warnings, evolve } = await require('./src/batch.js').select(entries);
  if (models.length < 2 || models.length > 300) {
    throw Error((warnings[0] ? warnings[0] + ' ' : '') + 'Provide a folder with 2 to 300 eligible models.');
  }

  // Tessellate one job at a time. Only the compact descriptors enter the optimizer.
  let occt;
  const parts = [];
  for (const { id, entry } of models) {
    try {
      const data = fs.readFileSync(entry.abs);
      let part;
      if (/\.stl$/i.test(entry.path)) part = PartImport.parseSTL(data, id);
      else {
        occt ??= await require('./vendor/occt-import-js.js')();
        part = PartImport.fromTriangles(Cad.triangulate(occt, data), id);
      }
      part.source = entry.path;
      part.signature = Planner.signature(part.positions);
      delete part.positions;
      parts.push(part);
    } catch (err) {
      throw Error('Cannot process ' + entry.path + ': ' + (err.message || err));
    }
  }
  return { parts: Cad.merge(rows, parts), warnings, evolve };
}

function readSettings(file) {
  const values = file ? JSON.parse(readText(file)) : {};
  if (!values || typeof values !== 'object' || Array.isArray(values)) {
    throw Error('Settings must be a JSON object.');
  }
  for (const [key, value] of Object.entries(values)) {
    if (!Object.hasOwn(Planner.defaults, key)) throw Error('Unknown setting: ' + key);
    if (!Number.isFinite(value) || value < 0) throw Error(key + ' must be a finite non-negative number.');
  }
  return { ...Planner.defaults, ...values };
}

function count(value, option, fallback) {
  if (value === undefined) return fallback;
  if (!/^\d+$/.test(value) || Number(value) < 1 || Number(value) > 12) {
    throw Error(option + ' must be an integer from 1 to 12.');
  }
  return Number(value);
}

function familyPlan(parts, settings, familyOrder) {
  const explicit = parts.some(part => part.family);
  let groups;
  if (explicit) {
    const byFamily = new Map();
    for (const part of parts) {
      if (!part.family) throw Error('Supply a family for every part or omit all family values.');
      if (!byFamily.has(part.family)) byFamily.set(part.family, []);
      byFamily.get(part.family).push(part);
    }
    groups = [...byFamily.values()];
  } else {
    groups = require('./src/groups.js').cluster(parts);
  }

  // A representative selects a whole family, never a required starting job.
  const byId = new Map();
  for (const group of groups) for (const part of group) byId.set(part.id, group);
  if (familyOrder === undefined) {
    groups = [...new Set(parts.map(part => byId.get(part.id)))];
  } else {
    const ids = familyOrder.split(',').map(id => id.trim());
    if (ids.length !== groups.length || ids.some(id => !id)) {
      throw Error('--family-order requires one part ID for each of ' + groups.length + ' families.');
    }
    groups = ids.map(id => {
      if (!byId.has(id)) throw Error('Unknown part ID in --family-order: ' + id);
      return byId.get(id);
    });
    if (new Set(groups).size !== groups.length) throw Error('--family-order repeats a family.');
  }

  const result = require('./src/family-refine.js').plan(parts, settings, groups);
  const ids = order => order.map(part => part.id);
  const rows = result.rows.map(({ input, order, before, after }, i) => ({
    label: explicit ? input[0].family : 'Group ' + (i + 1),
    input: ids(input), order: ids(order), before, after
  }));
  const withinBefore = rows.reduce((sum, row) => sum + row.before, 0);
  const withinAfter = rows.reduce((sum, row) => sum + row.after, 0);
  const joins = key => result.rows.slice(1).reduce((sum, row, i) =>
    sum + Planner.transition(result.rows[i][key].at(-1), row[key][0], settings).minutes, 0);
  const families = {
    groupSource: explicit ? 'table' : 'geometry',
    grouped: ids(result.grouped), order: ids(result.order),
    before: result.before, after: result.after, withinBefore, withinAfter,
    boundaryBefore: joins('input'), boundaryAfter: joins('order'), rows
  };
  return { order: result.order, families };
}

function prepareCopies(inputs, ordered, jobs) {
  return ordered.map((part, i) => {
    // Reserve enough prefix bytes for the last job so lexical order still
    // follows the machine sequence when a run exceeds 999 occurrences.
    const template = filename(ordered.length - 1, part.id, part.source);
    const name = template.replace(/^\d+/, prefix => String(i + 1).padStart(prefix.length, '0'));
    jobs[i].outputFile = 'ordered/' + name;
    // Different batches may contain unrelated files with identical names.
    const input = inputs.length === 1 ? inputs[0] : inputs[jobs[i].batch - 1];
    return path.join(input, part.source);
  });
}

async function main() {
  const { positionals, values } = parseArgs({
    options: {
      out: { type: 'string' }, table: { type: 'string', multiple: true }, settings: { type: 'string' },
      families: { type: 'boolean' }, 'family-order': { type: 'string' },
      rounds: { type: 'string' }, batches: { type: 'string' }, next: { type: 'string', multiple: true },
      'copy-step': { type: 'boolean' }, help: { type: 'boolean', short: 'h' }
    },
    allowPositionals: true
  });
  if (values.help) return console.log(help);
  if (positionals.length !== 1 || !values.out) throw Error(help);
  const next = values.next || [];
  if (next.length && values.batches !== undefined) throw Error('--next and --batches are mutually exclusive.');
  if (next.some(input => !input.trim())) throw Error('--next requires a folder or input table.');
  if (next.length > 11) throw Error('Provide at most 12 batches including the first input.');
  const rounds = count(values.rounds, '--rounds', 6);
  const batches = count(values.batches, '--batches', 1);
  const multi = values.rounds !== undefined || values.batches !== undefined || next.length > 0;
  if (values.families && multi) throw Error('--families cannot be combined with --rounds, --batches or --next.');
  if (values['family-order'] !== undefined && !values.families) throw Error('--family-order requires --families.');
  const inputs = [positionals[0], ...next].map(input => path.resolve(input));
  const out = path.resolve(values.out);
  if (fs.lstatSync(out, { throwIfNoEntry: false })) throw Error('Output path already exists: ' + out);
  const folders = inputs.map(input => fs.lstatSync(input).isDirectory());
  if (values['copy-step'] && !folders.every(Boolean)) {
    throw Error('--copy-step requires a folder of models for every batch.');
  }
  const tables = values.table || [];
  if (tables.length && !folders.some(Boolean)) throw Error('--table requires a folder of models as input.');
  if (multi && tables.length && tables.length !== folders.filter(Boolean).length) {
    throw Error('Supply one --table per model folder in input order or omit --table.');
  }

  const settings = readSettings(values.settings);
  const loaded = [];
  for (const [index, input] of inputs.entries()) {
    const table = folders[index] && (multi ? tables.shift() : tables.at(-1));
    loaded.push(await load(input, table));
  }
  const { parts } = loaded[0];
  const warnings = loaded.flatMap(({ warnings }, i) =>
    inputs.length === 1 ? warnings : warnings.map(text => 'Batch ' + (i + 1) + ': ' + text));
  for (const warning of warnings) console.warn('Warning: ' + warning);
  let ordered, report, before, after, toCSV;
  if (multi) {
    const Runs = require('./src/runs.js');
    const result = next.length
      ? Runs.planBatches(loaded.map(batch => batch.parts), settings, rounds)
      : Runs.plan(parts, settings, rounds, batches);
    before = result.baseline;
    after = result.best;
    ordered = after.order;
    report = result.report;
    report.warnings = warnings;
    toCSV = Runs.toCSV;
  } else {
    const Report = require('./src/report.js');
    const family = values.families && familyPlan(parts, settings, values['family-order']);
    ordered = family ? family.order : Planner.optimize(parts, settings);
    report = Report.create(parts, ordered, settings, warnings);
    before = report.original;
    after = report.selected;
    if (family) {
      report.families = family.families;
      const labels = new Map();
      for (const row of family.families.rows) for (const id of row.order) labels.set(id, row.label);
      for (const part of report.parts) part.displayGroup = labels.get(part.id);
      if (after.minutes > before.minutes + 1e-9) {
        const message = 'The fixed family order costs more setup time than the input order.';
        warnings.push(message);
        console.warn('Warning: ' + message);
      }
    }
    toCSV = Report.toCSV;
  }
  const sources = values['copy-step'] && prepareCopies(inputs, ordered, report.parts);
  const csv = toCSV(report);
  const json = JSON.stringify(report, null, 2) + '\n';

  // Reserve this run's output directory only after validation succeeds.
  fs.mkdirSync(path.dirname(out), { recursive: true });
  fs.mkdirSync(out);
  if (sources) {
    fs.mkdirSync(path.join(out, 'ordered'));
    sources.forEach((source, i) => {
      fs.copyFileSync(source, path.join(out, report.parts[i].outputFile), fs.constants.COPYFILE_EXCL);
    });
  }
  fs.writeFileSync(path.join(out, 'sequence.csv'), csv, { flag: 'wx' });
  fs.writeFileSync(path.join(out, 'plan.json'), json, { flag: 'wx' });

  console.log((loaded.some(batch => batch.evolve) ? 'EvolveCAD: ' : '') + ordered.length + ' jobs');
  if (multi) {
    console.log('Production batches: ' + report.batches + ' · Search rounds per batch: ' + rounds);
    report.traces.forEach((trace, i) => {
      const name = report.traces.length === 1 ? 'Per batch' : 'Batch ' + (i + 1);
      console.log(name + ' (file order through round ' + rounds + ', min): ' +
        trace.map(row => row.minutes.toFixed(2)).join(' -> '));
    });
    console.log('Within batches: ' + after.withinMinutes.toFixed(2) + ' min · Between batches: ' +
      after.boundaryMinutes.toFixed(2) + ' min');
  }
  if (report.families) {
    const f = report.families;
    console.log('Families: ' + f.rows.length + ' · Source: ' + f.groupSource);
    console.log('Grouped -> refined within families: ' + f.withinBefore.toFixed(2) + ' -> ' +
      f.withinAfter.toFixed(2) + ' min · Joins: ' + f.boundaryBefore.toFixed(2) + ' -> ' +
      f.boundaryAfter.toFixed(2) + ' min');
  }
  if (!ordered.some(p => p.family || p.material || p.fixture || p.tools?.length)) {
    console.log('Geometry only. Setup times and costs are model estimates.');
  }
  const stages = report.families ? ' (input -> grouped -> refined)' : '';
  const times = report.families ? [before.minutes, report.families.before, after.minutes] : [before.minutes, after.minutes];
  console.log('Estimated setup' + stages + ': ' + times.map(value => value.toFixed(2)).join(' -> ') + ' min');
  console.log('Estimated cost: $' + before.cost.toFixed(2) + ' -> $' + after.cost.toFixed(2));
  console.log('Output: ' + out);
}

module.exports = { load };
if (require.main === module) {
  main().catch(err => {
    console.error(err.message || err);
    process.exitCode = 1;
  });
}
