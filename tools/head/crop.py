"""選ばれた絵から、頭の正方形の絵を切り出す: crop.py 絵 左 上 一辺 出力.png
左・上・一辺は元の絵の画素。絵の外にはみ出した分は、背景を折り返して足す。出力は 1440 四方"""
import sys, cv2
I = cv2.imread(sys.argv[1]); x, y, s = [int(float(v)) for v in sys.argv[2:5]]; h, w = I.shape[:2]; p = max(0, -x, -y, x + s - w, y + s - h)
if p > s // 4: sys.exit(f'不合格: はみ出しが {p} 画素。範囲を絵の中に寄せる')
J = cv2.copyMakeBorder(I, p, p, p, p, cv2.BORDER_REFLECT_101)[y + p:y + p + s, x + p:x + p + s]; cv2.imwrite(sys.argv[5], cv2.resize(J, (1440, 1440), interpolation=cv2.INTER_CUBIC if s < 1440 else cv2.INTER_AREA)); print('書いた', sys.argv[5], '足した外側', p, '画素')
