# 顔の中心線の小さな傾きを直した動画を作る。使い方: straighten.py 動画 前の出力フォルダー/read2.npz 出力.mp4
# 正面のコマで読んだ左右の輪郭の真ん中を、高さごとに直線で当てはめ、その分だけ各行を横へずらす（奥行きの向きでは効かないので、角度 a のコマでは cos a 倍）
import sys,os; H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H+'/lib')
import cv2,numpy as np,subprocess,turn
F,fps=turn.read(sys.argv[1]); d=np.load(sys.argv[2]); a=np.radians(np.r_[d['a'],0.]); f=d['front']; Y=d['Y']; m=(f[0]+f[1])/2; k=np.isfinite(m)&np.isfinite(f).all(0); p=np.polyfit(Y[k],m[k],1); h,w=F.shape[1:3]; print(f'Centerline tilt {np.degrees(np.arctan(p[0])):.2f}°; eye-level offset {np.polyval(p,Y[k][0]):.1f} px, chin offset {np.polyval(p,Y[k][-1]):.1f} px');
y,x=np.mgrid[:h,:w].astype('float32'); dx=np.polyval(p,np.clip(y,Y[0]-60,Y[-1]+20)).astype('float32'); t=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{w}x{h}','-r',str(fps),'-i','-','-c:v','libx264','-crf','6','-pix_fmt','yuv444p',sys.argv[3]],stdin=subprocess.PIPE)
for i in range(len(F)): t.stdin.write(cv2.remap(F[i],x+dx*np.float32(np.cos(a[min(i,len(a)-1)])),y,cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE).tobytes())
t.stdin.close(); t.wait(); cv2.imwrite(sys.argv[3][:-4]+'-front.png',cv2.remap(F[0],x+dx,y,cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE))
if len(sys.argv)>5:   # 目印も同じだけ動かした marks.json を書く: straighten.py 動画 read2.npz 出力.mp4 marks.json 新しいmarks.json
    import json; q=json.load(open(sys.argv[4])); D=lambda v:float(np.polyval(p,np.clip(v,Y[0]-60,Y[-1]+20)))
    for n in ('irisL','irisR','eyeInL','eyeInR','eyeOutL','eyeOutR','mouthL','mouthR'): q[n][0]=round(q[n][0]-D(q[n][1]),1)
    q['nose_views']=[[int(i),round(u-D(v)*float(np.cos(a[int(i)])),1),v] for i,u,v in q['nose_views']]; q['video']=os.path.abspath(sys.argv[3]); json.dump(q,open(sys.argv[5],'w'),ensure_ascii=False)
