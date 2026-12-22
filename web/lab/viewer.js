// Each STEP solid is a surface of revolution. The section is in millimeters.
// Colors and the distance between parts in the exploded view are illustrative.
globalThis.BottleStudio = (() => {
  const colors = {
    Body:   ['#236ae0', '#8dc6ff', '#104799', '#092864'],
    Lid:    ['#203854', '#597392', '#143153', '#081c38'],
    Seal:   ['#00bcb9', '#99ffed', '#008e90', '#08746e'],
    Neck:   ['#b6c9d9', '#ffffff', '#7994b6', '#43586e'],
    Sleeve: ['#198581', '#59cbc1', '#1b8e85', '#0f5756']
  };
  const travel = {Body:0, Sleeve:0, Neck:29, Seal:56, Lid:94};
  const initial = {roll:.255, pitch:.325};
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const tau = Math.PI * 2;

  // Separate strips preserve the flat end faces and narrow grooves of a solid.
  // A shared normal across a 90-degree turn would round off the cut edge.
  function solid(T, part) {
    const xyz = [], normals = [], uv = [], idx = [];
    const path = part.rz;
    const slices = 128;
    path.forEach(([r0,z0], i) => {
      const [r1,z1] = path[(i+1) % path.length];
      const dr = r1-r0, dz = z1-z0, len = Math.hypot(dr,dz);
      if (!len || (!r1 && !r0)) return;
      for (let j=0; j<=slices; ++j) {
        const a = tau*j/slices, c = Math.cos(a), s = Math.sin(a);
        const k = xyz.length/3;
        xyz.push(c*r0,z0,s*r0, c*r1,z1,s*r1);
        for (let h=0; h<2; ++h) {
          normals.push(c*dz/len, -dr/len, s*dz/len);
          uv.push(h*len,len);
        }
        if (j<slices) idx.push(k,k+1,k+2, k+2,k+1,k+3);
      }
    });
    const geo = new T.BufferGeometry();
    geo.setAttribute('position', new T.Float32BufferAttribute(xyz,3));
    geo.setAttribute('normal', new T.Float32BufferAttribute(normals,3));
    geo.setAttribute('uv', new T.Float32BufferAttribute(uv,2));
    geo.setIndex(idx);
    return geo;
  }

  // Studio lights in view space. Short highlights pick out the two edges of a
  // machined face without changing its dimensions or the raycast geometry.
  function paint(T, part) {
    const metal = {Neck:1, Body:.68, Lid:.44, Seal:.04, Sleeve:.12}[part.role];
    return new T.ShaderMaterial({
      side:T.DoubleSide,
      uniforms:{
        dye:{value:new T.Color(colors[part.role][0])}, steel:{value:metal},
        picked:{value:0}, span:{value:new T.Vector2(part.low, part.high)}
      },
      vertexShader:`
        varying vec3 vN;
        varying vec2 section;
        varying float height, innerWall;
        uniform vec2 span;
        void main() {
          vN = normalMatrix * normal;
          innerWall = 1.-step(0.,dot(position.xz,normal.xz));
          section = uv;
          height = (position.y-span.x)/(span.y-span.x);
          gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.);
        }`,
      fragmentShader:`
        uniform float steel, picked;
        uniform vec3 dye;
        varying vec3 vN;
        varying vec2 section;
        varying float height, innerWall;
        float light(float t, float decay){return exp(-decay*t*t);}
        void main() {
          vec3 N = normalize(vN);
          float x = N.x, y = N.y, z = abs(N.z);
          float wrap = light(y+.13,2.9);
          float strips = .69*light(x+.50,12.) + .21*light(x+.97,230.)
                       + .75*light(x-.90,67.) + .14*light(x+.11,75.);
          float diff = .36+.27*z+.29*y-.18*x+.35*light(x+.36,6.)-.17*light(x-.54,10.);
          float satin = (.41+.18*light(x-.06,15.)+wrap*strips-.26*light(x-.48,18.))*(.91+.43*y);
          float gloss = .14*strips + .21*light(x+.60,70.) + .33*light(x-.94,300.);
          float top = max(0.,y-.31)*.24;
          float edge = min(section.x,section.y-section.x);
          vec3 c = dye*max(.12,mix(diff,satin,steel));
          c += vec3(.87,.96,1.) * (gloss*wrap*(steel*.74+.06)+top*(.13+.46*steel));
          c += vec3(.39,.77,1.)*(.055+.13*steel)*light(edge,6.);
          c *= (.87+.16*height)*(1.+.21*picked);
          c *= 1.-.52*innerWall;
          if (!gl_FrontFacing) c *= .54;
          gl_FragColor = vec4(c,1.);
          #include <colorspace_fragment>
        }`
    });
  }

  function webgl() {
    const T = globalThis.THREE;
    if (!T) return null;
    const renderer = new T.WebGLRenderer({alpha:true,antialias:true});
    const scene = new T.Scene(), group = new T.Group();
    const camera = new T.OrthographicCamera(-1,1,1,-1,1,3000);
    camera.position.z = 1000;
    scene.add(group);
    const ray = new T.Raycaster();
    function clear() {
      for (const m of group.children) {
        m.geometry.dispose();
        m.material.dispose();
      }
      group.clear();
    }
    return {
      set(parts) {
        clear();
        for (const p of parts) {
          const mesh = new T.Mesh(solid(T,p),paint(T,p));
          mesh.name = p.part;
          group.add(mesh);
        }
      },
      draw(ctx, parts, f) {
        if (renderer.getContext().isContextLost()) return false;
        const {w,h,ratio,roll,pitch,scale,center,open,chosen} = f;
        const cw = Math.round(w*ratio), ch = Math.round(h*ratio);
        if (renderer.domElement.width !== cw || renderer.domElement.height !== ch) {
          renderer.setSize(cw,ch,false);
        }
        Object.assign(camera,{left:-w/2,right:w/2,top:h/2,bottom:-h/2});
        camera.updateProjectionMatrix();
        group.scale.setScalar(scale);
        group.rotation.set(pitch,0,-roll,'ZXY');
        group.children.forEach((m,i) => {
          m.position.y = open*travel[parts[i].role]-center;
          m.material.uniforms.picked.value = +(chosen === m.name);
        });
        renderer.render(scene,camera);
        ctx.drawImage(renderer.domElement, -w/2,-h/2,w,h);
        return true;
      },
      hit(x,y) {
        ray.setFromCamera({x,y},camera);
        return ray.intersectObjects(group.children,false)[0]?.object.name;
      },
      dispose() {clear(); renderer.dispose();}
    };
  }

  // A shaded section drawing keeps the same controls on non-WebGL devices.
  function schematic(ctx,parts,f) {
    const {scale,roll,pitch,center,open} = f;
    const tilt = Math.sin(pitch), cos = Math.cos(pitch);
    ctx.save();
    ctx.rotate(roll);
    ctx.scale(scale,scale);
    for (const p of parts) {
      const [base,shine,shade,dark] = colors[p.role];
      const y = z => (center-p.openOffset*open-z)*cos;
      const ellipse = (r,h,a=0,b=tau,reverse=false) =>
        ctx.ellipse(0,y(h),r,r*tilt,0,a,b,reverse);
      const upperRadius = Math.max(...p.rz.filter(([,h])=>h===p.high).map(([r])=>r));
      const inner = (p.role==='Lid') ? 0 : Math.min(...p.rz.filter(([,h])=>h===p.high).map(([r])=>r));
      const hollow = inner>0 && p.role!=='Sleeve';
      const palette = ctx.createLinearGradient(-p.radius,0,p.radius,0);
      [shade,base,shine,base,shade,dark,base,shade].forEach((color,i) =>
        palette.addColorStop([0,.085,.23,.43,.7,.82,.96,1][i],color));
      for (let j=0; j<p.rz.length; ++j) {
        const [r0,z0] = p.rz[j], [r1,z1] = p.rz[(j+1)%p.rz.length];
        if (z0>=z1) continue;
        ctx.beginPath(); ellipse(r0,z0,0,Math.PI);
        ellipse(r1,z1,Math.PI,0,true);
        ctx.closePath();
        ctx.fillStyle = palette;
        ctx.fill();
        if (r1<r0) {
          ctx.beginPath();
          ellipse(r0,z0,0,Math.PI);
          ellipse(r1,z1,Math.PI,tau);
          ctx.closePath();
          ctx.fillStyle = base;
          ctx.fill();
          ctx.fillStyle = 'rgba(255,255,255,.16)';
          ctx.fill();
        }
      }
      if (hollow) {
        ctx.fillStyle = dark;
        ctx.beginPath(); ellipse(inner,p.high);
        if (p.role!=='Body') {
          ctx.save();
          ctx.clip();
          ctx.beginPath();
          ellipse(inner,p.high);
          ctx.moveTo(inner,y(p.low));ellipse(inner,p.low);
          ctx.fill('evenodd');
          ctx.restore();
        } else ctx.fill();
      }
      if (p.role!=='Sleeve') {
        ctx.beginPath(); ellipse(upperRadius,p.high);
        if (hollow) {ctx.moveTo(inner,y(p.high));ellipse(inner,p.high);}
        ctx.fillStyle=p.role==='Neck'?shine:base;
        ctx.fill('evenodd');
        ctx.strokeStyle=shine;
        ctx.lineWidth=.55;
        ctx.stroke();
      }
    }
    ctx.restore();
  }

  function mount(container,onPick) {
    const canvas = document.createElement('canvas');
    const ctx = canvas.getContext('2d');
    Object.assign(canvas.style,{display:'block',width:'100%',height:'100%',touchAction:'none',cursor:'grab'});
    container.replaceChildren(canvas);
    let scene = null;
    try {scene = webgl();} catch (_) { /* use the section drawing */ }

    const f = {...initial, w:0,h:0,open:1,chosen:''};
    let parts=[], shownRows, drag, frame, animate, rendered, pin;
    const reduce = matchMedia('(prefers-reduced-motion: reduce)');
    const centered = (p) => (p.low+p.high)/2 + p.openOffset*f.open;
    function draw() {
      const {w,h,ratio,pitch,roll,open,chosen} = f;
      if (!w || !h || !parts.length) return;
      const sin=Math.sin(pitch),cos=Math.cos(pitch);
      const extent = Math.max(...parts.map(p => p.high+p.openOffset*open));
      const radius = Math.max(...parts.map(p=>p.radius));
      f.center = extent/2;
      const length = extent*cos + 2*radius*sin;
      f.scale = Math.min((h*.91)/(length*Math.cos(roll)+radius*Math.abs(Math.sin(roll))),
                         (w*.92)/(length*Math.abs(Math.sin(roll))+2*radius*Math.cos(roll)));
      const scale=f.scale;
      ctx.setTransform(ratio,0,0,ratio,ratio*w/2,ratio*h/2);
      ctx.clearRect(-w/2,-h/2,w,h);
      ctx.save();
      const bottom = f.center*cos*scale;
      ctx.translate(-bottom*Math.sin(roll),bottom*Math.cos(roll)+radius*sin*scale*.9);
      ctx.scale(radius*scale*1.94,radius*scale*.32);
      const shadow=ctx.createRadialGradient(0,0,0,0,0,1);
      shadow.addColorStop(0,'rgba(25,48,80,.23)');
      shadow.addColorStop(.55,'rgba(25,48,80,.075)');
      shadow.addColorStop(1,'rgba(25,48,80,0)');
      ctx.fillStyle=shadow;
      ctx.fillRect(-1,-1,2,2);
      ctx.restore();
      rendered=scene?.draw(ctx,parts,f);
      if (!rendered) schematic(ctx,parts,f);
      pin = null;
      const p = parts.find(p=>p.part===chosen);
      if (!p) return;
      const y=(f.center-centered(p))*scale*cos;
      const x=p.radius*scale+4;
      const sx=x*Math.cos(roll)-y*Math.sin(roll);
      const sy=y*Math.cos(roll)+x*Math.sin(roll);
      const right = Math.min(w/2-8,sx+26);
      if (right<=sx+3) return;
      ctx.beginPath();ctx.moveTo(sx,sy);ctx.lineTo(right,sy);
      if (open<.5 && p.role==='Seal') ctx.setLineDash([3,2]);
      ctx.strokeStyle='#2a68d6';ctx.lineWidth=1.4;ctx.stroke();
      ctx.setLineDash([]);
      ctx.beginPath();ctx.arc(right,sy,4.3,0,tau);ctx.fillStyle='#175cdf';ctx.fill();
      ctx.strokeStyle='#fff';ctx.lineWidth=1.8;ctx.stroke();
      pin={x:right,y:sy};
    }
    const observer = new ResizeObserver(() => {
      const w = container.clientWidth, h = container.clientHeight;
      if (!w || !h) return;
      const ratio=clamp(window.devicePixelRatio || 1,2,2.5);
      Object.assign(f,{w,h,ratio});
      canvas.width=Math.round(w*ratio);canvas.height=Math.round(h*ratio);
      draw();
    });
    observer.observe(container);

    function pick(ev) {
      const rect=canvas.getBoundingClientRect();
      const x=(ev.clientX-rect.left)/rect.width-.5, y=(ev.clientY-rect.top)/rect.height-.5;
      const X=x*f.w,Y=y*f.h;
      if (pin && Math.hypot(X-pin.x,Y-pin.y)<10) return f.chosen;
      const direct=rendered && scene.hit(2*x,-2*y);
      if (direct) return direct;
      const localX=(X*Math.cos(f.roll)+Y*Math.sin(f.roll))/f.scale;
      const localZ=f.center-(Y*Math.cos(f.roll)-X*Math.sin(f.roll))/f.scale/Math.cos(f.pitch);
      // A forgiving hit target for the 2 mm seal and other thin parts.
      return parts.filter(p=>Math.abs(localX)<=p.radius+5 && (f.open>.5 || !['Seal','Neck'].includes(p.role)))
        .map(p=>[p,Math.abs(localZ-centered(p))-(p.high-p.low)/2])
        .filter(([p,d])=>d<=Math.max(7,Math.sqrt(Math.max(0,p.radius**2-localX**2))*Math.tan(f.pitch)+2))
        .sort(([a],[b])=>b.rank-a.rank)[0]?.[0].part;
    }
    canvas.addEventListener('pointerdown',e => {
      if (!e.isPrimary || e.button!==0) return;
      canvas.setPointerCapture(e.pointerId);
      drag={id:e.pointerId,x:e.clientX,y:e.clientY,roll:f.roll,pitch:f.pitch,moved:false};
      canvas.style.cursor='grabbing';
    });
    canvas.addEventListener('pointermove',e => {
      if (!drag) {canvas.style.cursor=pick(e)?'pointer':'grab';return;}
      if (drag.id!==e.pointerId) return;
      const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
      if (!drag.moved && Math.hypot(dx,dy)<4) return;
      drag.moved=true;
      f.roll=clamp(drag.roll+dx*.008,-.97,.97);
      f.pitch=clamp(drag.pitch+dy*.007,.06,.99);
      draw();
    });
    canvas.addEventListener('pointerup',e => {
      if (drag?.id!==e.pointerId) return;
      const id=!drag.moved && pick(e);
      drag=null;canvas.style.cursor='grab';
      if (id) onPick?.(id);
    });
    canvas.addEventListener('lostpointercapture',()=>{drag=null;canvas.style.cursor='grab';});

    return {
      show(rows, selected, exploded=true) {
        f.chosen = selected;
        const target = +exploded;
        // One order can now have two measured body sections.
        if (shownRows!==rows) {
          shownRows=rows;
          cancelAnimationFrame(frame);
          parts=rows.map(p=>{
            const z=p.rz.map(v=>v[1]);
            return {...p,rank:Object.keys(travel).indexOf(p.role),openOffset:travel[p.role],
              low:Math.min(...z),high:Math.max(...z),radius:Math.max(...p.rz.map(v=>v[0]))};
          }).sort((a,b)=>a.rank-b.rank);
          scene?.set(parts);
          f.open=target;
          animate=target;
        }
        if (target===animate) {draw();return;}
        cancelAnimationFrame(frame);
        animate=target;
        const start=performance.now(),from=f.open;
        const tick=now=>{
          const p=reduce.matches?1:clamp((now-start)/440,0,1);
          f.open = from+(target-from)*p*p*(3-2*p);
          draw();
          if(p<1) frame=requestAnimationFrame(tick);
        };
        tick(start);
      },
      reset(){Object.assign(f,initial);draw();},
      destroy(){cancelAnimationFrame(frame);observer.disconnect();scene?.dispose();canvas.remove();}
    };
  }
  return {mount};
})();
