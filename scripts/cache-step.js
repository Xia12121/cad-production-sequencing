// Precompute the demo once from raw STEP. This only avoids the startup cost
// of reading the STEP files when the self-contained HTML is opened.
const fs = require('node:fs');
const path = require('node:path');
const {gzipSync} = require('node:zlib');
const Cad = require('../src/cad.js');
const PartImport = require('../src/importer.js');
const Planner = require('../src/optimizer.js');
const root = path.join(__dirname, '..');
async function cache() {
  const out = path.join(root,'samples', process.argv.includes('--eighty') ? 'eighty' : '');
  const dir = path.join(out,'step');
  const models = require(path.join(out,'batch.json')).map(part=>({
    id:part.id, path:part.id+'.step', label:part.family, variant:part.variant
  }));
  const occt = await require('../vendor/occt-import-js.js')();
  const parts = [], meshes = Object.create(null);
  for(const m of models) {
    const file = fs.readFileSync(path.join(dir,m.path));
    const pos = Cad.triangulate(occt,file);
    const part = PartImport.fromTriangles(pos,m.id);
    delete part.positions;
    part.signature = Planner.signature(pos);
    part.source = m.path;
    part.variant = m.variant;
    part.label = m.label; // Reference for naming and evaluation after geometry clustering.
    parts.push(part);
    meshes[m.id] = gzipSync(Buffer.from(pos.buffer),{level:9}).toString('base64');
  }
  fs.mkdirSync(out,{recursive:true});
  fs.writeFileSync(path.join(out,'meshes.json'),JSON.stringify(meshes));
  fs.writeFileSync(path.join(out,'demo.json'),JSON.stringify({evolve:false,parts}));
  const ordered=Planner.optimize(parts);
  console.log(out, ordered.map(p=>p.id).join(' '));
  console.log('before',Planner.summarize(parts),'after',Planner.summarize(ordered));
}
cache().catch(e=>{console.error(e);process.exitCode=1});
