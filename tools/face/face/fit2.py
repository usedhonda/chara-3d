# 顔の面（2回目以降）: 線をたどった輪郭に合わせ、コマごとの角度とhorizontal offsetも少しだけ動かして、形と交互に解く。使い方: fit2.py 読み取り2.npz 前の面.npz 設定.json 出力.npz
import sys,os,json; H=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[H+'/../lib',H]
import cv2,numpy as np,fit_face as ff; from draw import View,grid; from scipy.ndimage import gaussian_filter1d as gf
MAP=lambda cfg:(lambda v:float(np.interp(v,*zip(*cfg.get('ymap',[[0,0],[720,720]])))))
def sil(P,PY,a,Y): r=np.radians(a); u=P[...,0]*np.cos(r)+P[...,2]*np.sin(r); return np.interp(Y,PY,u.min(1) if a>0 else u.max(1))
def pose(P,PY,d,f0,f,t,sa=2.,st=5.,span=4.,M=lambda v:v):  # コマごとに、角度の直しとhorizontal offsetを輪郭から。前後のコマとなめらかにつなぐ
    Y=d['Y']; C=d['C']; N=len(f); A=np.zeros((N,2,2)); b=np.zeros((N,2))
    for i in range(N):
        k=np.isfinite(C[i])&(Y>M(350))&(Y<M(492))
        if k.sum()<40: continue
        s0=sil(P,PY,f[i],Y[k]); s1=sil(P,PY,f[i]+1.,Y[k]); J=np.c_[s1-s0,np.ones(k.sum())]; e=C[i][k]-t[i]-s0; w=1/np.maximum(1,np.abs(e-np.median(e))/2.); A[i]=(J*w[:,None]).T@J/k.sum(); b[i]=(J*w[:,None]).T@e/k.sum()
    A=gf(A,span,axis=0,mode='wrap'); b=gf(b,span,axis=0,mode='wrap'); Q=np.diag([1/sa**2,1/st**2]); x=np.array([np.linalg.solve(A[i]+Q,b[i]-Q@np.array([f[i]-f0[i],t[i]])) for i in range(N)]); return f+np.clip(x[:,0],-2,2),t+x[:,1]
def temple(D,f,Yg,cfg):  # 目より上は髪に隠れて線が読めない。目じりの下の線を、少し外へ開きながら上へのばす
    M=MAP(cfg); o=[]; j=(D['Y']>=M(351))&(D['Y']<=M(358)); q=cfg.get('temple',.12)
    for i in range(len(f)):
        if not 10<abs(f[i])<48: continue
        c=np.nanmedian(D['C'][i][j]) if np.isfinite(D['C'][i][j]).any() else np.nan
        if np.isfinite(c): o+=[(np.radians(f[i]),k,float(c-np.sign(f[i])*q*(M(354)-y))) for k,y in enumerate(Yg) if y<M(350)]
    return o
def solve(d,m,cfg,log=True):
    f0=m['f'].copy() if 'f0' not in m else m['f0']; f=f0.copy(); t=np.zeros(len(f)); P,Y=m['P'],m['Y']; mk0=ff.mark_points(d,f0,cfg); Yg=np.arange(*cfg['grid_y'])
    for it in range(cfg.get('rounds',4)):
        f,t=pose(P,Y,d,f0,f,t,M=MAP(cfg)); D={**d,'C':d['C']-t[:,None]}; cp=ff.contour_points(D,f,np.arange(*cfg['contour_y'])); tp=ff.track_points(d,f); mk={k:v.copy() for k,v in mk0.items()}; nz=mk['nose'].copy(); mk.pop('nose'); S=ff.sil_rows(D,f,Yg,cfg)+temple(D,f,Yg,cfg); S+=[(g_*1e-3,k,float(-g_*np.nanmean([-d['front'][0][j],d['front'][1][j]]))) for k,y in enumerate(Yg) for j in [int(y)-int(d['Y'][0])] if 'front' in d and MAP(cfg)(414)<=y<MAP(cfg)(499) and 0<=j<d['front'].shape[1] and np.isfinite(d['front'][:,j]).any() for g_ in (1,-1) for _ in range(cfg.get('w_front',4))]; wm=cfg.get('mark_w',{}); cp,S=ff.nose_shift(cp,S,{'nose':nz},cfg,Yg); M=np.array([v for k,v in mk.items() if wm.get(k[:-1],1)]); Y,ph,P,g=ff.fit(cp,tp,cfg,S,M)
    if log: print('angle correction (deg)',{v:round(float((f-f0)[np.argmin(np.abs(f0-v))]),1) for v in (20,45,60,75,90,-20,-45,-60,-75,-90)},'horizontal offset',{v:round(float(t[np.argmin(np.abs(f0-v))]),1) for v in (20,45,60,75,90,-20,-45,-60,-75,-90)})
    return dict(P=P,Y=Y,ph=ph,cp=cp,tp=tp,f=f,f0=f0,t=t)
def err(d,o,k=2.):  # 輪郭のずれ（1440の絵の画素）
    r={}
    for v in (20,30,45,52,60,68,75,90):
        for s in (1,-1):
            i=int(np.argmin(np.abs(o['f']-s*v))); q=np.isfinite(d['C'][i]); e=(sil(o['P'],o['Y'],o['f'][i],d['Y'][q])+o['t'][i]-d['C'][i][q])*k; r[s*v]=(round(float(np.abs(e).mean()),1),round(float(np.abs(e).max()),1),int(d['Y'][q][np.abs(e).argmax()]))
    return r
def picture(o,cfg,out):
    P,Y,ph=o['P'],o['Y'],o['ph']; T=grid(len(Y),len(ph)); V=P.reshape(-1,3); k=2.; y0=Y[0]-6; h=int((Y[-1]-Y[0]+12)*k); t=[]
    for a in (0,25,45,60,90): vw=View(V,T,a,-190 if a==0 else -230 if a<40 else -230,y0,k,h,int(380*k)); im=vw.grey(); cv2.putText(im,str(a),(8,30),0,1,(0,0,200),2); t.append(im)
    cv2.imwrite(out,cv2.resize(np.hstack(t),None,fx=.62,fy=.62,interpolation=cv2.INTER_AREA),[1,92])
if __name__=='__main__':
    d=dict(np.load(sys.argv[1])); m=dict(np.load(sys.argv[2])); cfg=json.load(open(sys.argv[3])); o=solve(d,m,cfg); np.savez_compressed(sys.argv[4],**o); print('silhouette error (mean, max, height)',err(d,o)); picture(o,cfg,sys.argv[4][:-4]+'.jpg')
