# 面を描く計算（平行な見え方）。座標: X = 正面の絵の横（本人の左が＋）、Y = 下が＋、Z = 奥が＋（前が−）。向き a（度）で u = X cos a + Z sin a、手前ほど大きい w = X sin a - Z cos a
import numpy as np, numba as nb
@nb.njit(cache=True)
def _raster(u,y,w,T,H,W,zb,tid,l0,l1):
    for t in range(T.shape[0]):
        i,j,k=T[t,0],T[t,1],T[t,2]; x0,y0,x1,y1,x2,y2=u[i],y[i],u[j],y[j],u[k],y[k]; A=(x1-x0)*(y2-y0)-(x2-x0)*(y1-y0)
        if A==0 or not np.isfinite(A): continue
        xa,xb=max(int(np.ceil(min(x0,x1,x2))),0),min(int(np.floor(max(x0,x1,x2))),W-1); ya,yb=max(int(np.ceil(min(y0,y1,y2))),0),min(int(np.floor(max(y0,y1,y2))),H-1)
        for py in range(ya,yb+1):
            for px in range(xa,xb+1):
                b0=((x1-px)*(y2-py)-(x2-px)*(y1-py))/A; b1=((x2-px)*(y0-py)-(x0-px)*(y2-py))/A; b2=1-b0-b1
                if b0<-1e-9 or b1<-1e-9 or b2<-1e-9: continue
                z=b0*w[i]+b1*w[j]+b2*w[k]
                if z>zb[py,px]: zb[py,px]=z; tid[py,px]=t; l0[py,px]=b0; l1[py,px]=b1
@nb.njit(cache=True)
def _raster_cut(u,y,w,T,H,W,zb,tid,l0,l1,uv,al):  # 抜き型つき: 透明な所（.5 以下）は当たらなかったとみなし、奥の面を残す。al = 抜き型の絵
    h,v=al.shape
    for t in range(T.shape[0]):
        i,j,k=T[t,0],T[t,1],T[t,2]; x0,y0,x1,y1,x2,y2=u[i],y[i],u[j],y[j],u[k],y[k]; A=(x1-x0)*(y2-y0)-(x2-x0)*(y1-y0)
        if A==0 or not np.isfinite(A): continue
        xa,xb=max(int(np.ceil(min(x0,x1,x2))),0),min(int(np.floor(max(x0,x1,x2))),W-1); ya,yb=max(int(np.ceil(min(y0,y1,y2))),0),min(int(np.floor(max(y0,y1,y2))),H-1)
        for py in range(ya,yb+1):
            for px in range(xa,xb+1):
                b0=((x1-px)*(y2-py)-(x2-px)*(y1-py))/A; b1=((x2-px)*(y0-py)-(x0-px)*(y2-py))/A; b2=1-b0-b1
                if b0<-1e-9 or b1<-1e-9 or b2<-1e-9: continue
                z=b0*w[i]+b1*w[j]+b2*w[k]
                if not z>zb[py,px]: continue
                m=(b0*uv[i,0]+b1*uv[j,0]+b2*uv[k,0])*v-.5; n=(b0*uv[i,1]+b1*uv[j,1]+b2*uv[k,1])*h-.5; m=min(max(m,0.),v-1.); n=min(max(n,0.),h-1.); c=int(m); r=int(n); c1=min(c+1,v-1); r1=min(r+1,h-1); m-=c; n-=r
                if (al[r,c]*(1-m)+al[r,c1]*m)*(1-n)+(al[r1,c]*(1-m)+al[r1,c1]*m)*n<=127: continue
                zb[py,px]=z; tid[py,px]=t; l0[py,px]=b0; l1[py,px]=b1
def proj(P,a): r=np.radians(a); c,s=np.cos(r),np.sin(r); P=np.asarray(P,float); return P[:,0]*c+P[:,2]*s,P[:,1],P[:,0]*s-P[:,2]*c
class View:  # P（n×3）と T（m×3）を、向き a、左上 (x0,y0)、拡大 k、大きさ (H,W) で描く。cut = (UV, 抜き型の絵) を渡すと、透明な所の奥も見える
    def __init__(s,P,T,a,x0,y0,k,H,W,cut=None): u,y,w=proj(P,a); s.T=np.asarray(T,'int64'); s.z=np.full((H,W),-1e9); s.t=np.full((H,W),-1,'int64'); s.a=np.zeros((H,W)); s.b=np.zeros((H,W)); g=((u-x0)*k,(y-y0)*k,w*1.,s.T,H,W,s.z,s.t,s.a,s.b); _raster(*g) if cut is None else _raster_cut(*g,np.asarray(cut[0],float),np.ascontiguousarray(cut[1])); s.on=s.t>=0; s.P=np.asarray(P,float); s.ang=a
    def get(s,A):
        A=np.asarray(A,float); o=np.zeros(s.t.shape+A.shape[1:]); K=s.T[s.t[s.on]]; a,b=s.a[s.on],s.b[s.on]; e=(...,)+(None,)*(A.ndim-1); o[s.on]=A[K[:,0]]*a[e]+A[K[:,1]]*b[e]+A[K[:,2]]*(1-a-b)[e]; return o
    def grey(s,N=None,bg=(236,248,254)):  # 灰色の形: 左上から光
        N=vnormal(s.P,s.T) if N is None else N; n=s.get(N); n/=np.maximum(np.linalg.norm(n,axis=-1,keepdims=True),1e-9); r=np.radians(s.ang); f=n[...,0]*np.sin(r)-n[...,2]*np.cos(r); n=np.where((f<0)[...,None],-n,n); u=n[...,0]*np.cos(r)+n[...,2]*np.sin(r); w=n[...,0]*np.sin(r)-n[...,2]*np.cos(r); L=np.array([-.45,-.55,.70]); L/=np.linalg.norm(L); d=np.clip(u*L[0]+n[...,1]*L[1]+w*L[2],0,1); g=60+185*d; o=np.zeros((*s.t.shape,3),'uint8'); o[:]=bg; o[s.on]=np.repeat(g[s.on][:,None],3,1).clip(0,255).astype('uint8'); return o
def vnormal(P,T): P=np.asarray(P,float); f=np.cross(P[T[:,1]]-P[T[:,0]],P[T[:,2]]-P[T[:,0]]); n=np.zeros_like(P); [np.add.at(n,T[:,k],f) for k in range(3)]; return n/np.maximum(np.linalg.norm(n,axis=1,keepdims=True),1e-12)
def grid(nv,nu,wrap=False): i,j=np.meshgrid(np.arange(nv-1),np.arange(nu if wrap else nu-1),indexing='ij'); p=i*nu+j; q=i*nu+(j+1)%nu; return np.concatenate([np.stack([p,q,p+nu],-1).reshape(-1,3),np.stack([q,q+nu,p+nu],-1).reshape(-1,3)])
