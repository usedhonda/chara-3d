# 2 一周動画

目的: 台の上で1回転する12秒の動画を2本用意する。**頭の動画**（`in/face.png` から）は顔と髪の奥行きに、**全身の動画**（`in/front.png` から）は体の横と後ろに使う。

動画を作るサービスは決めない。**無料の範囲で足りる**（Meta の Muse の無料プランで、正面の絵1枚だけから2本とも検査に合格した。2026年12月）。絵を外のサービスへ送るので、始める前に本人の了承をもらい、学習に使わせる設定も見せる。

動画は形を知るために使う。顔の色と線は、選ばれた正面の絵から取る。**サービスに頼むのは動画だけ。横や後ろの静止画を描かせない**（体つきが崩れる）。

## A 頭の動画

1. `in/face.png` だけを添えて、下の指示文を1回送る。{ } の中は見本の言葉なので、自分のキャラクターの髪と服に書きかえ、波かっこを消す。
2. できた動画を `$W/in/turn.mp4` に置く。音は要らない。正方形で720画素以上。
3. 検査: `$PY $S/tools/lib/turn.py $W/in/turn.mp4 $W/turn @0=0 @3=90 @6=180 @9=270 @12=360`（12秒でないときは、`@秒=角度` を長さに合わせる）
4. 最後の行が「合格」なら、`$W/turn/turn.jpg` を開いて見る。
   - 目を閉じたコマがない
   - 3秒で鼻が画面の左、6秒で真後ろ、9秒で鼻が画面の右。逆なら、動画を左右ではなく時間の向きで直す（`ffmpeg -i 元.mp4 -vf reverse -an 出力.mp4`）
   - 始めと終わりが同じ形。髪の長さが途中で変わらない

## 不合格のとき

| 症状 | すること |
|---|---|
| まばたき、口が動く | 指示文の「painted statue」「no blink」が入っているかを見て、作り直す |
| 回る角度が足りない、途中で止まる | 秒ごとの向きの行が入っているかを見て、作り直す |
| 点のずれが大きい | 髪がゆれている。「carved solid block」「No wind」を確かめて作り直す |
| 最初のコマが絵と違う | 「first frame」として渡せていない。サービスの「画像から動画」を使う |

色がわずかに変わるのは、直さない。色は動画ではなく、選ばれた絵から取る。
作り直しは3回まで。だめなら、別のサービスに変えるかを本人に聞く。

## B 全身の動画

1. 最初のコマを作る: `$PY $S/tools/body/first.py $W/in/front.png $W/in/body-first.png`（切れはしを消し、縦長 9:16 の真ん中に置く。人物は描き直さない）
2. `body-first.png` だけを添えて、下の「全身の指示文」を1回送る。できた動画を `$W/in/body.mp4` に置く。720×1280 で足りる。
3. 検査: `$PY $S/tools/lib/turn.py $W/in/body.mp4 $W/body-turn @0=0 @3=90 @6=180 @9=270 @12=360`。「合格」なら `body-turn/turn.jpg` を開いて見る。頭の動画と同じ所に加えて、足ぶみしていないか、腕の開きが変わらないか、頭の大きさが最初のコマと同じか。
4. 横と後ろを取り出す。真横（手前と奥の足が重なるコマ）と真後ろは、道具が選ぶ:
```
$PY $S/tools/body/sides.py $W/in/body.mp4 $W/in
$PY $S/tools/body/prep.py $W/in/front.png $W/in/side.png $W/in/back.png $W/body
```
5. 「合格」なら `$W/body/prep.jpg` を開き、服の部品が3枚で同じか、横の絵の鼻が左を向いているかを見る。不合格は、高さの割合が正面とちがう。`sides.py` の最後に、横と後ろの秒を書いて（例 `3.3 6.2`）0.1秒ずつ変え、だめなら動画を作り直す。奥の足が少し上に見えるのは直さない（段階5の道具が見分ける）。

### 左右で違う服

