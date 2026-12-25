# 1 絵をそろえる

目的: 3Dの元になる、正面の絵を1枚決める。ここで決めた正面の顔は、最後まで描き直さない。
担当: 絵を持っている本人。無ければ、画像を作れる AI が描き、**選ぶのは本人。** 選ばれるまで先へ進まない。

**要る絵はこの1枚だけ。** 横と後ろは、段階2の一周動画から取る。横や後ろの静止画は作らなくてよい。

## 対応している形

髪: あごから肩までの、下ろした髪。服: えり付きシャツ、胸当て付きエプロン、ズボン、平らな靴。
対応していない: めがね、帽子、結んだ長い髪、獣の耳、スカートだけの服、しっぽ、エプロンのない服。これらは道具を足さないと作れない。始める前に本人へ伝え、足すなら `08-extend.md`（上位モデルの仕事）。
頭だけ（段階2〜4）なら、髪の形が合っていれば、服に関係なく作れる。

## 作る物

| 絵 | 決まり |
|---|---|
| 選ばれた1枚 | まっすぐ正面を向いた、「胸から上の大きなアップ」と「全身の立ち姿」。1枚に並べてあるのがいちばんよい。全身だけの絵なら、頭の高さが600画素はほしい（小さいと、貼った顔がぼける） |
| `in/front.png` 正面の全身 | 縦長 1024×1536。まっすぐ立ち、腕は体から少し離して下ろす。手は空。頭から靴底まで入る |
| `in/face.png` 正面の頭 | 選ばれたアップから `crop.py` で切り出す。描き直さない |

横（`in/side.png`）と後ろ（`in/back.png`）は、段階2で作る。

## 手順

1. もう絵があれば2へ。無ければ、候補を3〜4案作る。指示文の要点（どれも外さない）:
   - 真正面、首も頭も傾けない、両目は同じ高さ、目は開けてこちらを見る、**口は閉じてほほえむ**
   - 全身は、足を肩幅に開き、両腕を体から少し離して下ろし、手は空
   - 光は平らで、強い影を付けない。背景は無地の薄いクリーム色だけ
   - 描かない物: 文字、ロゴ、枠、小物、ほかの人物
   - 服の部品は「どこに・いくつ・左右どちら」まで書く
2. 本人に見せて、1つ選んでもらう。直しが入ったら作り直して、もう一度選んでもらう。
3. 頭を切り出す: `$PY $S/tools/head/crop.py 選ばれた絵.png 左 上 一辺 $W/in/face.png`
   - 目安（出力 1440 四方の中で）: 頭のてっぺんは上から3〜5%、あごは68%前後、**両目の真ん中が横の真ん中（720±10）**、両目の間隔は横幅の約2割。首・えり・肩の一部まで入れる。
   - 測り方: 選ばれた絵を `$PY -I $S/tools/face/zoom.py 絵 左 上 幅 高さ 出力.png` で拡大し、髪のてっぺんの y、あごの線のいちばん下の y、左右の黒目それぞれの左右のはしを読む（はしの真ん中が、黒目の中心）。丸を自動で探す道具は、前髪やまつ毛にずれるので使わない。
     一辺 = （あごの y − てっぺんの y）÷ 0.64、左 = 両目の真ん中の x − 一辺÷2、上 = てっぺんの y − 一辺×0.04。
   - 絵の外にはみ出した分は、ふちを折り返して足す。上へ出しすぎると髪が写りこむ。横に隣の絵が入る時は、一辺を少し小さくする。切り出したら開いて見る。
4. 正面の全身を `$W/in/front.png` に置く。選ばれた1枚に全身が入っていれば、その部分を切り出すだけ。切り出した所に、隣の絵の切れはしが残っていてもよい（段階2の `first.py` が消す）。
5. 全身がどこにも無い時だけ、下の「正面」の指示文で1枚作り、本人に見せて選んでもらう。**頭でっかちになっていないかを測る**: 髪のてっぺんから靴底までを、髪のてっぺんからあごまでで割る。大人の体つきなら6〜7。5なら作り直す。

## 全身の絵の指示文（全身が無い時の「正面」と、動画を使えない時の予備）

**真横と真後ろの指示文は、一周動画が使えない時だけの予備。** 動画から取るほうが、3枚の体つきがそろう。静止画で描かせるなら、参照を渡せる画像 AI を使う。顔のアップだけを渡して全身を描かせると、頭が大きいまま5頭身になった（割合を数字で書いても直らなかった）。

`{ }` を埋めて、囲みの中だけを送る。服は絵を拡大して見て、「どこに・いくつ・左右どちら」まで書く。**向きごとに、見える物だけを書く**（前のボタンや結び目を、後ろの指示文に書かない。書くと後ろにも描かれる）。

正面（参照: 選ばれた絵）
```
Draw one single full-body standing picture of the character in the attached picture. Draw only ONE figure, from the top of the head to the soles of the shoes, all inside the frame with a small margin. Do not draw a close-up.
Same character, same face, same hair with the same bangs and parting, same outfit, same proportions. Exact front view, orthographic view, no perspective, standing perfectly upright, head and neck not tilted, both eyes at the same height, eyes open looking at the viewer, closed mouth with a gentle smile. Feet flat, about shoulder-width apart. Both arms straight down slightly away from the body, relaxed open hands with five fingers, hands empty.
{正面から見える服の部品}
Same soft outlines, same shading, flat even light, plain flat cream background, no floor shadow, no text, no logo, no frame, no props, no other people. 1024x1536.
```

真横（参照: 正面の全身）
```
Full side profile of the same character, showing her LEFT side, nose pointing to the LEFT edge of the picture. Same outfit, same proportions, same height in the frame. Orthographic view, no perspective, standing perfectly upright, both feet flat, one exactly behind the other, near arm hanging straight down at her side, relaxed open hand, hands empty. The front and back outlines of the torso, the hem and the heel and toe of the shoe are clearly visible.
{横から見える服の部品}
Same soft outlines, same shading, flat even light, plain flat cream background, no floor shadow, no text. 1024x1536.
```

真後ろ（参照: 正面の全身）
```
Exact back view of the same character. Same outfit, same proportions, same height in the frame. Orthographic view, no perspective, standing perfectly upright, feet flat, the same stance as the front view, both arms straight down slightly away from the body, relaxed open hands, hands empty.
{後ろから見える服の部品。エプロンなら: two narrow straps run straight down the back to the waist tie, no bow and no knot at the back, the apron is open at the back and the trousers show through the opening}
Same soft outlines, same shading, flat even light, plain flat cream background, no floor shadow, no text. 1024x1536.
```

指示文の中の `her` は、キャラクターに合わせて直す。
