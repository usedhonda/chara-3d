# 一周動画の輪郭から、体の立体（かたまり）を作り、好きな面で切った輪を取り出す。座標は絵の画素（X 本人の左＋、Y 下＋、Z 奥＋。u = X cos a + Z sin a）
import cv2,numpy as np,numba as nb
@nb.njit(cache=True,parallel=True)
def _carve(D,ca,sa,c,X,Z,k,q3):  # D: コマ×高さ×横 = 輪郭までの距離（中が＋、動画の画素）。返す: 高さ×Z×X の、きびしいほうから q3 番目のコマの値（1コマだけの読みちがいで切れないように）
    N,H,W=D.shape; V=np.empty((H,len(Z),len(X)),np.float32)
    for q in nb.prange(H):
        lo=np.empty(q3,np.float32)
        for iz in range(len(Z)):
            for ix in range(len(X)):
                lo[:]=1e9
                for f in range(N):
                    u=c+(X[ix]*ca[f]+Z[iz]*sa[f])*k; i=int(np.floor(u))
                    if i<0 or i+1>=W: d=-9.
                    else: t=u-i; d=D[f,q,i]*(1-t)+D[f,q,i+1]*t
                    if d<lo[q3-1]:
                        j=q3-1
                        while j>0 and lo[j-1]>d: lo[j]=lo[j-1]; j-=1
                        lo[j]=d
                        if lo[q3-1]<-6.: break
                V[q,iz,ix]=lo[q3-1]
    return V
def signed(m,up=1):  # 輪郭（真偽）→ 行ごとの、横方向だけの距離でなく、2次元の距離（中が＋）
    a=cv2.distanceTransform(m.astype('uint8'),cv2.DIST_L2,5); b=cv2.distanceTransform((~m).astype('uint8'),cv2.DIST_L2,5); return np.where(m,a-.5,.5-b).astype('float32')
class Vol:  # V[iy,iz,ix]（中が＋）。y0,z0,x0 から step ごと
    def __init__(s,V,x0,y0,z0,step): s.V,s.x0,s.y0,s.z0,s.h=V.astype('float32'),x0,y0,z0,step
    def at(s,P):  # 3方向の線形補間
        P=np.asarray(P,float); sh=P.shape[:-1]; p=P.reshape(-1,3); x,y,z=(p[:,0]-s.x0)/s.h,(p[:,1]-s.y0)/s.h,(p[:,2]-s.z0)/s.h; ny,nz,nx=s.V.shape; ok=(x>=0)&(x<nx-1)&(y>=0)&(y<ny-1)&(z>=0)&(z<nz-1); o=np.full(len(p),-9.); i,j,k=x[ok].astype(int),y[ok].astype(int),z[ok].astype(int); a,b,c=x[ok]-i,y[ok]-j,z[ok]-k; V=s.V
        o[ok]=((V[j,k,i]*(1-a)+V[j,k,i+1]*a)*(1-c)+(V[j,k+1,i]*(1-a)+V[j,k+1,i+1]*a)*c)*(1-b)+((V[j+1,k,i]*(1-a)+V[j+1,k,i+1]*a)*(1-c)+(V[j+1,k+1,i]*(1-a)+V[j+1,k+1,i+1]*a)*c)*b; return o.reshape(sh)
    def smooth(s,sy,sx):  # かたまりをなめらかに
        V=np.stack([cv2.GaussianBlur(v,(0,0),sx/s.h) for v in s.V]) if sx else s.V
        if sy: n,k,m=V.shape; V=cv2.GaussianBlur(V.reshape(n,-1),(1,2*int(3*sy/s.h)+1),sigmaX=1e-6,sigmaY=sy/s.h).reshape(n,k,m)
        return Vol(V,s.x0,s.y0,s.z0,s.h)
    def slice(s,O,e1,e2,R,q=1.):  # O を中心に、e1・e2 の面で切った絵（中が＋）。R = 半分の大きさ
        n=int(R/q); g=np.arange(-n,n+1)*q; a,b=np.meshgrid(g,g); return s.at(np.asarray(O,float)+a[...,None]*np.asarray(e1,float)+b[...,None]*np.asarray(e2,float)),n,q
    def ring(s,O,e1,e2,R,m,clip=None,q=1.,sm=0.,start=None,iso=0.):  # 面で切った輪を、弧の長さで m 等分した点（世界の座標）。O をふくむかたまりだけ。clip(P)>0 の所だけ残す
        D,n,q=s.slice(O,e1,e2,R,q)
        if clip is not None: g=np.arange(-n,n+1)*q; a,b=np.meshgrid(g,g); D=np.minimum(D,clip(np.asarray(O,float)+a[...,None]*np.asarray(e1,float)+b[...,None]*np.asarray(e2,float)))
        if sm: D=cv2.GaussianBlur(D.astype('float32'),(0,0),sm/q)
        c=contour(D-iso,(n,n))
        if c is None: return None
        c=(c-n)*q; P=np.asarray(O,float)+c[:,:1]*np.asarray(e1,float)+c[:,1:]*np.asarray(e2,float); return resample(P,m,np.asarray(e1,float) if start is None else np.asarray(start,float),np.asarray(O,float))
