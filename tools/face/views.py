# 決まった向きのコマを、大きく切り出す（目盛りは元のコマの座標）。使い方: views.py 動画 出力フォルダー [角度 ...]
import sys,os; H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,H+'/lib')
import cv2,numpy as np,turn,cam
F,_=turn.read(sys.argv[1]); F=F[:-1]; o=cam.video(F,{0:0.}); a=(o['a']+180)%360-180; O=sys.argv[2]; os.makedirs(O,exist_ok=True)
for v in [float(x) for x in sys.argv[3:]] or [30,45,-30,-45,85,-85]:
    i=int(np.argmin(np.abs(a-v))); cv2.imwrite(f'{O}/view_{v:+.0f}_f{i}.png',F[i]); print(f'{v:+.0f}° = frame {i} → {O}/view_{v:+.0f}_f{i}.png')
