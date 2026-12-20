"""Package the offline demo and the 80-job manufacturing order for download."""
import csv
from io import StringIO
import json
from pathlib import Path
import subprocess
from zipfile import ZipFile, ZIP_DEFLATED

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'samples'/'eighty'


def package():
    script="""
const report=require('./src/report');
const refine=require('./src/family-refine');
const {parts}=require('./samples/eighty/demo.json');
const {groups,groupSource}=refine.demoGroups(parts);
if(groupSource!=='geometry') throw Error('Expected automatic clustering');
const {order,rows,before,after}=refine.plan(parts,{},groups);
const plan=report.create(parts,order);
plan.families={source:groupSource,before,after,rows:rows.map(r=>({
  label:r.input[0].label,before:r.before,after:r.after,
  input:r.input.map(p=>p.id),order:r.order.map(p=>p.id)
}))};
plan.parts.forEach((p,i)=>{p.outputFile='ordered/'+String(i+1).padStart(3,'0')+'_'+p.source});
process.stdout.write(JSON.stringify({plan,sequence:report.toCSV(plan)}));
"""
    data=json.loads(subprocess.check_output(['node','-e',script],cwd=ROOT))
    seq=data['sequence']
    (OUT/'sequence.csv').write_bytes(seq.encode())
    parts=data['plan']['parts']
    assert len(parts)==len({p['source'] for p in parts})==80
    with ZipFile(OUT/'Ordered-STEP.zip','w',ZIP_DEFLATED,compresslevel=9) as bundle:
        bundle.writestr('sequence.csv',seq.encode())
        bundle.writestr('plan.json',json.dumps(data['plan'],indent=2).encode())
        for p in parts:
            bundle.write(OUT/'step'/p['source'],p['outputFile'])
    with ZipFile(OUT/'Ordered-STEP.zip') as bundle:
        assert bundle.testzip() is None
        for row in csv.DictReader(StringIO(bundle.read('sequence.csv').decode())):
            assert bundle.read(row['output_file'])==(OUT/'step'/row['source']).read_bytes()
    with ZipFile(ROOT/'demo.zip','w',ZIP_DEFLATED) as demo:
        for name in ('demo.html','planner.html'):
            demo.write(ROOT/name,name)
    print('Packaged both HTML files and verified 80 numbered STEP files.')


if __name__=='__main__':
    package()
