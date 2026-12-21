// Parametric visual approximation. All reported sizes come from the STEP run.
// One offscreen renderer serves all views, including the isolated component tiles.
const BottleView = (() => {
  const T = THREE, TAU = Math.PI * 2;
  const models = new Map(), frames = new Map();
  const camera = new T.OrthographicCamera(-1,1,1,-1,.1,2000);
  const scene = new T.Scene();
  let renderer;
  try {
    renderer = new T.WebGLRenderer({alpha:true, antialias:true, preserveDrawingBuffer:true});
    renderer.setClearColor(0,0);
  } catch (_) {
    // A vector schematic remains usable on machines with WebGL disabled.
  }
  const colors = {
    A:['#c6d2d9','#17494b','#46b9a6','#113335'],
    B:['#383d46','#2c3139','#b9c2c9','#171a1e'],
    C:['#4f86c9','#1f3452','#7eb5f5','#10253f'],
    D:['#ffce56','#fa7142','#ffdc74','#af4221'],
    E:['#f1ecde','#275a48','#e5dbb6','#17392f']
  };
  // Studio softboxes and a broad hemispherical fill in view space.
  function paint(color, metal=0, gloss=.2, shade=1) {
    return new T.ShaderMaterial({
      uniforms:{base:{value:new T.Color(color)},metal:{value:metal},gloss:{value:gloss},shade:{value:shade}},
      side:T.DoubleSide,
      vertexShader:`varying vec3 N;
        void main(){ N=normalize(normalMatrix*normal); gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }`,
      fragmentShader:`varying vec3 N;
        uniform vec3 base;
        uniform float metal,gloss,shade;
        float soft(float x,float sharp){return exp(-x*x*sharp);}
        void main(){
          vec3 n=normalize(N); if(n.z < 0.) n=-n;
          float x=n.x, y=n.y, z=n.z;
          float side=soft(y+.11, 3.5);
          float fill=.46+.34*z+.31*y-.19*x;
          fill+=.26*soft(x+.48,4.)-.15*soft(x-.56,12.);
          float bands=side*(.58*soft(x+.56,15.)+.24*soft(x+.94,130.)+.84*soft(x-.89,85.)+.15*soft(x+.1,30.));
          float satin=(.33+.21*soft(x-.04,10.)+bands-.19*soft(x-.49,18.))*(.9+.55*y);
          float diff=mix(max(.17,fill),max(.12,satin),metal);
          float spec=gloss*(bands*.48+.35*soft(y-.7,64.)*soft(x+.34,6.)+.38*pow(1.-z,5.));
          vec3 lit=base*diff+vec3(.94,.98,1.)*spec+vec3(.009,.012,.016)*(1.-z);
          gl_FragColor=vec4(lit*shade,1.);
          #include <colorspace_fragment>
        }`
    });
  }
  function mesh(parent, geometry, material, x=0,y=0,z=0){
    const item = new T.Mesh(geometry,material);
    item.position.set(x,y,z); parent.add(item); return item;
  }
  function lathe(p, path, m){
    return mesh(p,new T.LatheGeometry(path.map(([r,h])=>new T.Vector2(r,h)),112),m);
  }
  function drum(p,r,a,b,m,t=.3,inside=0) {
    t = Math.min(t,(b-a)/2,(r-inside)/2);
    const path=[[inside,a],[r-t,a]];
    for(let i=1;i<=5;i++)path.push([r-t+t*Math.sin(i*TAU/20),a+t-t*Math.cos(i*TAU/20)]);
    path.push([r,b-t]);
    for(let i=1;i<=5;i++)path.push([r-t+t*Math.cos(i*TAU/20),b-t+t*Math.sin(i*TAU/20)]);
    path.push([inside,b],[inside,a]);
    return lathe(p,path,m);
  }
  function rounded(p,w,h,d,x,y,z,m,r=1){
    const s=new T.Shape(), a=w/2-r,b=d/2-r;
    s.moveTo(-a,-b-r);s.lineTo(a,-b-r);s.quadraticCurveTo(a+r,-b-r,a+r,-b);
    s.lineTo(a+r,b);s.quadraticCurveTo(a+r,b+r,a,b+r);s.lineTo(-a,b+r);
    s.quadraticCurveTo(-a-r,b+r,-a-r,b);s.lineTo(-a-r,-b);s.quadraticCurveTo(-a-r,-b-r,-a,-b-r);
    const bevel=Math.min(1,h*.2,r*.35);
    const g=new T.ExtrudeGeometry(s,{depth:h-bevel*2,bevelSegments:4,bevelThickness:bevel,bevelSize:bevel,curveSegments:6});
    g.center(); g.rotateX(-Math.PI/2);
    return mesh(p,g,m,x,y,z);
  }
  function ribs(p, count, r, a, b, width, m) {
    const g=new T.CylinderGeometry(width,width,b-a,10);
    const rows=new T.InstancedMesh(g,m,count);
    // Instancing requires an explicit instanceMatrix in a custom vertex shader.
    rows.material=m.clone();
    rows.material.vertexShader=m.vertexShader.replace('vec4(position,1.)','instanceMatrix*vec4(position,1.)');
    for(let i=0;i<count;i++){
      const u=i*TAU/count;
      rows.setMatrixAt(i,new T.Matrix4().makeTranslation(Math.cos(u)*r,(a+b)/2,Math.sin(u)*r));
    }
    p.add(rows);
  }
  function artwork(parent,v,r) {
    const c=document.createElement('canvas'); c.width=1536;c.height=1024;
    const a=c.getContext('2d');
    const circle=(x,y,s,color)=>{a.fillStyle=color;a.beginPath();a.arc(x,y,s,0,TAU);a.fill()};
    if (v.finish==='graphic') {
      circle(775,455,148,'#fff1ad');circle(775,455,125,'#ff743d');
      for(let i=0;i<13;i++){
        const t=Math.PI*(1+i/12);
        circle(775+183*Math.cos(t),455+183*Math.sin(t),9,'#fff6cb');
      }
      for(const [i,col] of ['#ffefd1','#58c2b6','#1b8485','#11566b'].entries()){
        a.fillStyle=col; a.beginPath();a.moveTo(0,1024);
        for(let x=0;x<=1536;x++){
          const y=535+101*i+68*Math.sin(4*TAU*x/1536+i*2.15)+29*Math.cos(2*TAU*x/1536+i);
          a.lineTo(x,y);
        }
        a.lineTo(1536,1024);a.fill();
      }
      for(const [x,y] of [[640,340],[680,316],[864,375]]){
        a.strokeStyle='#214c55';a.lineWidth=9;a.lineCap='round';a.beginPath();
        a.moveTo(x-23,y);a.lineTo(x,y+14);a.lineTo(x+23,y-6);a.stroke();
      }
    } else {
      a.lineJoin='round';a.lineCap='round';a.strokeStyle=a.fillStyle='#214c41';a.lineWidth=16;
      a.beginPath();a.moveTo(638,526);a.lineTo(715,413);a.lineTo(792,526);a.lineTo(638,526);
      a.moveTo(749,457);a.lineTo(805,370);a.lineTo(898,526);a.lineTo(834,526);a.stroke();
      circle(700,365,21,'#e6783d');
      a.font='bold 80px Arial';a.textAlign='center';a.fillText('F I E L D',768,645);
    }
    const texture = new T.CanvasTexture(c);texture.colorSpace=T.SRGBColorSpace; texture.anisotropy=4;
    const g=new T.CylinderGeometry(r+.045,r+.045,116,128,1,true,Math.PI);
    const ink=new T.MeshBasicMaterial({map:texture,transparent:true,depthWrite:false});
    mesh(parent,g,ink,0,v.finish==='graphic'?68:91,0);
  }

  function create(v){
    const [bodyColor,capColor,accentColor,darkColor]=colors[v.id];
    const root=new T.Group(), parts={};
    for(const name of ['body','neck','gasket','lid','accessory','finish']){
      const group=new T.Group(); root.add(group);parts[name]=group;
    }
    const h=v.height,r=v.diameter/2, u=v.neck/2, q=v.target/2+3.5;
    const cap=paint(capColor,0,.12),dark=paint(darkColor,0,.05),accent=paint(accentColor,0,.16);
    const steel=paint('#d5dce0',.95,.58),rubber=paint('#34373f',0,.04);
    const stock=v.material==='steel'?steel:paint(colors.E[0],0,.09);
    const shape=[[0,.8],[r-9,.8],[r-8,.25],[r-7,0],[r-5,0],[r-3,.5],[r-1.5,1.6],[r-.5,3],[r-.1,4.5],[r,6],[r,h-9],[r-.2,h-6.5],[r-.7,h-4.6],[r-1.65,h-2.9],[r-2.9,h-1.5],[r-4,h-.75],[r-5,h-.3],[r-6,h],[r-7,h],[r-7,h-2],[r-5,h-2.6],[r-3,h-4.5],[r-2,h-7],[r-2,5],[0,5]];
    lathe(parts.body,shape,stock);
    if(v.finish==='matte'||v.finish==='powder'||v.finish==='graphic'){
      lathe(parts.finish,shape.map(([x,y])=>[x+.018,y+.018]),paint(bodyColor,0,v.finish==='matte'?.044:.085));
    }
    if(v.finish==='graphic'||v.finish==='logo')artwork(parts.finish,v,r);
    if(v.accessory==='sleeve') {
      const p=parts.accessory;
      drum(p,r+2.6,6,96,paint('#309889',0,.05),1.15,r+.04);
      ribs(p,112,r+2.52,10,92,.55,paint('#369e91',0,.06));
      drum(p,r+2.8,6,9.8,cap,.6,r);
    }
    const neck=parts.neck;
    drum(neck,u,-1,16,stock,.6,u-2);
    drum(neck,u+1.35,-.5,1.6,stock,.45,u-1.95);
    for(const y of [4,7.7,11.4]) drum(neck,u+1.1,y,y+1.65,stock,.78,u-.1);
    drum(parts.gasket,v.gasket/2+.55,16,18,rubber,.73,v.gasket/2-3.35);

    const lid=parts.lid;
    drum(lid,q-.6,1,4,dark,.45,q-2);
    drum(lid,q,3.5,22,cap,1.25,q-2);
    drum(lid,q,19,25,cap,2.6);
    if(v.lid==='screw'){
      drum(lid,q+.18,3.6,6.8,v.material==='steel'?steel:accent,.32,q-1);
      ribs(lid,92,q-.1,8.1,21,.43,cap);
      drum(lid,q-4,24.8,25.4,dark,.28);
      drum(lid,q-4.7,25.2,25.7,cap,.24);
    } else if(v.lid==='straw'){
      drum(lid,q+.07,5,7.3,accent,.48,q-1);
      for(const s of [-1,1]) rounded(lid,5,11,22,s*9,27,6,cap,2);
      rounded(lid,16,4,31,0,26,3,dark,4);
      const straw=new T.Group();lid.add(straw);
      straw.rotation.x=.47;straw.rotation.z=-.28;straw.position.set(0,26,5);
      drum(straw,6.5,0,26,accent,1.3,3.9);
      drum(straw,4,0,24,dark,.1);
      const curve=new T.CatmullRomCurve3([[-21,21,-14],[-21,35,-17],[-14,42,-19],[14,42,-19],[21,35,-17],[21,21,-14]].map(pt=>new T.Vector3(...pt)));
      mesh(lid,new T.TubeGeometry(curve,48,2.55,16,false),cap);
    } else {
      drum(lid,q+.12,5.8,7.35,dark,.36,q-1);
      drum(lid,q-2,24,26,dark,.7);
      drum(lid,q-1,25.7,33,cap,3.25);
      rounded(lid,21,10,9,0,25,-q+2,dark,3);
      rounded(lid,24,18,6,0,19,q-1,dark,3);
      rounded(lid,19,12,6,0,19,q+1,accent,2);
      rounded(lid,20,3.5,32,0,33,-3,cap,7);
      rounded(lid,20,3,9,0,30,q-4,cap,3);
    }
    return {root,parts};
  }
  function release(model) {
    model.root.traverse(item=>{
      if(item.isInstancedMesh)item.dispose();
      if(item.geometry)item.geometry.dispose();
      if(item.material){item.material.map?.dispose();item.material.dispose()}
    });
  }
  function schematic(canvas,v,part,spread){
    const a=canvas.getContext('2d'),[b,c,t]=colors[v.id];
    a.save();
    const w=canvas.width,h=canvas.height;
    const focus={body:[94,200],finish:[94,200],lid:[208,90],neck:[196,95],gasket:[205,95],accessory:[55,118]}[part];
    const s=Math.min(w/92,h/(focus?focus[1]:254+60*spread));
    a.translate(w/2,h/2);a.scale(s,-s);a.translate(0,-(focus?focus[0]:120+30*spread));
    const block=(key,y,r,h,color,round)=>{
      if(part!=='all'&&key!==part&&!(part==='finish'&&key==='body'))return;
      const fill=a.createLinearGradient(-r,0,r,0);
      fill.addColorStop(0,color);fill.addColorStop(1,'#253750');
      a.fillStyle=fill;a.beginPath();a.roundRect(-r,y,2*r,h,round);a.fill();
    };
    block('body',0,v.diameter/2,188,b,7);
    block('neck',188+spread*20,v.neck/2,16,b,2);
    block('gasket',204+spread*40,v.gasket/2,3,'#333',1);
    block('lid',190+spread*60,v.target/2+3.5,25,c,4);
    if(v.lid!=='screw')block('lid',215+spread*60,v.lid==='flip'?25:6,v.lid==='flip'?7:20,t,2);
    if(v.accessory==='sleeve')block('accessory',6,38,90,t,3);
    if(v.finish==='graphic'||v.finish==='logo'){a.fillStyle=c;a.font='bold 9px Arial';a.scale(1,-1);a.textAlign='center';if(['all','finish'].includes(part))a.fillText(v.finish==='logo'?'FIELD':'☀',0,-95)}
    a.restore();
  }
  function draw(canvas,v,options={}){
    const {part='all',spread=0,angle={A:-.52,B:-.25,C:-.39,D:-.15,E:.03}[v.id],
      tilt=part==='all'?.144:part==='body'||part==='finish'?.235:.42, cache=true}=options;
    const w=Math.max(1,Math.round(canvas.clientWidth*2)),h=Math.max(1,Math.round(canvas.clientHeight*2));
    if(w<3||h<3)return;
    const id=JSON.stringify(v),key=[id,part,w,h,spread,angle,tilt].join('|');
    if(canvas.dataset.frame===key)return;
    canvas.dataset.frame=key;
    if(w!==canvas.width)canvas.width=w;if(h!==canvas.height)canvas.height=h;
    const a=canvas.getContext('2d');a.clearRect(0,0,w,h);
    if(!renderer)return schematic(canvas,v,part,spread);
    if(frames.has(key))return a.drawImage(frames.get(key),0,0);
    if(!models.has(id)){
      if(models.size>=14){const k=models.keys().next().value;release(models.get(k));models.delete(k)}
      models.set(id,create(v));
    }
    const {parts,root}=models.get(id);
    const all=part==='all';
    for(const [name,group] of Object.entries(parts)){
      group.visible=all||name===part||(part==='finish'&&name==='body');
      group.position.y=['neck','gasket','lid'].includes(name)?v.height+spread*({neck:23,gasket:46,lid:80}[name]):0;
    }
    if(all && spread && v.accessory==='sleeve')parts.accessory.position.y=-111*spread;
    // Keep a common scale and baseline for all five models in the lineup.
    const spans={body:[0,v.height,82],finish:[0,v.height,82],neck:[v.height-1,v.height+16,74],gasket:[v.height+16,v.height+18,74],lid:[v.height,v.height+(v.lid==='straw'?51:v.lid==='flip'?35:26),81],accessory:[6,96,85]};
    const [lo,hi,width]=all?[-111*spread,245+spread*80,90]:spans[part];
    const mid=(lo+hi)/2;
    const size=Math.max(width*h/w,(hi-lo)*Math.cos(tilt)+width*Math.sin(tilt))*(all?1.025:1.09);
    root.rotation.y=angle;
    camera.position.set(0,mid+500*Math.sin(tilt),500*Math.cos(tilt));camera.lookAt(0,mid,0);
    camera.top=size/2;camera.bottom=-size/2;camera.left=-size*w/h/2;camera.right=-camera.left;
    camera.updateProjectionMatrix();
    if(renderer.domElement.width!==w||renderer.domElement.height!==h)renderer.setSize(w,h,false);
    scene.add(root);renderer.render(scene,camera);scene.remove(root);
    a.drawImage(renderer.domElement,0,0);
    if(cache){
      const copy=document.createElement('canvas');copy.width=w;copy.height=h;copy.getContext('2d').drawImage(canvas,0,0);
      if(frames.size>=48)frames.delete(frames.keys().next().value);frames.set(key,copy);
    }
  }
  return {draw,hasGL:!!renderer};
})();
