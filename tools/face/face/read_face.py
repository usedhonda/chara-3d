# 一周動画から顔の立体を読む（1）: 奥のほおの輪郭（コマ×高さ）と、顔の中の点の奥行き。使い方: read_face.py 設定.json 出力.npz
# 座標: u = 画面の横 - 回る中心。X = 正面の絵の横（本人の左が＋）、Z = 奥が＋（前が−）。a = 向き（＋で本人の左が手前）。 u = X cos a + Z sin a
import sys,os,json,time; H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H+'/../lib')
import cv2,numpy as np,turn,cam
def ground(f,tol=14):  # 画面のふちとつながる地の色。紙の地は肌と色が近いので、色だけでは分けられない
    s=f.shape[1]//24; b=np.median(np.r_[f[:s,:s].reshape(-1,3),f[:s,-s:].reshape(-1,3)],0); k=(np.abs(cv2.GaussianBlur(f,(0,0),1.).astype(int)-b).max(2)<tol).astype('uint8'); n,l=cv2.connectedComponents(k,connectivity=4); r=np.unique(np.r_[l[0],l[-1],l[:,0],l[:,-1]]); return cv2.dilate(np.isin(l,r[r>0]).astype('uint8'),np.ones((5,5),'uint8'))>0
def skin(f,t): g=f.astype(int); k=(g[...,2]-g[...,0]>t[0])&(g[...,2]>t[1]); return k&~ground(f) if t[0]<40 else k      # 赤と青の差、明るさ
def face_mask(f,t,cy,s):  # 顔の肌のかたまり = 鼻の高さで、いちばん奥（s の側）にある、広い肌
    k=skin(f,t).astype('uint8'); k=cv2.morphologyEx(k,cv2.MORPH_OPEN,np.ones((3,3),'uint8')); n,l,st,c=cv2.connectedComponentsWithStats(k); best=None; big=max([st[i][4] for i in range(1,n) if (l[cy-12:cy+13]==i).any()] or [0])   # 髪のすき間に残った地を、顔と取り違えない
    for i in range(1,n):
        if st[i][4]<max(900,.25*big): continue
        x=np.flatnonzero((l[cy-12:cy+13]==i).any(0))
        if len(x) and (best is None or s*x[0 if s<0 else -1]>best[0]): best=(s*x[0 if s<0 else -1],i)
    return (l==best[1]) if best else np.zeros(k.shape,bool)
def edge(row,x,step):  # 肌の端（肌と線の中間の明るさになる所）を、小数の画素で
    g=row.astype(float); a=np.median([g[int(np.clip(x-step*k,0,len(g)-1))] for k in range(2,6)]); i=x; m=g[x]
    for k in range(0,7):
        j=x+step*k
        if j<0 or j>=len(g): return None
        if g[j]<m: m,i=g[j],j
    if a-m<18: return None   # 線が無い
    h=(a+m)/2; j=x-step*2
    while 0<=j+step<len(g) and g[j+step]>h: j+=step
    p,q=g[j],g[j+step]; return j+step*(p-h)/max(p-q,1e-6)
def read(cfg):
    F,fps=turn.read(cfg['video']); F=F[:-1]; N,Hh,W=F.shape[:3]; o=cam.video(F,{int(k):v for k,v in cfg.get('pins',{'0':0.}).items()}); a=(o['a']+180)%360-180; c=W/2; y0,y1=cfg['rows']; Y=np.arange(y0,y1); C=np.full((N,len(Y)),np.nan); K=np.zeros((N,Hh,W),bool); G=np.array([cv2.cvtColor(f,cv2.COLOR_BGR2GRAY) for f in F])
    for i in range(N):
        if not 8<abs(a[i])<110: continue
        s=-1 if a[i]>0 else 1; m=face_mask(F[i],cfg['skin'],cfg['nose_y'],s); K[i]=m
        for q,y in enumerate(Y):
            x=np.flatnonzero(m[y])
            if len(x)<4: continue
            e=edge(G[i][y],int(x[0] if s<0 else x[-1]),s)
            if e is not None: C[i,q]=e-c
    if cfg.get('bg_edge'): import bgedge; B=bgedge.edges(F,a,Y,cfg['chin']); q=np.isfinite(B); d_=(B-c-C)[q&np.isfinite(C)]; print('background edge rows',int(q.sum()),'offset to skin edge',np.round(np.percentile(d_*np.sign(1),[10,50,90]),2)); C[q]=(B-c)[q]
    return dict(F=F,a=a,o=o,Y=Y,C=C,c=c,G=G,K=K)
