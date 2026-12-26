"""VRM の中の絵を WebP にして、ファイルを軽くする: webp.py 入.vrm 出.vrm [画質 0〜100、既定 90]
EXT_texture_webp を読める所（three.js など、ブラウザーのゲーム）だけで使う。Unity などへ渡す版には使わない"""
import sys, json, struct, cv2, numpy as np
if len(sys.argv) < 3 or sys.argv[1] == sys.argv[2]: sys.exit(__doc__)
b=open(sys.argv[1],'rb').read(); n=struct.unpack('<I',b[12:16])[0]; g=json.loads(b[20:20+n]); B=b[28+n:]; Q=int(sys.argv[3]) if len(sys.argv)>3 else 90; new={}
for im in g['images']:
    v=g['bufferViews'][im['bufferView']]; raw=B[v.get('byteOffset',0):][:v['byteLength']]
    if im['mimeType']=='image/webp': continue
    x=cv2.imdecode(np.frombuffer(raw,'u1'),-1); w=cv2.imencode('.webp',x,[cv2.IMWRITE_WEBP_QUALITY,Q])[1].tobytes()
    if len(w)<len(raw): new[im['bufferView']]=w; im['mimeType']='image/webp'
out=bytearray()
for i,v in enumerate(g['bufferViews']):
    d=new.get(i) or B[v.get('byteOffset',0):][:v['byteLength']]; out+=b'\0'*(-len(out)%4); v['byteOffset']=len(out); v['byteLength']=len(d); out+=d
out+=b'\0'*(-len(out)%4); g['buffers'][0]['byteLength']=len(out)
for t in g['textures']:
    s=t.get('source')
    if s is not None and g['images'][s]['mimeType']=='image/webp': t['extensions']={**t.get('extensions',{}),'EXT_texture_webp':dict(source=s)}; del t['source']
for k in ('extensionsUsed','extensionsRequired'): g[k]=sorted(set(g.get(k,[]))|{'EXT_texture_webp'})
j=json.dumps(g,separators=(',',':'),ensure_ascii=False).encode(); j+=b' '*(-len(j)%4); open(sys.argv[2],'wb').write(struct.pack('<4sII',b'glTF',2,28+len(j)+len(out))+struct.pack('<I4s',len(j),b'JSON')+j+struct.pack('<I4s',len(out),b'BIN\0')+bytes(out)); print(len(b)//1000,'→',(28+len(j)+len(out))//1000,'KB')
