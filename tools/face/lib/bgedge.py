"""奥の輪郭を、背景の地との境で読む。ひげや影で肌の色が暗くても切れない。背景が平らな地の動画だけで使う。
返す: コマ×行の、線の内がわの端（画面のx、小数）。後ろが髪・えりの行は NaN"""
import cv2,numpy as np
INNER=2.0   # 背景との境から、描いた線の内がわの端までの太さ（720の画素）
def edges(F,a,Y,chin):
    N=len(F); W=F.shape[2]; O=np.full((N,len(Y)),np.nan)
    for i in range(N):
        if not 12<abs(a[i])<110: continue
        f=F[i].astype('float32'); b=np.median(np.r_[f[:20,:20].reshape(-1,3),f[:20,-20:].reshape(-1,3)],0); d=np.abs(cv2.GaussianBlur(f,(0,0),.7)-b).max(2); s=-1 if a[i]>0 else 1
        m=(d>40).astype('uint8'); m=cv2.morphologyEx(m,cv2.MORPH_OPEN,np.ones((3,3),'uint8'))
        for q,y in enumerate(Y):
            if y>chin-3: continue
            x=np.flatnonzero(m[y])
            if len(x)<30: continue
            e=int(x[0] if s<0 else x[-1]); r=range(5,17); p=np.array([f[y,int(np.clip(e-s*k,0,W-1))] for k in r]); rb=np.median(p[:,2]-p[:,0]); lum=np.median(p[:,2])
            if rb<28 or lum<125 or p[:,2].min()<60: continue   # 髪・えり
            j=e+s*3; D=lambda t:d[y,int(np.clip(t,0,W-1))]
            while D(j)<40 and abs(j-e)<8: j-=s
            t=(40-D(j+s))/max(D(j)-D(j+s),1e-6); O[i,q]=j+s*(1-np.clip(t,0,1))-s*INNER
        # 上下のつながりから飛んだ行（えり・髪の先）を捨てる
        v=O[i].copy(); k=np.isfinite(v)
        for q in np.flatnonzero(k):
            w=v[max(0,q-6):q+7]; w=w[np.isfinite(w)]
            if len(w)<7 or abs(np.median(w)-v[q])>5: O[i,q]=np.nan
    return O
