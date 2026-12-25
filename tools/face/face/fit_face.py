# 一周動画から顔の立体を読む（2）: 輪郭から出した面の点と、tracked pointsの奥行きに合う、なめらかな左右対称の面。使い方: fit_face.py 読み取り.npz 設定.json 出力.npz
import sys,os,json; H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H+'/../lib')
import cv2,numpy as np,scipy.sparse as sp; from scipy.sparse.linalg import spsolve; from draw import View,grid
def angle(d):  # 顔だけの角度。横顔の近くは、鼻先がいちばん出るコマを90度に合わせる
    a,f=d['a'],d['fa'].copy(); 
    for s in (1,-1):
        q=np.where((s*a>70)&(s*a<78))[0]; k=np.median(f[q]/a[q]); far=s*a>76; f[far]=a[far]*k
    return f
def contour_points(d,f,Y,win=11,deg=.0):  # 輪郭 C(a) の傾きから、面に触れている点 (X,Z) を出す
    out=[]; C=d['C']; yy=d['Y']
    for s in (1,-1):
        ix=np.where((s*f>10)&(s*f<100))[0]; ix=ix[np.argsort(s*f[ix])]; t=np.radians(f[ix])
        for y in Y:
            j=(np.abs(yy-y)<=2); q_=C[np.ix_(ix,j)]; c=np.array([np.median(v[np.isfinite(v)]) if np.isfinite(v).any() else np.nan for v in q_])
            for m in range(len(ix)):
                w=np.where((np.abs(t-t[m])<np.radians(win))&np.isfinite(c))[0]
                if len(w)<6 or not np.isfinite(c[m]): continue
                p=np.polyfit(t[w]-t[m],c[w],2); r=np.abs(np.polyval(p,t[w]-t[m])-c[w])
                if r.max()>1.6: continue   # ほおから鼻先へ跳ぶ所
                h,g=p[2],p[1]; out.append((h*np.cos(t[m])-g*np.sin(t[m]),y,h*np.sin(t[m])+g*np.cos(t[m]),s,np.degrees(t[m])))
    return np.array(out)
def track_points(d,f,least=26,worst=.8):
    o=np.cumsum(np.r_[0,d['fn']]); r=[]
    for j in range(len(d['fs'])):
        if d['fn'][j]<least or d['fR'][j]>worst: continue
        q=d['fP'][o[j]:o[j+1]]; x,z=d['fXZ'][j]; n=(d['fs'][j]+np.arange(len(q)))%len(f); sp_=np.ptp(f[n]); 
        if sp_<30: continue
        r.append((x,q[:,1].mean(),z,d['fR'][j],sp_))
    return np.array(r)
def mark_points(d,f,cfg):
    if cfg.get('tip_views'): cfg={**cfg,'nose_views':cfg['tip_views']}   # 広い鼻は、30度で小鼻が外に出る。鼻先の奥行きは45度だけで読む
    return _marks(d,f,cfg)
def _marks(d,f,cfg):  # 目印（iris・鼻・口の端・目の端など）を正面から左右へ追い、奥行き Z を出す。左右で対になる物はならす。返す: 名前 → (X,Y,Z)
    sys.path.insert(0,H+'/../check'); import relief,turn; F,_=turn.read(cfg['video']); F=F[:-1]; nm=list(cfg['marks']); p=np.array([cfg['marks'][n] for n in nm],float); T=relief.nose_views(relief.follow(F,d['a'],p),nm.index('nose'),d['a'],cfg); c=float(d['c']); o={}
    lo=min([abs(d['a'][int(v[0])]) for v in cfg['nose_views']])-1 if cfg.get('nose_views') else 8; kk=[i for i in T if 8<=abs(f[i])<=50]
    for j,n in enumerate(nm):
        k=[i for i in kk if abs(f[i])>=lo] if n=='nose' else kk; r=np.radians(f[k]); si,co=np.sin(r),np.cos(r)
        u=np.array([T[i][j,0] for i in k])-c; X=p[j,0]-c; w=np.ones(len(k))
        for _ in range(8): z=(w*(u-X*co)*si).sum()/(w*si*si).sum(); w=1/np.maximum(1,np.abs(u-X*co-z*si)/1.)
        o[n]=[X,p[j,1],z]
    for n in list(o):
        if n.endswith('L') and n[:-1]+'R' in o: q=n[:-1]+'R'; z=(o[n][2]+o[q][2])/2; o[n][2]=o[q][2]=z
    if 'nose' in o: o['nose'][0]=cfg['xc']   # 鼻の印は少し横に描いてあるが、立体では鼻すじの真ん中の高さとして使う
    for q,(X,y,z) in enumerate(cfg.get('wings',[])): o[f'wing{q}']=[X,y,z]   # 小鼻
    return o
