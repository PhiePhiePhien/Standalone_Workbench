# Standalone Workbench

**日本語** · [English](README.en.md)

Python で独立した処理を作り、GUI・CLI・MCP から同じ操作を呼び出すためのひな形である。単独で起動できる初回案内と、二つの処理が Publish/Subscribe 方式で結果を受け渡す例を含む。

## 初回起動

Windows では作業場所をこの README のある階層にして実行する。

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\bin\pipe.ps1 start
```

macOS と Linux では次のように起動する。

```sh
bash bin/pipe.sh start
```

初回のみ [runtime.yaml](runtime.yaml) の配布先から Python を取得し、SHA-256 を照合してから `runtime/` に展開する。既存の Python、pip、Node.js は使わない。以後、同じ版があれば取得を省く。GUI には端末にある Web 閲覧用の環境を使う。

1. 「はじめての操作」で本文を変更して「実行」を押す。応答には入力、結果、実行を識別する `command_id`、次に使える操作が含まれる。
2. 「入力を保存」を押し、別の入口から `cli active` または MCP の `workbench.active` を実行する。同じ共有先の GUI に結果が表示される。
3. 「入力不備を試す」で、保存済みの入力を変えずに検査結果を確認する。実行例を `bug` にして実行すると、例外の種類と発生箇所を確認できる。通常の例は `normal` である。
4. 「試験」を選び、`welcome` のまま実行すると、空の一時領域で初回案内の表示を検査する。

以下の PowerShell 例では `powershell -NoProfile -ExecutionPolicy Bypass -File .\bin\pipe.ps1` を `.\bin\pipe.ps1` と略記する。macOS と Linux では同じ引数を `bash bin/pipe.sh` に渡す。

## 独立した二つの GUI と CLI

それぞれに専用の待受先、認証情報、入力、履歴、発行記録、受信記録がある。共通の初回画面を起動する必要はない。

```powershell
.\bin\pipe.ps1 unit editor start
.\bin\pipe.ps1 unit counter start
```

- [editor](app/units/editor.json) で本文を変換すると、結果を `document.converted` に発行する。
- [counter](app/units/counter.json) では「購読した結果」に届いた本文を「入力欄に反映」で読み込み、「実行」で集計する。結果を `document.counted` に発行する。
- editor 側の「購読した結果」に集計値が表示される。受信しただけでは処理を実行しない。

同じ操作を CLI から実行できる。`unit` を指定して `run` の後の操作名を省略すると、その定義の先頭の操作を実行する。受信は非同期なので、反映前なら `inbox` を再度読む。

```powershell
.\bin\pipe.ps1 unit editor discover
.\bin\pipe.ps1 unit editor run --prop text=Example
.\bin\pipe.ps1 unit counter cli inbox
.\bin\pipe.ps1 unit counter run --prop text=EXAMPLE
.\bin\pipe.ps1 unit editor cli inbox
```

購読側を停止したまま、他方から発行できる。再起動時には未受信分の取得を再開する。停止した画面は新しい起動 URL で開き直す。

```powershell
.\bin\pipe.ps1 unit counter resident stop
.\bin\pipe.ps1 unit editor run --prop text=second
.\bin\pipe.ps1 unit counter start
```

## 操作の発見と診断

```powershell
.\bin\pipe.ps1 guide
.\bin\pipe.ps1 discover
.\bin\pipe.ps1 discover text.convert
.\bin\pipe.ps1 cli save text.convert --prop text=Sample --session demo
.\bin\pipe.ps1 cli active --session demo --command-id sample-1
.\bin\pipe.ps1 cli receipt sample-1 --session demo
.\bin\pipe.ps1 cli state --session demo
.\bin\pipe.ps1 debug text.convert
.\bin\pipe.ps1 resident status
.\bin\pipe.ps1 resident stop
```

`guide` と `discover` は処理を実行しない。`debug` は操作の定義を読み込めない場合にも診断手順を返す。通信が途切れた場合は、同じ共有先と `command_id` で結果を照会する。応答の `summary.agent_guidance.next_actions` に CLI の引数と MCP の呼出し例がある。終了値は成功が 0、処理の失敗が 1、入力の不備が 2、接続障害などが 3 である。

## MCP

stdio で起動する。次は Windows での設定例である。実際の配置先に合わせて絶対経路を変更する。共通画面用には `"unit", "editor",` の二つの引数を除く。counter 用には `editor` を `counter` に置き換える。

```json
{
  "mcpServers": {
    "editor": {
      "command": "powershell.exe",
      "args": ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "C:/work/Standalone_Workbench/bin/pipe.ps1", "unit", "editor", "mcp"]
    }
  }
}
```

macOS と Linux では `command` を `bash`、`args` を `["/path/to/bin/pipe.sh", "unit", "editor", "mcp"]` とする。`tools/list` で操作を取得する。`workbench.guide` は操作案内、`workbench.debug` は診断手順、`workbench.state` は入力と実行履歴、`workbench.inbox` は購読した結果を返す。`workbench.receipt` には実行時の `command_id` を渡す。

## 試験

引数なしの場合は初回案内だけを検査する。追加する試験項目と実行範囲は開発者と Agent が決める。

```powershell
.\bin\test.ps1
.\bin\test.ps1 full
```

macOS と Linux では `bash bin/test.sh` を使う。共通の GUI・CLI・MCP では `checks.run` の `suite` で同じ範囲を選べる。

| 範囲 | 内容 |
| --- | --- |
| `welcome` | 初回の HTML、操作定義、入力例、描画後の案内と入力欄 |
| `fast` | 入力検査、診断、結果照会、重複実行の抑止 |
| `integration` | fast に加え、入口間の連携、機能の差し替え、強制終了と再接続 |
| `quality` | 依存関係、取得先、SHA-256 の書式、proxy 設定の継承 |
| `full` | 全件 |

Edge、Chrome、Chromium が見つからない環境では描画試験を `skipped` に記録する。合否は `ok`、個別の結果は `passed`、`failures`、`skipped` に記録する。試験用の状態は一時領域に作る。実行中の GUI から試験した場合は、その試験の結果だけが通常の実行履歴に残る。

## 取得先と通信設定

- Windows x64・ARM64、macOS x64・ARM64、Linux glibc x64・ARM64 の取得先と SHA-256 は [runtime.yaml](runtime.yaml) にある。Windows では PowerShell 5.1 以降と tar、macOS と Linux では Bash、curl、tar、sha256sum または shasum を使う。Windows で除外先から取得する場合は curl.exe を使う。
- [proxy.example.yaml](proxy.example.yaml) を `proxy.yaml` として複製する。空欄は起動元の設定を引き継ぐ。`HTTP_PROXY` と `HTTPS_PROXY` の指定値は起動中の処理に反映し、`NO_PROXY` は起動元の除外先と端末内の通信先に追記する。設定は一行に一つの `名前: 値` で記述する。利用者や OS の設定は書き換えない。
- `runtime/` と `proxy.yaml` は Git の追跡対象外である。`start --no-browser` が返す URL には接続用の秘密値が含まれる。URL と `resident.json` は共有しない。待受先は `127.0.0.1` に限定している。
- 無操作で既定 900 秒後に終了する。GUI を開いている間は表示の更新が続く。停止は `resident stop`、定義や実装の変更後は `resident restart` を使う。

[設計と機能の追加方法](docs/design.md) ・ [Agent の操作手順](AGENTS.md)
