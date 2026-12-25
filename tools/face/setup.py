# 目印から、顔の立体を読む設定を作る。使い方: setup.py marks.json 出力.json
# marks.json（動画の最初のコマ、720四方の画素）: {"video": 絶対パス, "irisL":[x,y], "irisR", "eyeInL","eyeInR","eyeOutL","eyeOutR", "nose"（鼻の線のあたり）, "nose_tip_y"（横顔で、鼻がいちばん前へ出ている高さ）, "mouthL","mouthR", "chin_y"（あごの線の高さ）, "skin_rb"（省略可。赤−青の差がこれより大きい所を肌とみなす。省けば、ほおの色から決める）}
import sys,json,cv2,numpy as np
m=json.load(open(sys.argv[1])); eye=(m['irisL'][1]+m['irisR'][1])/2; mouth=(m['mouthL'][1]+m['mouthR'][1])/2; tip=m['nose_tip_y']; chin=m['chin_y']; A=[(0,0),(324,eye),(392,tip),(428,mouth),(506,chin)]; A.append((720,chin+(720-506)*(chin-eye)/(506-324)))
def M(v):
    for (a,b),(c,d) in zip(A,A[1:]):
        if a<=v<=c: return b+(v-a)*(d-b)/(c-a)
k=((m['eyeOutL'][0]-m['eyeOutR'][0]))/(469.8-246.5); I=lambda v:int(round(M(v))); c=360; g0=I(282)//2*2; g1=I(507)//2*2+1
xc0=(m['irisL'][0]+m['irisR'][0])/2; m['nose']=[xc0,m['nose_y']] if 'nose_views' in m else m['nose']; mk={n:m[n] for n in ('irisL','irisR','nose','mouthL','mouthR','eyeInL','eyeInR','eyeOutL','eyeOutR')}; S=lambda T:[[round(M(y),1),w] for y,w in T]
f=cv2.VideoCapture(m['video']).read()[1].astype(int); q=[f[int(eye*.35+mouth*.65)-8:int(eye*.35+mouth*.65)+9,int(m[n][0])-8:int(m[n][0])+9] for n in ('irisL','irisR')]+[f[int(tip)-6:int(tip)+7,int(xc0)+d-6:int(xc0)+d+7] for d in (-26,26)]; rb=m.get('skin_rb') or int(min(40,.7*min(np.median(v[...,2]-v[...,0]) for v in q))); print('Skin threshold (red minus blue)',rb)
base=dict(chin=m['chin_y'],**{n:m[n] for n in ('bg_edge','tip_views','wings') if n in m},video=m['video'],**({'nose_views':m['nose_views']} if 'nose_views' in m else {}),marks=mk,ymap=[[a,round(b,2)] for a,b in A],wscale=round(k,3),xc=round((m['irisL'][0]+m['irisR'][0])/2-c,1) if abs((m['irisL'][0]+m['irisR'][0])/2-c)<12 else 0.,z0=-80*k,grid_y=[g0,g1,2],phi_max=100,cuts=[I(v) for v in (305,324,365,392,428,470)],lam=4.,nose_pen=.004,nose_span=[I(312),I(378),I(404)],
 skin=[rb,150],rows=[I(322),I(506)],nose_y=I(392),eye_top=I(296),front_box=[int(c-102*k),I(250),int(c+102*k),I(506)],pins={'0':0.},view=[I(215),I(540)])
one=dict(base,contour_y=[I(350),I(498),2],smooth=[1.,1.5],nose_take=1.,w_mark=8,nose_w=[[y,round(w*k,1)] for y,w in S([(280,.5),(295,4.3),(318,6.5),(346,9.4),(366,13.7),(381,15.8),(391,13.7),(400,7.2),(406,.5),(530,.5)])],soft=S([(280,5),(339,5),(353,3),(393,3),(405,1),(415,.6),(463,.6),(484,1),(530,1)]))
two=dict(base,contour_y=[I(306),I(500),2],smooth=[1.,1.5],nose_take=.8,w_mark=5,mark_w=dict(iris=1,eyeIn=1,eyeOut=1,mouth=0),sil_iter=8,nose_w=[[y,round(w*k,1)] for y,w in S([(280,.5),(322,.5),(334,8),(346,13),(366,19),(381,22),(391,19),(400,10),(407,.5),(530,.5)])],soft=S([(280,5),(339,5),(352,3),(393,3),(405,2),(415,1.5),(463,1.5),(484,1.2),(530,1.2)]))
if 'nose_width' in m:   # 正面の絵の、小鼻のはしからはしまでの幅（720四方の画素）。鼻の山は、はしの手前でほおとつながるので、少し広く取る
    f=m['nose_width']/2/.8/(22*k); print('Nose width factor',round(f,2))
    for t in (one,two): t['nose_half']=round(max(20.,m['nose_width']*.55),1); t['nose_w']=[[y,round(max(w*f,.5),1)] for y,w in t['nose_w']]
json.dump(dict(read=dict(base,contour_y=one['contour_y']),one=one,two=two),open(sys.argv[2],'w'),indent=1); print('Wrote configuration',sys.argv[2],'face width scale',round(k,3))
