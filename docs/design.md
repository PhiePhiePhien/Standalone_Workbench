# 設計と機能の追加方法

## 処理の境界

一つの独立した実行単位を `unit` と呼ぶ。各 unit は自分の GUI、CLI、MCP、待受先と SQLite を持つ。起動処理と画面の描画処理は共用する。別の unit の Python 関数を呼び出す必要はない。

```text
 editor                                         counter
 GUI / CLI / MCP                                GUI / CLI / MCP
       │                                               │
 CommandGateway                                  CommandGateway
       │                                               │
 text.convert                                      text.stats
       │                                               │
 SQLite outbox ────── document.converted ───────► SQLite inbox
 SQLite inbox  ◄───── document.counted ────────── SQLite outbox
```

矢印は結果の流れる向きを表す。通信を開始するのは購読側である。共通の初回画面と二つの unit は別々に起動できる。共通画面でまとめて実行する機能は一つの常駐処理を共有するため、停止の影響が及ぶ範囲も同じである。停止の影響を分ける単位ごとに unit を定義する。

| 所有する内容 | 実装 |
| --- | --- |
| 登録順と公開範囲 | [registry.json](../app/registry.json) と [units](../app/units/) |
| 入力定義、入力例、処理本体 | [features](../app/features/) の各機能 |
| 定義読込み、既定値、型、範囲の検査 | [catalog.py](../app/catalog.py) |
| 登録された処理と保存先の結合 | [assembly.py](../app/assembly.py) |
| 入力確定、重複照会、実行、発行 | [gateway.py](../app/gateway.py) |
| 状態の永続化 | [storage.py](../app/storage.py) |
| 常駐処理の起動、認証、通信 | [connection.py](../app/connection.py) と [resident.py](../app/resident.py) |
| 購読、再接続 | [pubsub.py](../app/pubsub.py) |
| 操作案内、診断 | [guidance.py](../app/guidance.py) |
| 入口 | [web](../app/web/)、[cli.py](../app/cli.py)、[mcp.py](../app/mcp.py) |

## 発行と購読

[editor.json](../app/units/editor.json) は、成功した `text.convert` の出力を `document.converted` として発行し、counter が発行する `document.counted` を購読する。処理に失敗した場合は結果だけを保存する。同じ要求を同じ `session` と `command_id` で再度受け付けたときは保存済みの結果を返し、再発行しない。

1. 発行側は、実行結果と発行記録を自分の SQLite に一括で確定する。購読相手からの応答は待たない。
2. 購読側は、接続先ごとに独立して約 0.5 秒間隔で照会する。相手の現在の待受先を毎回読み直し、最後に確認した番号の続きから一回につき最大 16 件を調べる。待受先への接続と読取りの待ち時間は各 1 秒である。
3. 購読対象の受信記録と読取り位置を一括で確定する。発行元、発行履歴の識別子、通し番号の組で重複を抑止する。画面と `inbox` には同じ `session` の直近 10 件を表示する。
4. 相手が停止している間も自分の操作と発行を続ける。両者が再び起動すると、残っている履歴から取得を再開する。発行側の保存領域を作り直すと別の履歴として扱う。

購読時に別の操作を自動実行しない。受信値のうち入力名と一致する項目を GUI から転記できる。受信した結果は実行前に再度検査する。保存済みの結果や発行履歴は自動削除しない。外部への書込みを伴う処理が、記録の確定前に停止した場合、その外部操作の一回限りの実行までは保証しない。

同じ端末、同じ作業領域、同じ OS 利用者の間での利用を想定している。共有先の名前は表示と保存の区分である。利用者の認証や権限の境界には使わない。

## 機能を追加する例

整数を二倍にする処理を追加する。まず `app/features/sample/feature.json` に操作と入力例を記述する。

```json
{
  "double": {
    "title": "整数の二倍",
    "description": "整数を二倍にして返す。",
    "properties": {"n": {"title": "整数", "type": "integer"}},
    "example": {"n": 3}
  }
}
```

同じ場所の `provider.py` に、定義と同じ名前、同じ引数の関数を置く。

```python
def double(n):
    return {"value": 2 * n}
```

共通画面にも公開する場合は `app/registry.json` の配列に `"sample"` を追加する。入力の型は `string`、`integer`、`boolean` に対応する。`default` を省いた入力は必須である。結果は JSON で表現できる値とする。`shortcut` を true にすると画面上部に呼出し先を表示する。`preserve_draft` を true にすると実行時に保存済みの入力を維持する。

独立して起動する場合は `app/units/math.json` に次の定義を置く。

```json
{
  "title": "整数の計算",
  "features": ["sample"],
  "operations": ["sample.double"],
  "publish": {"sample.double": "integer.doubled"},
  "subscribe": {}
}
```

```powershell
.\bin\pipe.cmd unit math discover
.\bin\pipe.cmd unit math run --prop n=3
.\bin\pipe.cmd unit math start
.\bin\pipe.cmd unit math mcp
```

購読側の `subscribe` に `"math": ["integer.doubled"]` を追加し、その購読側を再起動する。追加前にすでに読み進めた発行元の番号までは遡らない。

## 試験を追加する箇所

[初回案内](../tests/test_welcome.py) は初期状態の HTML と入力例に加え、実際の画面内で案内と入力欄が表示されていることを調べる。初回画面を差し替えるときはこの判定も新しい仕様に合わせる。

[機能の差し替え試験](../tests/test_integration_extension.py) は同梱機能を含まない一時領域に新しい機能を一つ登録し、各入口から利用できることを検査する。[通信の試験](../tests/test_integration_pubsub.py) は試験が起動した子処理を交互に強制終了し、他方の継続と再接続後の受信を検査する。

追加の試験は `tests/test_fast*.py`、`tests/test_integration*.py`、`tests/test_quality*.py` に置く。試験範囲の定義は [testing.py](../app/testing.py) にある。