def face_angle(d,cfg,lim=80):  # 顔の中の点だけで求めた、顔の本当の角度。顔の外（髪・耳・首）の点は使わない
    a,c=d['a'],d['c']; N=len(a); box=cfg['front_box']; keep=[]; G=d['G']; M=np.zeros_like(d['K'])
    for i in range(N):
        if abs(a[i])>lim: continue
        r=np.radians(a[i]); m=d['K'][i] if d['K'][i].any() else face_mask_front(d['F'][i],cfg)
        h=cv2.morphologyEx(m.astype('uint8'),cv2.MORPH_CLOSE,np.ones((41,41),'uint8')); h=cv2.erode(h,np.ones((5,5),'uint8')); h[:cfg['eye_top']]=0; M[i]=h>0
    tr=cam.tracks(G,M,every=4,reach=90,n=300,fb=.4); tr=[(s,p) for s,p in tr if abs(a[s])<=lim]; W=G.shape[2]; a0=a.copy(); a0=np.unwrap(np.radians(a0)); a0=np.degrees(a0-a0[0]); q,XZ,R=cam.solve(tr,N,W,{0:0.},a0,smooth=.02); return (q+180)%360-180,XZ,R,tr
def face_mask_front(f,cfg):
    k=skin(f,cfg['skin']).astype('uint8'); n,l,st,c=cv2.connectedComponentsWithStats(k); y,x=cfg['nose_y'],f.shape[1]//2; w=[(l[y-15:y+16,x-25:x+26]==i).sum() for i in range(1,n)]; return l==1+int(np.argmax(w))
if __name__=='__main__':
    cfg=json.load(open(sys.argv[1])); t=time.time(); d=read(cfg); o=d['o']; fa,fXZ,fR,ftr=face_angle(d,cfg); print('facial points',len(ftr),'median error',round(float(np.median(fR)),2),'overall angle → face-only angle',{v:round(float(fa[int(np.argmin(np.abs(d['a']-v)))]),1) for v in (15,30,45,60,75,-15,-30,-45,-60,-75)})
    np.savez_compressed(sys.argv[2],a=d['a'],Y=d['Y'],C=d['C'],c=d['c'],XZ=o['XZ'],R=o['R'],s=np.array([s for s,_ in o['tr']]),n=np.array([len(p) for _,p in o['tr']]),P=np.concatenate([p for _,p in o['tr']]),fa=fa,fXZ=fXZ,fR=fR,fs=np.array([s for s,_ in ftr]),fn=np.array([len(p) for _,p in ftr]),fP=np.concatenate([p for _,p in ftr]))
    k=np.isfinite(d['C']); print('frames',len(d['a']),'silhouette detection coverage',{f'{v}°':round(float(k[np.abs(d['a']-v)<4].mean()),2) for v in (20,30,45,60,75,90,-20,-30,-45,-60,-75,-90)},round(time.time()-t,1),'s')
    r=[]
    for v in cfg.get('show',[15,30,45,60,75,90,-15,-30,-45,-60,-75,-90]):
        i=int(np.argmin(np.abs(d['a']-v))); f=d['F'][i].copy(); f=cv2.resize(f,None,fx=2,fy=2,interpolation=cv2.INTER_CUBIC)
        for q,y in enumerate(d['Y']):
            if k[i,q]: cv2.circle(f,(int(round((d['C'][i,q]+d['c'])*2)),int(y*2)),1,(255,0,0),-1)
        y0,y1=d['Y'][0]-60,d['Y'][-1]+30; vx=cfg['view'] if d['a'][i]>0 else [2*d['c']-cfg['view'][1],2*d['c']-cfg['view'][0]]; f=f[y0*2:y1*2,int(vx[0]*2):int(vx[1]*2)]; cv2.putText(f,f'{d["a"][i]:.0f} f{i}',(6,26),0,.8,(0,0,200),2); r.append(f)
    n=len(r)//2; cv2.imwrite(sys.argv[2][:-4]+'.jpg',cv2.resize(np.vstack([np.hstack(r[:n]),np.hstack(r[n:])]),None,fx=.6,fy=.6,interpolation=cv2.INTER_AREA),[1,90])
