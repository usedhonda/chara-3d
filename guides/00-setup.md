# 0 準備

最初の1回だけ。`$S` = このスキルのフォルダー（SKILL.md がある所）。

1. `Python 3.12`（3.11〜3.13）、`ffmpeg`、`Node.js 22 以上`、`Google Chrome` を入れる。Mac なら `brew install python@3.12 ffmpeg node`。**Mac に初めから入っている `python3` は古くて動かない。** Chrome は画面を出さずに撮影に使う。
2. 専用の環境を作る。
   ```
   python3.12 -m venv ~/.chara-3d
   ~/.chara-3d/bin/pip install -r "$S/tools/requirements.txt"
   export PY=~/.chara-3d/bin/python
   ```
3. `(cd "$S/tools/view" && npm ci)`
4. `PY=$PY bash "$S/tools/check-env.sh"` が「合格」になる。

## 作業フォルダーの形

キャラクター1人につき1つ。以後の手順書の `$W` はここ。

```
$W/in/     face.png（頭の正方形）  turn.mp4（一周動画）  front.png（正面の全身）  body.mp4（全身の一周動画）  side.png back.png（そこから取った横と後ろ）
$W/face/   3 顔の立体        $W/head/   4 頭
$W/body/   5 体と組み立て    $W/move/   6 動き      $W/out/    渡す物
```

`$W/in/` は受け取った物。作業中は書きかえない。

動作を確かめたのは macOS（Apple silicon、Python 3.12、Node 26、Chrome）だけ。Linux と Windows は未確認。

記号 `$S` `$W` `$PY` の場所には、空白を入れない（手順書の命令は、空白のない場所を前提にしている）。命令ごとに変数が消える環境では、毎回先頭で `export` する。
