# 絵の一部を拡大し、元の絵の座標の目盛りを付ける。marks.json を渡すと、読んだ点と線を重ねる
# 使い方: zoom.py 絵 左 上 幅 高さ 出力.png [marks.json]
import sys,json,cv2,numpy as np
im=cv2.imread(sys.argv[1]); x,y,w,h=map(int,sys.argv[2:6]); k=max(2,min(12,1200//max(w,h))); c=cv2.resize(im[y:y+h,x:x+w],None,fx=k,fy=k,interpolation=cv2.INTER_CUBIC)
st=10 if w<=260 else 50
for v in range((x+st-1)//st*st,x+w,st):
    X=(v-x)*k+k//2; cv2.line(c,(X,0),(X,c.shape[0]),(255,120,0) if v%50==0 else (225,205,170),1)
    if v%50==0 or st==10 and v%20==0: cv2.putText(c,str(v),(X+2,12),0,.42,(200,0,0),1,cv2.LINE_AA)
for v in range((y+st-1)//st*st,y+h,st):
    Y=(v-y)*k+k//2; cv2.line(c,(0,Y),(c.shape[1],Y),(255,120,0) if v%50==0 else (225,205,170),1)
    if v%50==0 or st==10 and v%20==0: cv2.putText(c,str(v),(2,Y-2),0,.42,(200,0,0),1,cv2.LINE_AA)
if len(sys.argv)>7:
    m=json.load(open(sys.argv[7])); q=lambda p:(int((p[0]-x+.5)*k),int((p[1]-y+.5)*k))
    for n,p in m['points'].items(): cv2.drawMarker(c,q(p),(0,0,255),0,16,2); cv2.putText(c,n,(q(p)[0]+6,q(p)[1]-6),0,.45,(0,0,255),1,cv2.LINE_AA)
    for n,P in m['outlines'].items(): cv2.polylines(c,[np.array([q(p) for p in P])],True,(0,170,0),2,cv2.LINE_AA)
cv2.imwrite(sys.argv[6],c)
