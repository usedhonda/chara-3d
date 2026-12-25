# 5 体と組み立て

目的: 全身の3枚の絵から体を作り、頭と合わせて1つの VRM にして、検査に合格させる。
入力: `$W/in/front.png side.png back.png`、`$W/head/`（段階4）。書いてよいのは `$W/body` と `$W/out` だけ。

## A 絵をそろえる

`$PY $S/tools/body/prep.py $W/in/front.png $W/in/side.png $W/in/back.png $W/body` →「合格」。

## B 目印を読む

`$W/body/front.png`（1024×1536）を拡大して読む。**本人の左 = 絵の右がわ。** 点は、絵の線の真上を読む。
拡大: `$PY -I $S/tools/face/zoom.py $W/body/front.png 左 上 幅 高さ 出力.png`（幅150〜250 で読む。それより広いと目盛りが粗い）

絵のすみに、ほかの絵の切れ端が写っていることがある。人物につながっていなければ気にしない。

`$W/body/marks.json` に書く:

```json
{"dir": ".", "bust": "../head/art.png", "head": "../head/head.json", "height_m": 1.6,
 "colors": {"shirt": [x,y], "apron": [x,y], "pants": [x,y], "shoe": [x,y], "skin": [x,y]},
 "collar_top": [x,y], "collar_tip": [x,y], "bib_corner": [x,y],
 "side": [[x,y],[x,y],[x,y]], "elbow_y": y, "cuff": [[x,y],[x,y]], "wrist": [x,y], "fingertip": [x,y],
 "belt": [上のy, 下のy], "apron_hem_y": y, "crotch_y": y, "knee_y": y, "pants_hem_y": y,
 "bow": [[x,y], …]}
```

| 目印 | 読む所 |
|---|---|
| `colors` | その布（肌は前腕）の、線・しわ・つや・影のない平らな所。まわり9画素四方が同じ色の点 |
| `collar_top` | 首の横の線が、シャツのえりのいちばん上に触れる点 |
| `collar_tip` | えりの、とがった先 |
| `bib_corner` | 胸当ての、上の角（上のふちと横のふちが交わる点） |
| `side` | 胸当ての横のふち（濃い線の上）を3点。上から、角より15画素ほど下、胸の真ん中、腰ひものすぐ上 |
| `elbow_y` | ひじの高さ。そでをひじで折っている絵なら、折り返しの上のはし（そでがいちばん細くなる段）から、折り返しの高さ（上のはしからそで口まで）の3分の1だけ下 |
| `cuff` | 折り返したそで口。上のふちの真ん中と、下のふちの真ん中 |
| `wrist` | 手首のいちばん細い所の、幅の真ん中 |
| `fingertip` | 手のいちばん下（いちばん長い指の先） |
| `belt` | 腰ひもの、横のはしでの上のふちと下のふち |
| `apron_hem_y` | エプロンのすその、左右の角（横のふちと、すそのふちが交わる点）の高さ。真ん中が下がっていても、角を読む |
| `crotch_y` | **back.png** で、左右の脚が分かれ始める高さ |
| `knee_y` | ひざの高さ。ズボンの内がわの線が、いちばん体の外へ寄る所。拡大して見て、寄る所が上下20画素以内にしぼれなければ、`crotch_y` と床(1508)の真ん中より40画素ほど上 |
| `pants_hem_y` | ズボンのすそと靴の境 |
| `bow` | 前の結び目（輪と、たれた先まで）の外がわの線を、時計回りに20〜30点。結び目がない絵なら、この行を書かない |

確かめ: `$PY $S/tools/body/marks.py $W/body/marks.json $W/body/marks.jpg`
「不合格」の行があれば、その目印を読み直す。なくなったら marks.jpg を開き、赤い＋と青い線が表のとおりの場所にあるかを1つずつ見る。2画素以上ずれていれば直す。

## C 組み立てる

`$W/body/app.json` に `{"title": "キャラクターの名前"}` を書く。

```
$PY $S/tools/body/draft.py $W/body/marks.json $W/body/body.json
$PY $S/tools/body/build.py $W/body/body.json $W/head/head.pkl $W/body/chara.vrm $W/body/app.json
```

2行目で、同じ場所に `config.json`（撮る道具が使う寸法と立ち姿）もできる。

## D 検査（1〜3 の全部が「合格」）

1. 輪郭: `$PY $S/tools/body/check.py $W/body/chara.vrm $W/body/body.json $W/body/check`
2. 正面の顔: `$PY $S/tools/body/shots.py $W/body $W/body/chara.vrm $W/body/front.jpg front` のあと
   `$PY $S/tools/body/front.py $W/head/art.png $W/body/front.jpg $W/head $W/body/front-check.jpg $W/body/body.json`（平均2画素以内）
3. 目で見る。`shots.py` で下の8枚を撮り、1枚ずつ開いて、右の問いに「はい・いいえ」で答える。小さい一覧だけで判断しない。気になる所は拡大する。

| 種類 | 問い（全部「はい」なら合格） |
|---|---|
| `turn` | 8方向とも同じ人に見えるか。服の部品が消えたり増えたりしていないか |
| `head36` | どの向きでも髪に肌色や背景の穴がないか |
| `nose` | 左右30・45・60・90度で、鼻が1つだけ、形として出ているか。顔が板のように平らでないか |
| `face` | まばたき・ウィンク・笑顔・あいうえおで、目や口のまわりに、線の残り・穴・段がないか |
| `smile` | 左から、笑顔（弱・強・目を閉じた時）、口を開けた笑顔、目を閉じた笑顔（強・途中）。目と口の両方が笑っているか。口の両はしが同じ高さで丸く上がり、細いすき間から赤い色だけが見える所がないか |
| `gaze` | 目が、正面・本人の左・右・下・上の順に動くか（下の段の最後の3枚は、ななめで正面・左・右）。瞳が白目からはみ出ていないか |
| `half` | えり、肩ひも、そで口、わき、腰ひものまわりに、穴・白いすき間・二重の線がないか |
| `pose` | 腕を横・上へ動かしても、肩が切れたり、エプロンから脚が突き抜けたりしていないか |

## 不合格のとき

| 症状 | することは1つだけ |
|---|---|
| check の ×が「そで」「そで口」「前腕」 | `cuff`・`wrist`・`side` を読み直す |
| ×が「胴」「スカート」 | `side`・`belt` を読み直す |
| ×が「脚」「靴」 | `apron_hem_y`・`pants_hem_y`・`knee_y` を読み直す |
| ×が「おしり」「胴の前・後ろ」 | 横の絵の姿勢が正面と違う。段階2の B へ戻す |
| draft が「頭の位置が合わない」 | `bust` と `head` の場所。全身と頭の絵が別の顔なら段階1へ戻す |
| 布の色がまだら、別の色が出る | `colors` を平らな所から取り直す |
| draft や build が Error で止まる | `apron_hem_y`・`pants_hem_y`・`cuff` を、marks.jpg で見直す |
| 上の表にない | `symptoms.md` を引く。なければ、絵を付けて止まる |

body.json と道具の中の数字は、直接直さない。直すのは marks.json だけ。作り直しは4回まで（命令が途中で止まって読み直した分も数える）。**目印は、いつも絵の線の上。** 検査を通すために、絵とちがう場所を書かない。

できたら `$W/out/chara.vrm` へ写し、`$W/body/config.json` も `$W/out/` へ写す。

報告（10行以内）: 検査1の最後の行、検査2の最後の行、検査3の8つの答え、作り直した回数と変えた目印、残った気になる所。
