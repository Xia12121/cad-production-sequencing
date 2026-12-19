#include <metal_stdlib>
#include <metal_raytracing>
using namespace metal;
using namespace metal::raytracing;
struct Camera {
    float4 frame, right, up, forward, eye, floor, key, grade;
    float4 extra[8];
};
struct Model { float4 x,y,z,center,pigment; };
struct Vertex { packed_float3 p,n; };
float sq(float x){return x*x;}
float hash(float2 x){
    return fract(52.982f*fract(dot(x,float2(.06711056,.00583715))));
}
float gauss(float x){return exp2(-x*x);}
float strip(float x, float w, float blur){return 1.-smoothstep(w-blur,w+blur,abs(x));}
float3 dir(float3 n, float3 t, float3 b,float r,float phi){
    return t*(r*cos(phi))+b*(r*sin(phi))+n*sqrt(max(0.,1.-r*r));
}
float3 film(float3 x){
    // Soft shoulder above diffuse white, no new color in the shadows.
    float3 delta=max(x-.68f,0.f);
    return min(x,.68f)+.32f*(1.-exp(-delta*3.125f));
}
float3 panels(float3 r,float dark) {
    // High softbox, a broad side strip, a narrow kicker and two black flags.
    float3 high=normalize(float3(-.45,-.33,.94));
    float3 east=normalize(float3(.95,.28,.2));
    float3 edge=normalize(float3(-.65,.73,.12));
    float3 top=normalize(float3(.04,.73,.85));
    float a=dot(high,r), b=dot(east,r), c=dot(edge,r);
    float h=smoothstep(.50,1.,a)*.48+smoothstep(.80,.96,a)*1.16;
    float e=smoothstep(.60,.95,b)*strip(r.z-.21,.61,.26)*strip(r.y-.23,.20,.13)*1.32;
    float back=smoothstep(.55,.93,c)*strip(r.z-.16,.52,.17)*strip(r.x+.68,.12,.105)*1.5;
    float sky=smoothstep(.62,1.,dot(top,r))*.70+.22*gauss((r.z-.93)*4.);
    float ground=mix(.3,.07,dark)*(1.-smoothstep(-.8,.1,r.z));
    return float3(1.,.984,.96)*h +float3(.88,.95,1.01)*(e+back+sky)+float3(ground)+.024;
}
kernel void trace(constant Camera &cam [[buffer(0)]],
                  constant Model *models [[buffer(1)]],
                  device const Vertex *vertices [[buffer(2)]],
                  device const int *first [[buffer(3)]],
                  instance_acceleration_structure world [[buffer(4)]],
                  texture2d<half,access::write> geom [[texture(0)]],
                  texture2d<half,access::write> diffuse [[texture(1)]],
                  texture2d<half,access::write> ambient [[texture(2)]],
                  texture2d<half,access::write> occult [[texture(3)]],
                  uint2 xy [[thread_position_in_grid]]) {
    float2 uv=(float2(xy)+.5)/(cam.frame.xy*cam.frame.z);
    float2 filmXY=(uv-.5f)*float2(2.,-2.*cam.frame.y/cam.frame.x);
    float3 filmOffset=(cam.right.xyz*filmXY.x+cam.up.xyz*filmXY.y);
    float3 rd=normalize(cam.forward.xyz+filmOffset*cam.right.w);
    float3 ro=cam.eye.xyz;
    float dark=cam.eye.w;
    ray primary(ro,rd,.0001f,1000.f);
    intersector<triangle_data,instancing> I;
    I.assume_geometry_type(geometry_type::triangle);
    I.force_opacity(forced_opacity::opaque);
    auto hit=I.intersect(primary,world,255);
    float3 key=normalize(cam.key.xyz), base, fill, direct, p, n;
    float depth, amount=0;
    bool isFloor=hit.type==intersection_type::none;
    float ao=1.f, shadow=1.f, distScale=.6f;
    if(isFloor && (cam.floor.y<.5 || rd.z>=-.001)) {
        float a=gauss((uv.x-.67)*2.4)*gauss((uv.y-.59)*2.);
        float k=saturate(.97-uv.y);
        float3 gray=float3(.002,.003,.004)+a*float3(.048,.06,.081)+k*k*.004;
        float3 pale=float3(.855,.875,.907)-.15*uv.y+.06*a;
        geom.write(half4(0,0,0,0),xy);
        diffuse.write(half4(0),xy);
        ambient.write(half4(half3(mix(pale,gray,dark)),1),xy);
        occult.write(half4(1),xy);
        return;
    }
    if(isFloor){
        float t=(cam.floor.x-ro.z)/rd.z;
        p=ro+t*rd;n=float3(0,0,1);depth=t*dot(rd,cam.forward.xyz);
        float3 ice=mix(float3(.93,.94,.966),float3(.73,.765,.816),saturate(uv.x*.52+uv.y*.33));
        float halo=gauss((uv.x-.38)*1.65)*gauss((uv.y-.18)*1.17);
        ice+=halo*.052;
        float3 charcoal=float3(.007,.009,.013)+float3(.068,.076,.087)*gauss((uv.x-.54)*1.75)*gauss((uv.y-.45)*2.2);
        base=mix(ice,charcoal,dark);
        direct=base*.41;fill=base*.59;
        distScale=1.65;
    } else {
        constant Model& m=models[hit.instance_id];
        float3x3 basis(float3(m.x.xyz),float3(m.y.xyz),float3(m.z.xyz));
        uint vi=first[hit.instance_id]+3*hit.primitive_id;
        float2 bary=hit.triangle_barycentric_coord;
        float3 norm=(1.f-bary.x-bary.y)*float3(vertices[vi].n)+bary.x*float3(vertices[vi+1].n)+bary.y*float3(vertices[vi+2].n);
        n=normalize(basis*norm);
        if(dot(n,rd)>0)n=-n;
        p=ro+rd*hit.distance; depth=hit.distance*dot(rd,cam.forward.xyz);
        float scale=length(m.x.xyz);
        float3 local=(transpose(basis)*(p-m.center.xyz))/scale;
        // Local edge travelling across the actual surface, in object space.
        amount=smoothstep(-.25,.25,m.center.w-(local.x*.80+local.y*.31+local.z*.25));
        base=mix(float3(.449,.475,.51),m.pigment.rgb,amount);
        float3 refl=reflect(rd,n);
        float3 lighting=panels(refl,dark);
        float NV=saturate(-dot(rd,n));
        float fres=powr(1.-NV,4.5f);
        float3 skyTint=mix(float3(.89,.945,1.0),float3(1.,.995,.98),n.z*.5+.5);
        float3 brdf=(mix(float3(.30),float3(.091),amount)+.34*fres);
        float ambientStrength=mix(.316,.113,dark);
        float top=(.38+.62*(n.z*.5+.5));
        float nf=dot(n,key);
        float k=saturate((nf+.12)/1.12);
        float3 edgeLight=float3(.90,.95,1.03)*powr(saturate(dot(n,normalize(float3(.5,.86,.35)))),3.5f);
        float3 spec=lighting*brdf;
        direct=base*k*mix(.60,.84,amount)*float3(1.025,1.,.97);
        fill=base*(skyTint*ambientStrength*top+edgeLight*mix(.24,.43,dark))+spec;
        float metalNoise=hash(float2(dot(p,float3(1452,2,41)),dot(p,float3(0,267,3471))))-.5;
        fill*=1.+metalNoise*.017*(1.-amount);
        if(cam.grade.x>0.f){
            // Reveal boundaries of the actual visible STEP triangles. Barycentric
            // coordinates times projected altitudes give the distance in pixels.
            float3 v0=basis*(float3(vertices[vi+1].p)-float3(vertices[vi].p));
            float3 v1=basis*(float3(vertices[vi+2].p)-float3(vertices[vi].p));
            float twiceArea=abs(dot(rd,cross(v0,v1)));
            float3 lengths=float3(length(cross(rd,v1-v0)),length(cross(rd,v1)),length(cross(rd,v0)));
            float3 altitude=(twiceArea/max(lengths,float3(1.e-7)))*(960./(depth*cam.right.w));
            float3 distances=float3(1.-bary.x-bary.y,bary.x,bary.y)*altitude;
            float3 lines=(1.-smoothstep(.19,.94,distances))*smoothstep(.65,2.,altitude);
            float wire=max(lines.x,max(lines.y,lines.z));
            float x=local.x+.35*local.z-cam.grade.y;
            float amountWire=cam.grade.x*smoothstep(-.035,.035,-x);
            float glow=cam.grade.x*(.99*gauss(125.*x)+.18*gauss(13.*x));
            direct*=1.-.91*amountWire;
            fill=mix(fill,fill*.16+float3(.024+.62*wire),amountWire)+glow;
        }
        distScale=.72;
    }
    // Cosine-weighted ambient visibility and a finite area key, both traced
    // against the full set of transformed originals. Static strata avoid flicker.
    float3 t=normalize(cross(n,abs(n.z)>.90?float3(0,1,0):float3(0,0,1)));
    float3 b=cross(n,t);
    float3 lt=normalize(cross(key,float3(0,0,1))),lb=cross(key,lt);
    float rnd=hash(float2(xy)), rnd2=hash(float2(xy.yx)+164.);
    float3 p0=p+n*.0015f;
    float occ=0.,shad=0.;
    int kCount=int(cam.frame.w);
    float inv=1./float(kCount);
    float phase=rnd*6.2831853;
    for(int k=0;k<kCount;k++){
        float rad=sqrt((float(k)+rnd2)*inv);
        float angle=2.399963*float(k)+phase;
        float3 a=dir(n,t,b,rad,angle);
        ray test(p0,a,.0001f,distScale*2.);
        auto res=I.intersect(test,world,255);
        if(res.type!=intersection_type::none)occ+=exp(-res.distance*(1.85/distScale));
        if(dot(n,key)>-.12){
            float3 s=dir(key,lt,lb,sqrt((float(k)+rnd)*inv)*cam.key.w,angle+2.13);
            ray sray(p0,s,.0001f,8.f);
            auto cast=I.intersect(sray,world,255);
            shad+=cast.type!=intersection_type::none?1.:0.;
        }
    }
    ao=occ*inv;
    shadow=shad*inv;
    geom.write(half4(half3(n),half(depth)),xy);
    diffuse.write(half4(half3(direct),half(amount)),xy);
    ambient.write(half4(half3(fill),isFloor?1.h:0.h),xy);
    occult.write(half4(half(ao),half(shadow),0,0),xy);
}
constexpr sampler nearPixel(coord::pixel, address::clamp_to_edge, filter::nearest);
constexpr sampler bilinear(coord::pixel, address::clamp_to_edge, filter::linear);
kernel void light(constant Camera &cam [[buffer(0)]],
                  texture2d<half,access::sample> geom [[texture(0)]],
                  texture2d<half,access::read> diffuse [[texture(1)]],
                  texture2d<half,access::read> ambient [[texture(2)]],
                  texture2d<half,access::sample> occult [[texture(3)]],
                  texture2d<half,access::write> finished [[texture(4)]],
                  uint2 xy [[thread_position_in_grid]]) {
    float2 loc=float2(xy)+.5;
    float4 g=float4(geom.read(xy));
    float4 f=float4(ambient.read(xy));
    float3 color=f.xyz;
    if(g.w>0.) {
        float4 d=float4(diffuse.read(xy));
        float2 vis=float2(occult.read(xy).xy);
        float weight=1.;
        float radius=cam.frame.z*cam.frame.x/1920.f*(f.w>.5?7.f:3.8f);
        float2 unit=float2(.83,.55);
        float worldPerPx=2.*cam.right.w*g.w/(cam.frame.x*cam.frame.z);
        for(int j=0;j<30;j++){
            float u=(float(j)+.5)*.033333333;
            float2 pt=loc+unit*(.88+radius*u);
            float4 nearby=float4(geom.sample(nearPixel,pt));
            float dz=(nearby.w-g.w)/(.004+(2.+radius*u*2.3)*worldPerPx+g.w*.0005);
            float w=exp2(-1.25*dz*dz)*saturate(dot(g.xyz,nearby.xyz)*8.-7.)*(1.-.55*u*u);
            vis+=w*float2(occult.sample(bilinear,pt).xy);
            weight+=w;
            unit=float2(-.73736888*unit.x-.67549029*unit.y,.67549029*unit.x-.73736888*unit.y);
        }
        vis/=weight;
        color=(f.xyz*exp(-vis.x*mix(2.02,3.,f.w))+d.xyz*(1.-vis.y*.98)*exp(-vis.x*mix(.82,1.62,f.w)));
    }
    float2 uv=loc/(cam.frame.xy*cam.frame.z);
    color*=cam.floor.z*(1.-.18*dot(uv-.5,uv-.5));
    float coc=g.w>0.?clamp((g.w-cam.forward.w)*cam.up.w,-32.f,32.f):0.;
    finished.write(half4(half3(color),half(coc)),xy);
}
kernel void resolve(constant Camera &cam [[buffer(0)]],
                texture2d<half,access::sample> beauty [[texture(4)]],
                device uchar4 *out [[buffer(5)]], uint2 xy [[thread_position_in_grid]]) {
    float2 loc=(float2(xy)+.5)*cam.frame.z;
    float4 col=float4(beauty.sample(bilinear,loc));
    float3 color=col.rgb;
    float radius=abs(col.w);
    if(radius>.45){
        float2 unit=float2(.83,.55);
        float weight=1.;
        for(int j=0;j<36;j++){
            float r=sqrt((j+.5)/36.)*radius;
            float2 uv=loc+cam.frame.z*unit*r;
            float4 tap=float4(beauty.sample(bilinear,uv));
            float w=smoothstep(r-.8,r+.6,abs(tap.w));
            color+=w*tap.rgb;weight+=w;
            unit=float2(-.73736888*unit.x-.67549029*unit.y,.67549029*unit.x-.73736888*unit.y);
        }
        color/=weight;
    }
    color=film(max(color,float3(0)));
    color=select(1.055*powr(color,float3(1./2.4))-.055,color*12.92,color<.0031308);
    float noise=(hash(float2(xy)+.171)-.5)*.006;
    out[xy.y*uint(cam.frame.x)+xy.x]=uchar4(uchar3(255.*saturate(color+noise)+.5),255);
}
