# 顔が平らになっていないかの検査。手本 = 一周動画の、左右30・45・60度のコマ。使い方: relief.py 読み取り.npz 面.npz 設定.json 出力.jpg
#  設定: video, marks{irisL,irisR,nose,mouthL,mouthR: 正面のコマでの [x,y]}, view[y0,y1]
#  目印（iris・鼻・口の端）を正面のコマから1コマずつ追い、面の上の同じ点が同じ所に来るかを見る
#  鼻の出方 = 両目のまん中（60度は手前のiris）から鼻までの横の長さ。どの向きでも手本の85%以上、左右をならして90〜112%。ほお = 奥の輪郭の差が平均3画素以下（1440の絵の画素で）
import os,sys,json,cv2,numpy as np
H=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[H+'/../lib',H+'/../face']
import turn; from draw import View,grid
def follow(F,a,p,lim=66):  # 正面から左右へ1コマずつ追う。返す {コマ: 目印×2}
    G=[cv2.cvtColor(f,cv2.COLOR_BGR2GRAY) for f in F]; N=len(F); k0=int(np.abs(a).argmin()); o={k0:np.array(p,'float32')}; e=dict(winSize=(25,25),maxLevel=2,criteria=(3,40,.005))
    for d in (1,-1):
        q=np.array(p,'float32'); k=k0; b=k0; qb=q.copy()
        while True:
            n=(k+d)%N
            if abs(a[n])>lim or n==k0: break
            x,_,_=cv2.calcOpticalFlowPyrLK(G[k],G[n],q.reshape(-1,1,2),None,**e); q=x.reshape(-1,2); k=n
            if abs(((k-b+N//2)%N)-N//2)>=6: y,_,_=cv2.calcOpticalFlowPyrLK(G[b],G[k],qb.reshape(-1,1,2),q.reshape(-1,1,2).copy(),flags=cv2.OPTFLOW_USE_INITIAL_FLOW,**e); y=y.reshape(-1,2); g=np.hypot(*(y-q).T)<3; q=np.where(g[:,None],y,q).astype('float32'); b,qb=k,q.copy()
            o[k]=q.copy()
    return o
def nose_views(T,j,a,cfg):  # 鼻先を、向きごとのコマで読んだ位置に置きかえる（鼻の線は向きで描く側が変わるので、点として追えない）。nose_views = [[コマ, x, y], ...]
    V=cfg.get('nose_views')
    if not V: return T
    q=sorted([(float(a[int(f)]),x,y) for f,x,y in V]+[(0.,*cfg['marks']['nose'])]); A,X,Y=map(np.array,zip(*q))
    for i in T: T[i][j]=[np.interp(a[i],A,X),np.interp(a[i],A,Y)]
    return T
def depth(P,Y,x,y):  # 正面から見た (x,y) の、面のいちばん手前の Z
    i=np.clip(np.interp(y,Y,np.arange(len(Y))),0,len(Y)-1.001); j=int(i); r=P[j]*(1-i+j)+P[j+1]*(i-j); X,Z=r[:,0],r[:,2]; s=np.flatnonzero((X[:-1]-x)*(X[1:]-x)<=0); return min(Z[t]+(x-X[t])/(X[t+1]-X[t]+1e-9)*(Z[t+1]-Z[t]) for t in s) if len(s) else np.nan
if __name__=='__main__':
    d=dict(np.load(sys.argv[1])); m=dict(np.load(sys.argv[2])); cfg=json.load(open(sys.argv[3])); F,_=turn.read(cfg['video']); F=F[:-1]; W=F.shape[2]; k=1440/W; a=m['f'] if 'f' in m else d['a']; tx=m['t'] if 't' in m else np.zeros(len(a)); P,Y,ph=m['P'],m['Y'],m['ph']; c=float(d['c']); nm=['irisL','irisR','nose','mouthL','mouthR']; p=np.array([cfg['marks'][n] for n in nm],float); T=nose_views(follow(F,d['a'],p),2,d['a'],cfg); Z=np.array([depth(P,Y,x-c,y) for x,y in p]); y0,y1=cfg['view']; bad=0; NS={}; rows=[]; tri=grid(len(Y),len(ph)); K=1.5
    print('Surface depth Z in 1440 px reference coordinates, measured from eye center',{n:round(float((z-Z[:2].mean())*k),1) for n,z in zip(nm,Z)})
    for v in (30,45,60,-30,-45,-60):
        i=min(T,key=lambda q:abs(a[q]-v)); r=np.radians(a[i]); ref=T[i][:,0]-c-tx[i]; mod=(p[:,0]-c)*np.cos(r)+Z*np.sin(r); s=1 if v>0 else -1; e=[0,1] if abs(v)<60 else ([0] if v>0 else [1]); rn,mn=ref[2],mod[2]
        J2=np.abs(Y-p[2,1])<=12*W/720; Q=P[J2].reshape(-1,3); Q=Q[np.abs(Q[:,0]-(p[0,0]+p[1,0]-2*c)/2)<cfg.get('nose_half',20*W/720)]; U_=Q[:,0]*np.cos(r)+Q[:,2]*np.sin(r); mn=U_.min() if s>0 else U_.max()  # 3Dの鼻先 = 鼻のまわりで、その向きでいちばん出ている所
        if abs(v)==60: J=np.abs(d['Y']-p[2,1])<=12*W/720; rn=(np.nanmin if s>0 else np.nanmax)(cv2.medianBlur(d['C'][i][J].astype('float32')[None],5))-tx[i]  # 60度では、鼻の印でなく輪郭の鼻先
        x,y=ref[e].mean()-rn,mod[e].mean()-mn; q=y/x; ok=q>=.85; bad+=not ok; NS.setdefault(abs(v),[]).append((x*s,y*s)); g=d['C'][i]-tx[i]; u=P[...,0]*np.cos(r)+P[...,2]*np.sin(r); sl=u.min(1) if v>0 else u.max(1); w=np.interp(d['Y'],Y,sl)-g; cy=cfg['contour_y']; w=w[np.isfinite(w)&(d['Y']>=(cy[0] if abs(v)<60 else p[2,1]))&(d['Y']<cy[1])]  # 60度の鼻より上は、読みが鼻すじの線になるので使わない（目の奥行きは目印で見ている）
        w=cv2.medianBlur(w.astype('float32')[None],5)[0]*k; o2=len(w)>0 and np.abs(w).mean()<=3; bad+=not o2
        print(f'{v:4d}° nose projection {y*k:6.1f} (reference {x*k:6.1f}, {q*100:3.0f}%){"" if ok else "×"}  cheek mean {np.abs(w).mean():.1f} max {np.abs(w).max():.1f}{"" if o2 else "×"}  landmark error '+' '.join(f'{n}{(b-c_)*k:+.1f}' for n,b,c_ in zip(nm,mod,ref)))
        f=F[i][y0:y1].copy(); vw=View(P.reshape(-1,3),tri,a[i],-c,y0,1.,y1-y0,W); gr=vw.grey()
        for im in (f,gr):
            for (xx,yy),mm in zip(T[i],mod): cv2.drawMarker(im,(int(xx),int(yy-y0)),(0,170,0),0,9,1); cv2.drawMarker(im,(int(mm+c+tx[i]),int(yy-y0)),(0,0,255),1,9,1)
        cv2.putText(f,str(v),(6,26),0,.8,(0,0,200),2); rows.append(np.vstack([f,gr]))
    for v,L in NS.items(): q=sum(y for _,y in L)/sum(x for x,_ in L); ok=.90<=q<=1.12; bad+=not ok; print(f'Nose projection at {v}°, left/right average {q*100:.0f}%{"" if ok else " ×"}')
    print('PASS' if not bad else f'FAIL: {bad} checks'); cv2.imwrite(sys.argv[4],cv2.resize(np.hstack(rows),None,fx=.5,fy=.5,interpolation=cv2.INTER_AREA),[1,92])
