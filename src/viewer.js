// Small offline orthographic viewer. Rasterize triangle soup into a depth buffer,
// then shade visible pixels with studio lighting and local ambient occlusion.
// No WebGL support, network, CAD plug-in or external rendering service needed.
const Viewer = (() => {
  const initial = () => ({az: 0.61, el: 0.61, zoom: 1});
  const samples = Array.from({length: 32}, (_, i) => {
    const a = i * 2.399963;
    const r = ((i + 1) / 32) ** 1.7;
    return [r * Math.cos(a), r * Math.sin(a)];
  });
  function basis({az, el}) {
    const c = Math.cos(az), s = Math.sin(az), u = Math.cos(el), v = Math.sin(el);
    return [[c, s, 0], [-s*v, c*v, u], [s*u, -c*u, v]];
  }
  // A deliberately plain envelope is used for tables without mesh data.
  function box(dims) {
    const a = [];
    for (let i = 0; i < 3; i++) {
      for (const face of [0,1]) for (const v of [0,1,3,3,2,0]) {
        const p = [];
        p[i] = dims[i] * face;
        p[(i+1)%3] = dims[(i+1)%3] * (v & 1);
        p[(i+2)%3] = dims[(i+2)%3] * (v >> 1);
        a.push(...p);
      }
    }
    return new Float32Array(a);
  }
  function render(canvas, part, color, width, height, camera = initial(), fast = false, fill = .83) {
    const ctx = canvas.getContext('2d');
    const w = canvas.width = Math.round(width), h = canvas.height = Math.round(height);
    const pos = part.positions || box(part.dimensions);
    const [right, up, front] = basis(camera);
    const rgb = [1,3,5].map(i => parseInt(color.slice(i, i+2),16));
    // Fit the actual silhouette, including parts with axes far from the origin.
    const v = new Float32Array(pos.length);
    let x0=Infinity, x1=-Infinity, y0=Infinity, y1=-Infinity;
    const ox = pos[0], oy = pos[1], oz = pos[2];
    for (let i=0; i<pos.length; i+=3) {
      const a=pos[i]-ox, b=pos[i+1]-oy, c=pos[i+2]-oz;
      const x = v[i] = right[0]*a + right[1]*b;
      const y = v[i+1] = up[0]*a + up[1]*b + up[2]*c;
      v[i+2] = front[0]*a + front[1]*b + front[2]*c;
      x0=Math.min(x,x0); x1=Math.max(x,x1); y0=Math.min(y,y0); y1=Math.max(y,y1);
    }
    const scale = Math.min(w/(x1-x0),h/(y1-y0)) * fill * camera.zoom;
    const cx=(w-(x0+x1)*scale)*.5, cy=(h+(y0+y1)*scale)*.5;
    for (let i=0; i<v.length; i+=3) {
      v[i] = v[i] * scale + cx;
      v[i+1] = cy - v[i+1] * scale;
      v[i+2] *= scale;
    }
    const n=w*h, depth = new Float32Array(n).fill(-Infinity);
    const pixels=ctx.createImageData(w,h), rgba=pixels.data;
    function lightAt(nx,ny,nz) {
      // Diffuse key, cool fill and elongated softbox reflections.
      const light=.69 + .36*ny - .17*nx + .055*nz;
      const strip = (u,t) => Math.exp(-u*u*t);
      const shine = .16*strip(nx+.46,28)*strip(ny+.15,6)
                  + .38*strip(nx-.72,42)*strip(ny+.28,5)
                  + .24*strip(nx+.85,62)*strip(ny+.12,4)
                  + .23*strip(ny-.51,65)*strip(nx+.32,3)
                  + .11*Math.pow(1-nz,3) + .08*Math.max(ny,0);
      const r=rgb[0]*light+(255-rgb[0]*light)*shine;
      const g=rgb[1]*light+(255-rgb[1]*light)*shine;
      const b=rgb[2]*(light+.024)+(255-rgb[2]*light)*shine;
      return [r,g,b];
    }
    // Smooth the highlights across shallow bends while preserving sharp edges.
    // For large meshes and thumbnails use flat shading to limit the work.
    let smooth;
    if(!fast && w>250 && v.length<270000) {
      const vertices=new Map();
      smooth=[];
      for(let i=0;i<v.length;i+=9) {
        const ax=v[i+3]-v[i],ay=v[i+4]-v[i+1],az=v[i+5]-v[i+2];
        const bx=v[i+6]-v[i],by=v[i+7]-v[i+1],bz=v[i+8]-v[i+2];
        let x=ay*bz-az*by, y=ax*bz-az*bx, z=ax*by-ay*bx;
        const len=Math.sqrt(x*x+y*y+z*z)||1;
        x/=len;y/=len;z/=len;
        for(let j=i;j<i+9;j+=3) {
          const k=pos[j]+' '+pos[j+1]+' '+pos[j+2];
          if(!vertices.has(k))vertices.set(k,[]);
          const at=vertices.get(k);
          let group=at.find(n=>n.x*x+n.y*y+n.z*z>.955);
          if(!group) {
            group={x,y,z,indices:[],normals:[]};
            at.push(group);
          }
          if(!group.normals.some(n=>n[0]*x+n[1]*y+n[2]*z>.99999))group.normals.push([x,y,z]);
          group.indices.push(j);
        }
      }
      for(const groups of vertices.values()) for(const group of groups) {
        let x=0,y=0,z=0;
        for(const n of group.normals){x+=n[0];y+=n[1];z+=n[2]}
        const len=(Math.sqrt(x*x+y*y+z*z)||1)*(group.z<0?-1:1);
        const shade=lightAt(x/len,y/len,Math.abs(z/len));
        for(const index of group.indices)smooth[index]=shade;
      }
    }
    // Barycentric rasterization. Two-sided shading also accepts inconsistent STL winding.
    for (let i=0; i<v.length; i+=9) {
      const x=v[i], y=v[i+1], z=v[i+2];
      const ax=v[i+3]-x, ay=v[i+4]-y, az=v[i+5]-z;
      const bx=v[i+6]-x, by=v[i+7]-y, bz=v[i+8]-z;
      const det=ax*by-ay*bx;
      if (Math.abs(det)<1e-8) continue;
      const left = Math.max(0,Math.ceil(x+Math.min(0,ax,bx)));
      const right = Math.min(w-1,Math.floor(x+Math.max(0,ax,bx)));
      const top = Math.max(0,Math.ceil(y+Math.min(0,ay,by)));
      const bottom = Math.min(h-1,Math.floor(y+Math.max(0,ay,by)));
      const dx=(az*by-bz*ay)/det, dy=(bz*ax-az*bx)/det;
      const nz=1/Math.sqrt(1+dx*dx+dy*dy), nx=-dx*nz, ny=dy*nz;
      const [r,g,b]=smooth ? smooth[i] : lightAt(nx,ny,nz);
      let dr=0,dg=0,db=0,er=0,eg=0,eb=0;
      if(smooth) {
        const a=smooth[i+3], b2=smooth[i+6];
        dr=a[0]-r;dg=a[1]-g;db=a[2]-b;
        er=b2[0]-r;eg=b2[1]-g;eb=b2[2]-b;
      }
      for(let j=top;j<=bottom;j++) {
        const yy=j-y;
        for(let k=left;k<=right;k++) {
          const xx=k-x, u=(xx*by-yy*bx)/det, t=(yy*ax-xx*ay)/det;
          if (u < -1e-6 || t < -1e-6 || u+t>1.000001) continue;
          const idx=j*w+k, d=z+xx*dx+yy*dy;
          if (d<=depth[idx]) continue;
          depth[idx]=d;
          const pixel=idx*4;
          rgba[pixel]=r+dr*u+er*t; rgba[pixel+1]=g+dg*u+eg*t; rgba[pixel+2]=b+db*u+eb*t; rgba[pixel+3]=255;
        }
      }
    }
    if (!fast) {
      const radius = Math.min(w,h)*.1;
      const kernel = samples.map(([a,b]) => {
        const x=Math.round(radius*a), y=Math.round(radius*b);
        return [x,y,x+y*w,Math.sqrt(x*x+y*y)*1.2+.1];
      });
      for(let j=0; j<h; j++) for(let k=0; k<w; k++) {
        const idx=j*w+k, z=depth[idx];
        if (z===-Infinity) continue;
        let occlusion=0;
        for(let q=0;q<kernel.length;q++) {
          const d=kernel[q];
          if (k+d[0]<0 || k+d[0]>=w || j+d[1]<0 || j+d[1]>=h) continue;
          const delta=depth[idx+d[2]]-z;
          if(delta>0) occlusion+=delta/(d[3]+delta);
        }
        const ao=Math.min(1.04,1.09-occlusion*.037);
        const p=idx*4;
        rgba[p]*=ao; rgba[p+1]*=ao; rgba[p+2]*=ao;
      }
    }
    ctx.putImageData(pixels,0,0);
  }
  function axes(canvas, camera) {
    const [u,v,f] = basis(camera), ctx = canvas.getContext('2d');
    canvas.width = canvas.height = 160;
    ctx.scale(2,2);
    ctx.translate(40,40);
    ctx.lineCap='round'; ctx.lineWidth=1.8;
    ctx.textBaseline='middle'; ctx.textAlign='center';
    ctx.font='600 10px Inter, sans-serif';
    for (const i of [0,1,2].sort((a,b)=>f[a]-f[b])) {
      ctx.strokeStyle=ctx.fillStyle=['#e2645d','#21a480','#4277ee'][i];
      ctx.beginPath(); ctx.moveTo(0,0); ctx.lineTo(u[i]*23,-v[i]*23); ctx.stroke();
      ctx.fillText('XYZ'[i],u[i]*31,-v[i]*31);
    }
  }
  return {render, axes, initial};
})();
