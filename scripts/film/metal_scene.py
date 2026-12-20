"""Apple Silicon GPU backend for the standalone product film."""
import ctypes as C
import base64
import gzip
import json
from pathlib import Path
import subprocess
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
BUILD = ROOT/'build'/'film'
BUILD.mkdir(exist_ok=True,parents=True)
V = C.c_void_p

def normals_and_vertices(data):
    """Angle-weighted vertex normals, keeping sharp manufactured creases."""
    tri = np.frombuffer(gzip.decompress(base64.b64decode(data)),dtype='<f4').reshape(-1,3,3).astype(float)
    a,b,c=tri.transpose(1,0,2)
    fn=np.cross(b-a,c-a)
    magnitude=np.linalg.norm(fn,axis=1)
    keep=magnitude>1e-10
    tri=tri[keep]
    fn=fn[keep]/magnitude[keep,None]
    pos=tri.reshape(-1,3)
    # Deterministic welding at micron scale, followed by normal splitting.
    _,indices=np.unique(np.round(pos,5),axis=0,return_inverse=True)
    indices=indices.ravel()
    va=np.roll(tri,1,axis=1)-tri
    vb=np.roll(tri,-1,axis=1)-tri
    angles=np.arctan2(np.linalg.norm(np.cross(va,vb),axis=2),(va*vb).sum(2)).ravel()
    face=np.repeat(fn,3,axis=0)
    wt=face*angles[:,None]
    result=wt.copy()
    order=np.argsort(indices)
    for d in range(1,33):
        a,b=order[:-d],order[d:]
        same=indices[a]==indices[b]
        if not np.any(same):break
        a,b=a[same],b[same]
        soft=np.einsum('ij,ij->i',face[a],face[b])>.9063
        a,b=a[soft],b[soft]
        result[a]+=wt[b]
        result[b]+=wt[a]
    result/=np.maximum(1e-15,np.linalg.norm(result,axis=1,keepdims=True))
    lower,upper=pos.min(0),pos.max(0)
    pos-=(lower+upper)/2
    return np.column_stack((pos,result)).astype('f'),upper-lower

def mesh_cache(eighty=False):
    source=ROOT/'samples'/('eighty' if eighty else '')/'meshes.json'
    cache=BUILD/('smooth-80.npz' if eighty else 'smooth.npz')
    if not cache.exists() or cache.stat().st_mtime<max(source.stat().st_mtime,Path(__file__).stat().st_mtime):
        records=json.loads(source.read_text())
        values=[normals_and_vertices(records[name]) for name in sorted(records)]
        sizes=[len(m) for m,_ in values]
        np.savez(cache,vertices=np.concatenate([m for m,_ in values]),offsets=np.cumsum([0]+sizes,dtype='i'),size=np.stack([s for _,s in values]))
    return np.load(cache)

def compile_library():
    path=BUILD/'renderer.dylib'
    source=HERE/'MetalScene.mm'
    if not path.exists() or source.stat().st_mtime>path.stat().st_mtime:
        # Use an installed CLT SDK compatible with the local linker.
        sdk=Path('/Library/Developer/CommandLineTools/SDKs/MacOSX15.4.sdk')
        opts=['-isysroot',str(sdk)] if sdk.exists() else []
        subprocess.run(['clang++',*opts,'-dynamiclib','-O3','-std=c++17','-fobjc-arc','-framework','Metal','-framework','Foundation',str(source),'-o',str(path)],check=True)
    return C.CDLL(str(path))

class Renderer:
    def __init__(self,width,height,ss=1,eighty=False):
        lib=self.lib=compile_library()
        data=mesh_cache(eighty)
        verts,offsets,self.sizes=data['vertices'],data['offsets'],data['size']
        self.out=np.empty((height,width,4),'u1')
        lib.startRenderer.argtypes=[C.c_int]*4+[V,V,C.c_char_p]
        lib.renderFrame.argtypes=[V,V,V]
        lib.renderFrame.restype=C.c_double
        if not lib.startRenderer(width,height,ss,len(self.sizes),offsets.ctypes.data,verts.ctypes.data,(HERE/'studio.metal').read_bytes()):
            raise RuntimeError('Could not initialize the Metal renderer')
    def render(self,camera,models):
        c=np.ascontiguousarray(camera,dtype='f');m=np.ascontiguousarray(models,dtype='f')
        assert c.size==64 and m.shape==(len(self.sizes),5,4)
        self.msec=self.lib.renderFrame(c.ctypes.data,m.ctypes.data,self.out.ctypes.data)
        if self.msec<0:raise RuntimeError('Metal render failed')
        return self.out

if __name__=='__main__':
    print(compile_library())
    print(mesh_cache()['vertices'].shape)
