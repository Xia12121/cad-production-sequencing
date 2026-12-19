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
  'Usage: node sequence.js <input> --out <new-folder> [--table <parts.csv>] [--settings <settings.json>] [--copy-step]',
  '',
  'Input: a folder containing STEP, STP or STL models, an EvolveCAD run folder,',
  '       or a CSV / JSON table of 2–300 parts. STL lengths are assumed to be mm.',
  '--table       Optional matching CSV or JSON table for a folder of models.',
  '--settings    JSON object with any of material, fixture, tools, geometry and rate.',
  '--copy-step   Copy input models into ordered/ with a three-digit sequence prefix.',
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

function copyModels(input, destination, ordered) {
  fs.mkdirSync(destination);
  ordered.forEach((part, i) => {
    const name = filename(i,part.id,part.source);
    fs.copyFileSync(path.join(input, part.source), path.join(destination, name), fs.constants.COPYFILE_EXCL);
  });
}

async function main() {
  const { positionals, values } = parseArgs({
    options: {
      out: { type: 'string' }, table: { type: 'string' }, settings: { type: 'string' },
      'copy-step': { type: 'boolean' }, help: { type: 'boolean', short: 'h' }
    },
    allowPositionals: true
  });
  if (values.help) return console.log(help);
  if (positionals.length !== 1 || !values.out) throw Error(help);
  const input = path.resolve(positionals[0]);
  const out = path.resolve(values.out);
  if (fs.lstatSync(out, { throwIfNoEntry: false })) throw Error('Output path already exists: ' + out);
  if (values['copy-step'] && !fs.lstatSync(input).isDirectory()) {
    throw Error('--copy-step requires a folder of models as input.');
  }

  const settings = readSettings(values.settings);
  const { parts, warnings, evolve } = await load(input, values.table);
  for (const warning of warnings) console.warn('Warning: ' + warning);
  const ordered = Planner.optimize(parts, settings);
  const Report = require('./src/report.js');
  const report = Report.create(parts, ordered, settings, warnings);
  if (values['copy-step']) report.parts.forEach((p,i)=>{
    p.outputFile='ordered/'+filename(i,p.id,p.source);
  });
  const csv = Report.toCSV(report);
  const json = JSON.stringify(report, null, 2) + '\n';

  // Reserve this run's output directory only after validation succeeds.
  fs.mkdirSync(path.dirname(out), { recursive: true });
  fs.mkdirSync(out);
  if (values['copy-step']) copyModels(input, path.join(out, 'ordered'), ordered);
  fs.writeFileSync(path.join(out, 'sequence.csv'), csv, { flag: 'wx' });
  fs.writeFileSync(path.join(out, 'plan.json'), json, { flag: 'wx' });

  const { original: before, selected: after } = report;
  console.log((evolve ? 'EvolveCAD: ' : '') + parts.length + ' jobs');
  if (!parts.some(p => p.material || p.fixture || p.tools?.length)) {
    console.log('Geometry only. Setup times and costs are model estimates.');
  }
  console.log('Estimated setup: ' + before.minutes.toFixed(2) + ' -> ' + after.minutes.toFixed(2) + ' min');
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