def contour(D,p):  # 値0の線（小数の画素）。点 p（列, 行）に近いかたまり
    m=(D>0).astype('uint8'); n,l=cv2.connectedComponents(m,connectivity=4)
    if n<2: return None
    i=l[p[1],p[0]]
    if i==0: d=cv2.distanceTransform(1-m,cv2.DIST_L2,5,labelType=cv2.DIST_LABEL_PIXEL); y,x=np.nonzero(m); k=np.argmin((x-p[0])**2+(y-p[1])**2); i=l[y[k],x[k]]
    M=cv2.resize(np.where(l==i,D,np.minimum(D,-.3)).astype('float32'),None,fx=4,fy=4,interpolation=cv2.INTER_LINEAR); c,_=cv2.findContours((M>0).astype('uint8'),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)
    if not c: return None
    c=max(c,key=cv2.contourArea)[:,0].astype(float); c=(c+.5)/4-.5; k=5; w=np.ones(2*k+1)/(2*k+1); return np.stack([np.convolve(np.r_[c[-k:,j],c[:,j],c[:k,j]],w,'valid') for j in (0,1)],1)   # 4倍にした階段をならす
def resample(P,m,start,O):  # O から見て start の向きの点を始まりに、弧の長さで等分
    d=P-O; e=start/np.linalg.norm(start); r=np.linalg.norm(d,axis=1); k=int(np.argmax((d@e)/np.maximum(r,1e-6)-1e-6*r)); P=np.roll(P,-k,0); Q=np.r_[P,P[:1]]; t=np.r_[0,np.cumsum(np.linalg.norm(np.diff(Q,axis=0),axis=1))]; u=np.linspace(0,t[-1],m+1)[:-1]; return np.stack([np.interp(u,t,Q[:,i]) for i in range(Q.shape[1])],1)
def hull(M,deg,k,cx=None,xr=(-230,230),zr=(-230,230),yr=None,step=2.,every=1,tol=3):  # M: コマの輪郭（動画の画素）、deg: 角度、k: 絵のpx → 動画の画素の倍率
    N,H,W=M.shape; f=np.arange(0,N,every); a=np.radians(np.asarray(deg)[f]); D=np.stack([signed(M[i]) for i in f]); X=np.arange(xr[0],xr[1]+.1,step); Z=np.arange(zr[0],zr[1]+.1,step); yr=yr or (0,H/k-1); Y=np.arange(yr[0],yr[1]+.1,step); v=(Y+.5)*k-.5; v0=np.clip(np.floor(v).astype(int),0,H-2); t=np.clip(v-v0,0,1)[None,:,None]; D=(D[:,v0]*(1-t)+D[:,v0+1]*t).astype('float32'); c=(W-1)/2. if cx is None else cx; return Vol(_carve(D,np.cos(a),np.sin(a),c,X,Z,k,tol)/k,xr[0],Y[0],zr[0],step)