def nose_shift(cp,sil,mk,cfg,Yg):  # ななめの絵の鼻は、横顔の鼻先より少し前にある。その差の一部だけ、鼻すじ全体をなめらかに前へ出す（一点だけ引くとトゲになる）
    x,yn,z=mk.pop('nose'); a,b,c_=cfg['nose_span']; q=(np.abs(cp[:,0]-cfg['xc'])<25)&(np.abs(cp[:,1]-yn)<8); zp=np.percentile(cp[q,2],8); dz=(z-zp)*cfg.get('nose_take',.6); win=lambda y: np.where(y<yn,np.clip((y-a)/(yn-a),0,1),np.clip((c_-y)/(c_-b),0,1)); sm=lambda t:t*t*(3-2*t); print('nose tip: profile',round(zp,1),'oblique landmarks',round(z,1),'→ forward',round(dz,1))
    cp=cp.copy(); n=np.abs(cp[:,0]-cfg['xc'])<30; cp[n,2]+=dz*sm(win(cp[n,1])); return cp,[(t,k,u+(dz*np.sin(t)*float(sm(win(Yg[k]))) if abs(np.degrees(t))>62 else 0)) for t,k,u in sil]
def fit(cp,tp,cfg,sil=None,mk=None):
    """r = 土台(角度, 高さ) + 鼻の高さ(高さ) × 細い山(角度)。左右対称。cp = 輪郭から出した点、tp = tracked points、sil = [(角度rad, 高さの番号, 輪郭 u)]"""
    Xc,Z0=cfg['xc'],cfg['z0']; Y=np.arange(*cfg['grid_y']); PH=np.r_[np.arange(0,16,1.5),np.arange(16,60,3),np.arange(60,cfg.get('phi_max',100)+1,4)]; n,m=len(Y),len(PH); K=n*m; idx=lambda i,j:i*m+j
    nw=np.interp(Y,*zip(*cfg['nose_w'])); bump=lambda x,i:np.where(np.abs(x)<nw[i],(1-(x/nw[i])**2)**2,0.)      # 鼻の山: 高さごとの半分の幅（画素）
    def rows(X,y,Z):
        x=np.abs(X-Xc); ph=np.degrees(np.arctan2(x,-(Z-Z0))); r=np.hypot(x,Z-Z0); i=np.clip((y-Y[0])/(Y[1]-Y[0]),0,n-1.001); i0=i.astype(int); b=i-i0; j0=np.clip(np.searchsorted(PH,ph,side='right')-1,0,m-2); a=np.clip((ph-PH[j0])/(PH[j0+1]-PH[j0]),0,1); ok=(ph<=PH[-1])&(y>=Y[0]-1)&(y<=Y[-1]+1); return ok,r,i0,b,j0,a,x
    def mat(X,y,Z):
        ok,r,i0,b,j0,a,x=rows(X,y,Z); q=np.where(ok)[0]; N=len(q); i0,b,j0,a,x=i0[q],b[q],j0[q],a[q],x[q]; w=[(1-b)*(1-a),(1-b)*a,b*(1-a),b*a,(1-b)*bump(x,i0),b*bump(x,i0+1)]; c=[idx(i0,j0),idx(i0,j0+1),idx(i0+1,j0),idx(i0+1,j0+1),K+i0,K+i0+1]; return sp.csr_matrix((np.concatenate(w),(np.tile(np.arange(N),6),np.concatenate(c))),shape=(N,K+n)),r[q]
    A1,R1=mat(cp[:,0],cp[:,1],cp[:,2]); A2,R2=mat(tp[:,0],tp[:,1],tp[:,2]); W1,W2=np.full(len(R1),cfg.get('w_contour',1.)),np.full(len(R2),cfg.get('w_point',1.))
    if mk is not None and len(mk): A2m,R2m=mat(mk[:,0],mk[:,1],mk[:,2]); A2=sp.vstack([A2,A2m]).tocsr(); R2=np.r_[R2,R2m]; W2=np.r_[W2,np.full(len(R2m),cfg.get('w_mark',8.))]
    S=[]; sc=cfg.get('smooth',[1.,1.]); soft=np.interp(Y,*zip(*cfg.get('soft',[[0,1.],[9999,1.]])))   # soft: 口の高さなど、細かい形を許す所は小さく
    for i in range(n):
        for j in range(1,m-1): h0,h1=PH[j]-PH[j-1],PH[j+1]-PH[j]; k=sc[0]*9*soft[i]; S.append(((idx(i,j-1),k*2/(h0*(h0+h1))),(idx(i,j),-k*2/(h0*h1)),(idx(i,j+1),k*2/(h1*(h0+h1)))))
        S.append(((idx(i,0),4.),(idx(i,1),-4.)))
    for i in range(1,n-1):
        for j in range(m): k=sc[1]*soft[i]; S.append(((idx(i-1,j),k),(idx(i,j),-2*k),(idx(i+1,j),k)))
        S.append(((K+i-1,.25),(K+i,-.5),(K+i+1,.25)))
    for i in range(n): S.append(((K+i,cfg.get('nose_pen',.004) if nw[i]>1 else 10.),))
    r_=[];c_=[];v_=[]
    for q,t in enumerate(S):
        for c,v in t: r_.append(q);c_.append(c);v_.append(v)
    D=sp.csr_matrix((v_,(r_,c_)),shape=(len(S),K+n)); DD=D.T@D*cfg.get('lam',6.)+sp.eye(K+n)*1e-6; ph=np.radians(np.r_[-PH[:0:-1],PH])
    def surf(x):
        g=x[:K].reshape(n,m); h=x[K:]; r=g.copy()
        for _ in range(3): X=r*np.sin(np.radians(PH)); r=g+h[:,None]*np.stack([bump(X[i],i) for i in range(n)])
        full=np.hstack([r[:,:0:-1],r]); return np.stack([Xc+full*np.sin(ph),np.repeat(Y[:,None],len(ph),1).astype(float),Z0-full*np.cos(ph)],-1),r
    def solve(As,Rs,Ws,it=10,hub=1.2):
        A=sp.vstack(As).tocsr(); R=np.concatenate(Rs); W0=np.concatenate(Ws); w=W0.copy()
        for _ in range(it): x=spsolve((A.T@sp.diags(w**2)@A+DD).tocsc(),A.T@(w**2*R)); e=np.abs(A@x-R); w=np.where(W0>4,W0,W0/np.maximum(1,e/hub)**.75)
        return x
    x=solve([A1,A2],[R1,R2],[W1,W2])
    for t in range(cfg.get('sil_iter',12) if sil is not None else 0):   # 輪郭に直接合わせる: いちばん外の点が、読んだ輪郭に来るように
        P,r=surf(x); X=[];Yq=[];Z=[]
        for a,i,c in sil:
            u=P[i,:,0]*np.cos(a)+P[i,:,2]*np.sin(a); j=int(np.argmin(u) if a>0 else np.argmax(u)); dv=np.array([np.cos(a),np.sin(a)]); f_=ph[j]; e=np.array([np.sin(f_),-np.cos(f_)]); den=e@dv; full=np.hypot(P[i,j,0]-Xc,P[i,j,2]-Z0); 
            if abs(den)<.25: continue
            q=full+(c-u[j])/den*.7; X.append(Xc+q*e[0]); Yq.append(Y[i]); Z.append(Z0+q*e[1])
        A3,R3=mat(np.array(X),np.array(Yq,float),np.array(Z)); x=solve([A1,A2,A3],[R1,R2,R3],[W1*.3,W2,np.full(len(R3),cfg.get('w_sil',1.))],it=5)
    P,r=surf(x); return Y,np.degrees(ph),P,x
