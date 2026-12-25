# 顔の外の線を、あごから上へたどって読み直す。色で肌を選ばないので、ほおの白い光や口で切れない。使い方: trace.py 読み取り.npz いまの面.npz 設定.json 出力.npz [見る絵.jpg]
# いまの面の輪郭は「だいたいこのあたり」の目安にだけ使う（目安から離れるほど少し損、線からはずれると大きく損）
import sys,os,json; H=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[H+'/../lib',H]
import cv2,numpy as np,turn
def trace(g,Y,pred,s,R=22,step=3,far=None):  # g = 明るさの絵。s=-1 なら左の輪郭。返す: 行ごとの線の内がわの端（小数）と、線の強さ
    n=len(Y); D=np.arange(-R,R+1); E=np.zeros((n,len(D))); X=np.round(pred).astype(int)[:,None]+D[None]; W=g.shape[1]; gx=lambda o:g[Y[:,None],np.clip(X-s*o,0,W-1)]  # o>0 は内がわ
    lit=np.minimum(np.minimum(gx(2),gx(3)),gx(4)); dark=np.minimum(gx(-1),gx(-2)); E=np.clip(lit-dark,0,70)*(lit>150); w=far if far is not None else np.full(n,.0045); cost=(70-E)/70+w[:,None]*D[None]**2/ (R/10)
    B=np.zeros((n,len(D)),int); C=cost[-1].copy(); 
    for i in range(n-2,-1,-1):   # 下（あご）から上へ
        best=np.full(len(D),1e9); arg=np.zeros(len(D),int); sh=int(X[i,0]-X[i+1,0])
        for q in range(-step,step+1):  # 前の行との差
            j=np.arange(len(D))+sh+q; ok=(j>=0)&(j<len(D)); v=np.where(ok,C[np.clip(j,0,len(D)-1)],1e9)+.10*abs(q); m=v<best; best[m]=v[m]; arg[m]=np.clip(j,0,len(D)-1)[m]
        B[i]=arg; C=cost[i]+best
    k=np.zeros(n,int); k[0]=C.argmin()
    for i in range(n-1): k[i+1]=B[i,k[i]]
    o=np.full(n,np.nan); e=E[np.arange(n),k]
    for i in range(n):  # 肌と線の中間の明るさになる所
        x=X[i,k[i]]; row=g[Y[i]]; a=np.median([row[int(np.clip(x-s*q,0,W-1))] for q in (3,4,5)]); z=[row[int(np.clip(x+s*q,0,W-1))] for q in range(0,4)]; m=min(z); h=(a+m)/2; j=x-s*3
        for _ in range(8):
            if not (0<=j+s<W and row[j+s]>h): break
            j+=s
        p,q=row[j],row[int(np.clip(j+s,0,W-1))]; o[i]=j+s*np.clip((p-h)/max(p-q,1e-6),0,1)
    o[e<22]=np.nan; return o,e
def run(d,m,cfg):
    M=lambda v:np.interp(v,*zip(*cfg.get('ymap',[[0,0],[720,720]]))); I=lambda v:int(round(float(M(v)))); wk=cfg.get('wscale',1.)
    F,_=turn.read(cfg['video']); F=F[:-1]; G=np.array([cv2.GaussianBlur(cv2.cvtColor(f,cv2.COLOR_BGR2GRAY),(0,0),.6) for f in F]).astype('float32'); f=m['f']; c=float(d['c']); Y=np.arange(I(296),I(506)); C=np.full((len(f),len(Y)),np.nan); P,PY=m['P'],m['Y']; t=m['t'] if 't' in m else np.zeros(len(f))
    for i,a in enumerate(f):
        if not 10<abs(a)<102: continue
        r=np.radians(a); u=P[...,0]*np.cos(r)+P[...,2]*np.sin(r); s=-1 if a>0 else 1; pr=np.interp(Y,PY,u.min(1) if a>0 else u.max(1))+c+t[i]; w=np.where(Y<I(350),.0008,.0045)   # 目より上は目安が当てにならない
        C[i],e=trace(G[i],Y,pr,s,far=w); top=I(350) if abs(a)<69 else I(304); C[i][(Y<top)|(Y>=I(500))]=np.nan
        lo=np.interp(abs(a),[10,30,45,60,100],[float(M(v)) for v in (488,494,496,498,499)]); C[i][Y>lo]=np.nan
    # 正面のコマ（|角度|<4）は、左右両方のあごの線を読む: FR[コマ] = [左, 右]
    FR={}; guess=lambda y:np.interp(y,[float(M(v)) for v in (350,400,425,450,470,485,495,501)],np.array([137,123,110,85,62,40,22,10])*wk)
    for i in np.flatnonzero(np.abs(f)<4):
        q=[]
        for s_ in (-1,1): pr=guess(Y)*s_+c+cfg.get('xc',-.5); o,e=trace(G[i],Y,pr,s_,far=np.full(len(Y),.002)); o[(Y<I(352))|(Y>=I(499))]=np.nan; q.append(o-c)
        FR[i]=np.array(q)
    if cfg.get('bg_edge'): import bgedge; B=bgedge.edges(F,d['a'],Y,cfg['chin']); q_=np.isfinite(B); C[q_]=B[q_]
    # コマの間で飛んだ所を捨てる
    q=C.copy()
    for i in range(len(f)):
        b=[C[(i+k)%len(f)] for k in range(-3,4)]
        with np.errstate(all='ignore'):
            import warnings; warnings.simplefilter('ignore'); mid=np.nanmedian(b,0)
        q[i][np.abs(C[i]-mid)>3.5]=np.nan
    return F,G,Y,q-c,FR
if __name__=='__main__':
    d=dict(np.load(sys.argv[1])); m=dict(np.load(sys.argv[2])); cfg=json.load(open(sys.argv[3])); F,G,Y,C,FR=run(d,m,cfg); d['Y'],d['C']=Y,C; d['front']=np.nanmedian(np.array(list(FR.values())),0); print('front jawline',{int(y):[round(float(v),1) for v in d['front'][:,y-Y[0]]] for y in range(Y[0]+56,Y[-1]-6,12)}); np.savez_compressed(sys.argv[4],**d); f=m['f']; k=np.isfinite(C); print('detection coverage',{v:round(float(k[np.abs(f-v)<4][:,(Y>=Y[0]+54)&(Y<Y[-1]-17)].mean()),2) for v in (20,30,45,60,75,90,-20,-30,-45,-60,-75,-90)})
