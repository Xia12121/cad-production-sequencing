// Unsupervised display groups for inputs without reference families.
// The sequence optimizer does not consume these assignments.
(function(root) {
  'use strict';
  const report=root.Report || require('./report.js');

  function silhouette(clusters, d) {
    let sum=0;
    for(const c of clusters) {
      if(c.length===1) continue;
      for(const i of c) {
        let inside=0, nearest=Infinity;
        for(const other of clusters) {
          let total=0;
          for(const j of other) total+=d[i][j];
          if(c===other) inside=total/(c.length-1);
          else nearest=Math.min(nearest,total/other.length);
        }
        sum+=(nearest-inside)/(Math.max(nearest,inside)||1);
      }
    }
    return sum/d.length;
  }
  function cluster(parts) {
    const n=parts.length;
    if(n<2) return n?[parts.slice()]:[];
    // In a common CAD coordinate system the size of the enclosing stock is
    // another cue for display grouping. Ignore permutations of the three axes.
    const dims=parts.map(p=>[...p.dimensions].sort((a,b)=>a-b));
    const d=parts.map(()=>new Float64Array(n));
    for(let i=0;i<n;i++) for(let j=0;j<i;j++) {
      let stock=0;
      for(let k=0;k<3;k++) {
        const a=dims[i][k], b=dims[j][k];
        stock+=Math.abs(a-b)/Math.max(a,b)/3;
      }
      const geometry=1-report.similarity(parts[i],parts[j]);
      d[i][j]=d[j][i]=(2*geometry+stock)/3;
    }
    const link=d.map(row=>row.slice());
    const sets=parts.map((_,i)=>[i]);
    let best=[parts.slice()], bestScore=0;
    for(let count=n;count>1;count--) {
      let delta=Infinity, a, b;
      for(let i=0;i<n;i++) if(sets[i]) {
        for(let j=i+1;j<n;j++) if(sets[j] && link[i][j]<delta) {
          a=i; b=j; delta=link[i][j];
        }
      }
      // Candidate cuts do not separate near-identical designs. Cap the
      // palette at eight distinct colors and give singleton groups score 0.
      if(count<=8 && delta>.10) {
        const cut=sets.filter(Boolean);
        const s=count===n?0:silhouette(cut,d);
        if(s>=bestScore) {
          bestScore=s;
          best=cut.map(group=>group.map(i=>parts[i]));
        }
      }
      const na=sets[a].length, nb=sets[b].length;
      for(let i=0;i<n;i++) if(sets[i]&&i!==a&&i!==b) {
        link[i][a]=link[a][i]=(na*link[i][a]+nb*link[i][b])/(na+nb);
      }
      sets[a].push(...sets[b]);
      sets[b]=null;
    }
    return best;
  }
  root.ShapeGroups={cluster};
  if(typeof module!=='undefined')module.exports=root.ShapeGroups;
})(globalThis);