def sil_rows(d,f,Y,cfg):  # コマごとの輪郭を、面の高さの刻みで読む
    o=[]; C,yy=d['C'],d['Y']
    for i in range(len(f)):
        if not 10<abs(f[i])<97: continue
        for k,y in enumerate(Y):
            if not cfg['contour_y'][0]<=y<cfg['contour_y'][1]: continue
            j=np.abs(yy-y)<=1; v=C[i][j]; v=v[np.isfinite(v)]
            if len(v): o.append((np.radians(f[i]),k,float(np.median(v))))
    return o
def silhouette(P,a): r=np.radians(a); u=P[...,0]*np.cos(r)+P[...,2]*np.sin(r); return u.min(1) if a>0 else u.max(1)
if __name__=='__main__':
    d=dict(np.load(sys.argv[1])); cfg=json.load(open(sys.argv[2])); f=angle(d); cp=contour_points(d,f,np.arange(*cfg['contour_y'])); tp=track_points(d,f); Yg=np.arange(*cfg['grid_y']); mk=mark_points(d,f,cfg) if 'marks' in cfg else {}; print('landmark depth',{k_:round(float(v_[2]),1) for k_,v_ in mk.items()}); sil=sil_rows(d,f,Yg,cfg)
    if 'nose' in mk: cp,sil=nose_shift(cp,sil,mk,cfg,Yg)
    Y,ph,P,g=fit(cp,tp,cfg,sil,np.array(list(mk.values())) if mk else None); np.savez_compressed(sys.argv[3],P=P,Y=Y,ph=ph,cp=cp,tp=tp,f=f)
    e={}
    for v in (20,30,45,60,75,90,-20,-30,-45,-60,-75,-90):
        i=int(np.argmin(np.abs(f-v))); s=silhouette(P,f[i]); c=np.array([np.nanmedian(np.r_[np.nan,d['C'][i][np.abs(d['Y']-y)<=1]]) if np.isfinite(d['C'][i][np.abs(d['Y']-y)<=1]).any() else np.nan for y in Y]); k=np.isfinite(c)&(Y>=cfg['contour_y'][0])&(Y<cfg['contour_y'][1]); q=(s-c)[k]; e[v]=(round(float(np.abs(q).mean()),1),round(float(np.abs(q).max()),1),int(Y[k][np.abs(q).argmax()]))
    print('silhouette points',len(cp),'tracked points',len(tp),'| silhouette error (mean, max, height of max), in pixels',e)
    T=grid(len(Y),len(ph)); V=P.reshape(-1,3); t=[]; k=1.6; y0=Y[0]-10; h=int((Y[-1]-Y[0]+20)*k)
    for a in (0,30,45,60,90,-45): vw=View(V,T,a,-190 if a==0 else (-300 if a>0 else -80),y0,k,h,int(380*k)); im=vw.grey(); cv2.putText(im,str(a),(8,26),0,.8,(0,0,200),2); t.append(im)
    # 横の切り口
    pl=[]
    for y in cfg['cuts']:
        im=np.full((h,int(380*k),3),255,'uint8'); i=int(np.argmin(np.abs(Y-y))); m=lambda X,Z:(int((X-cfg['xc']+190)*k),int((Z-cfg['z0']+260)*k)); 
        for q in cp[np.abs(cp[:,1]-Y[i])<=4]: cv2.circle(im,m(q[0],q[2]),1,(255,150,0) if q[3]>0 else (0,150,0),-1)
        for q in tp[np.abs(tp[:,1]-Y[i])<=8]: cv2.circle(im,m(q[0],q[2]),2,(0,0,255),-1)
        c=np.array([m(*P[i,j][[0,2]]) for j in range(len(ph))]); cv2.polylines(im,[c],False,(0,0,0),1,cv2.LINE_AA); cv2.putText(im,f'y={Y[i]}',(8,26),0,.8,(0,0,0),2); pl.append(im)
    cv2.imwrite(sys.argv[3][:-4]+'.jpg',np.vstack([np.hstack(t),np.hstack(pl[:6])]),[1,90])
