const test=require('node:test');
const assert=require('node:assert/strict');
const {cluster}=require('../src/groups');
const demo=require('../samples/demo.json').parts;
test('Display clusters recover five design groups with no family or name fields',()=>{
  const parts=demo.map(({dimensions,signature,volume,area})=>({dimensions,signature,volume,area}));
  const groups=cluster(parts);
  assert.equal(groups.length,5);
  assert.equal(new Set(groups.flat()).size,35);
  for(const group of groups) {
    assert.equal(group.length,7);
    const reference=group.map(p=>demo[parts.indexOf(p)].label);
    assert.equal(new Set(reference).size,1);
  }
});
test('Identical designs, empty, single, and widely separated products',()=>{
  const a={dimensions:[90,80,20]}, b={dimensions:[80,20,90]}, c={dimensions:[640,840,180]};
  assert.deepEqual(cluster([]),[]);
  assert.deepEqual(cluster([a]),[[a]]);
  assert.deepEqual(cluster([a,b]),[[a,b]]);
  assert.deepEqual(cluster([a,c]),[[a],[c]]);
  assert.deepEqual(cluster([a,b,c]),[[a,b],[c]]);
});