飾りや帯が片側にだけある服は、**どちら側にあり、何秒から何秒まで見えるか**を、1つずつ書く。書かないと、両側に付くか、途中で消える。例: `The red sash hangs only on her left hip: visible from 0 s to 5 s, hidden behind the body from 7 s to 11 s.` 途中のコマを固定できるサービスなら、全身の動画だけは、横・後ろの絵を3・6・9秒に渡してもよい。**頭の動画は、途中を固定しない**（1枚ずつ描いた絵は立体として少しずつ食い違い、固定した所で形が跳ねる）。

同時に2本頼むと止まるサービスがある。1本ずつ頼む。

## 頭の指示文

```
Make exactly one video from the attached picture. Use the attached picture itself as the first frame. Do not redraw or restyle it, and do not make any still images.
Length 12 seconds, 720p, square 1:1 (if square is not possible, use the closest ratio and keep the whole head and hair in frame). No sound.

Prompt:
Turntable reference for 3D modelling, hand-drawn anime style, close-up of the head. A perfectly still, rigid painted statue of a young adult woman stands on a motorised turntable. The motor turns the statue one full 360-degree revolution at one constant speed, 30 degrees every second, always in the same direction: no easing in, no easing out, no pause. 0 s: exact front. 3 s: exact profile, nose pointing to the left edge. 6 s: exact back, no face visible. 9 s: exact profile, nose pointing to the right edge. 12 s: exact front again, identical to the first frame.
Her eyes are painted open on the statue: both eyes stay wide open in every frame. No blink, no change of gaze, the closed gentle smile never changes.
The camera is locked off: no zoom, no pan, no tilt, no cut. Extreme telephoto, orthographic view. The vertical axis of the turntable is the centre line of the picture. The top of the head, the eyes, the chin and the hair tips stay at exactly the same height in every frame.
Head, hair, neck, {collar, apron straps} and shoulders turn together as one solid object. The {black bob} hair is one carved solid block: strand lines, parting, bangs and tips are fixed to the head and only move because the block rotates. No wind.
Behind: {the hair has the same length and roundness; the white collar goes round the neck; two green apron straps run straight down the back over the white shirt}.
Same outlines, same shading, same colours, flat even light that never changes, no moving highlights, no shadows. Plain flat cream background. No text.

After the video is made, stop. Do not make a second one, do not buy or upgrade anything, and do not send it anywhere else.
```

## 全身の指示文

```
Make exactly one video from the attached picture. Use the attached picture itself as the first frame. Do not redraw or restyle it, and do not make any still images.
Length 12 seconds, 720p, portrait 9:16 (720x1280). No sound.

Prompt:
Turntable reference for 3D modelling, hand-drawn anime style, full body from the top of the hair to the soles of the shoes. A perfectly still, rigid painted statue of a young adult woman stands on a motorised turntable. The motor turns the statue one full 360-degree revolution at one constant speed, 30 degrees every second, always in the same direction: no easing in, no easing out, no pause. 0 s: exact front. 3 s: exact profile, nose and toes pointing to the left edge. 6 s: exact back, no face visible. 9 s: exact profile, nose and toes pointing to the right edge. 12 s: exact front again, identical to the first frame.
The statue never moves by itself: no steps, no weight shift, no swinging arms, no blink, no change of expression. Both arms keep exactly the same angle to the body, both feet keep exactly the same position on the turntable. Her body proportions never change: the head stays exactly as small as in the first frame, the legs stay exactly as long.
The camera is locked off at waist height: no zoom, no pan, no tilt, no cut. Extreme telephoto, orthographic view, no perspective. The vertical axis of the turntable is the centre line of the picture. The top of the head, the chin, {the waist tie, the apron hem} and the soles stay at exactly the same height in every frame. The whole figure stays inside the frame in every frame.
Hair and clothes are one carved solid block with the body: {the black bob hair, the apron and the trousers} do not sway. No wind.
Behind: {the hair has the same length and roundness; the white collar goes round the neck; two green apron straps run straight down the back over the white shirt to the waist tie; no bow and no knot at the back; the apron is open at the back and the black trousers show through the opening}.
Same outlines, same shading, same colours, flat even light that never changes, no moving highlights, no shadows, no visible turntable, no floor line. Plain flat cream background. No text.

After the video is made, stop. Do not make a second one, do not buy or upgrade anything, and do not send it anywhere else.
```
