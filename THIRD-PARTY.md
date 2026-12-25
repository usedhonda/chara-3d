# 使っている物と、利用条件

スキル独自の手順書とツールには [MIT License](LICENSE) を適用します。下表の外部素材・依存ライブラリには、それぞれの利用条件が適用されます。

| 物 | 使い方 | 利用条件 |
|---|---|---|
| [gait-motion-lab](https://github.com/na-bey/gait-motion-lab) の歩きの出力 | `tools/move/data/walk.bvh`（同梱） | MIT。全文は `tools/move/data/LICENSE-gait-motion-lab.txt` |
| [CMU Graphics Lab Motion Capture Database](https://mocap.cs.cmu.edu/faqs.php) の記録から作った13本 | `tools/move/data/fight.json.gz`（同梱。骨の長さを合わせ、向きをならした物。ほかの22本は手で付けた） | 再配布や商品への組み込みは可能。変換した物を含め、モーションデータ自体の転売は不可。帰属表記は下記。 |
| three.js | 撮影とページ。`npm ci` で入る。できたページの中にも入る | MIT |
| @pixiv/three-vrm | 同上 | MIT |
| esbuild | ページをまとめる。`npm ci` で入る | MIT |
| meshoptimizer | アプリ用の軽い版で面を減らす。`npm ci` で入る | MIT |
| NumPy, SciPy | 計算。`pip` で入る | BSD-3-Clause |
| Numba | 計算 | BSD-2-Clause |
| OpenCV | 絵の処理 | Apache-2.0 |
| FFmpeg, Google Chrome, Node.js | 自分で入れて使う。同梱しない | それぞれの条件 |

できた VRM・絵・動画の権利は、元の絵の権利者と、絵や動画を作ったサービスの条件による。公開や販売の前に、使ったサービスの条件を読む。

> The data used in this project was obtained from mocap.cs.cmu.edu.
> The database was created with funding from NSF EIA-0196217.
