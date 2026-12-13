# Standalone Workbench

**日本語** · [English](README.md)

Standalone Workbench は、人と AI が同じ端末で一緒に開発し、動作を確かめるための Python のひな形である。

## 設計思想

### 疎結合にして、AI が変更のたびに扱う範囲を小さくする

機能どうしが密に結び付いていると、一か所を直すにも、AI は他の機能の実装を読み、変更の影響を調べ、関連箇所を修正する必要がある。扱う範囲が広がるほど、一つの変更にかかる手間も増える。

そこで、[文章の編集と文字数の集計](app/units/)を例に、各機能を独立した実行単位（`unit`）に分け、それぞれに GUI・CLI・MCP と保存領域を持たせた。両者は発行・購読（Publish/Subscribe）方式で結果を受け渡す。受け渡す項目とその意味を保てば、文字数の数え方を変えるときに編集側の実装まで書き換えずに済む。集計側が停止しても編集を続けられ、集計側は再起動後に発行履歴から未受信分を取得できる。

### GUI・CLI・MCP を連動させ、人と AI の認識をそろえる

人が画面で見ている入力と AI が実行に使った入力が違えば、同じ操作について話していても、結果が食い違うことがある。そこで、三つの入口で[操作の定義と実装](app/features/)を共用し、同じ実行単位と共有先では保存した入力と実行履歴も共有する。

例えば、人が GUI で入力を保存し、AI が MCP からその入力で処理を実行すると、人は元の画面で結果を確認できる。例外が起きたときは発生箇所を、通信が途切れたときは同じ `command_id` で保存済みの結果を確認できる。

### 自動試験で人の確認を補う

AI が実装を書き進める速さに人の確認が追いつかないと、ある変更で生じた不具合に気付く前に、次の変更が重なる。そこで、繰り返し行う確認を自動化し、人も AI も変更のたびに同じ条件で動作を確かめられるようにした。[既定の試験](tests/test_welcome.py)は、初回起動時に案内と入力欄が表示されることを調べる。追加する試験項目と実行範囲は、開発者と AI が決める。

### Standalone で既存の実行環境を守る

AI が一つの作業のために端末の既存環境を変更すると、それまで動いていた別の処理が動かなくなることがある。例えば、AI が共有の Python 環境で依存先の版を更新すると、旧版を必要とする処理に影響が及ぶ。そこで、Workbench 専用の Python や Node.js を `runtime/` 以下に用意し、端末全体の実行環境を変更せずに使えるようにした。

直接取得する配布物の URL と SHA-256 は [runtime.yaml](runtime.yaml) にまとめ、通信には共通の proxy 設定を使う。Git や FFmpeg などは、初めて使うときに個別に取得する。経路は起動元を基準に決めるので、同じ OS と CPU 構成なら、用意した実行環境を作業場所と一緒に移せる。

## 初回起動

Windows では作業場所をこの README のある階層にして実行する。

```powershell
.\bin\pipe.cmd start
```

macOS と Linux では次のように起動する。

```sh
bash bin/pipe.sh start
```

初回起動時に、Workbench は [Python Build Standalone](https://github.com/astral-sh/python-build-standalone) から [CPython 3.12.16（20261211 版）](https://github.com/astral-sh/python-build-standalone/releases/tag/20261211) を取得する。実行環境に応じて [runtime.yaml](runtime.yaml) から取得先の URL を選び、取得した配布物の SHA-256 を照合して `runtime/` に展開する。

GUI の起動時には専用の Node.js と TypeScript も用意する。[ui.ts](app/web/ui.ts) に厳密な型検査を行い、画面表示用の JavaScript を `runtime/web/` に生成する。実装や設定に変更がなければ生成済みのものを再利用する。端末への Python、pip、Node.js、TypeScript の事前導入は不要である。

初回の表示言語は英語である。画面上部の「日本語」を選ぶと、以下の表記に切り替わる。

1. 「はじめての操作」で本文を変更して「実行」を押す。応答には入力、結果、実行を識別する `command_id`、次に使える操作が含まれる。
2. 「入力を保存」を押し、別の入口から `cli active` または MCP の `workbench.active` を実行する。同じ共有先の GUI に結果が表示される。
3. 「入力不備を試す」で、保存済みの入力を変えずに検査結果を確認する。実行例を `bug` にして実行すると、例外の種類と発生箇所を確認できる。通常の例は `normal` である。
4. 「試験」を選び、`welcome` のまま実行すると、空の一時領域で初回案内の表示を検査する。

Windows では `bin\pipe.cmd` が `bin\lib\pipe.ps1` を呼び出す。macOS と Linux では同じ引数を `bash bin/pipe.sh` に渡す。

## 開発用の道具を単独で起動する

`tool` は Workbench 本体や Python Build Standalone（PBS）を起動せずに使える。`tool list` は取得を行わず、利用できる名前を表示する。道具の名前に続けて、その道具に渡す引数を指定する。

```powershell
.\bin\pipe.cmd tool list
.\bin\pipe.cmd tool node -p "3 * 7"
.\bin\pipe.cmd tool npm --version
.\bin\pipe.cmd tool tsc --project app/web --noEmit
.\bin\pipe.cmd tool uv --version
.\bin\pipe.cmd tool git --version
.\bin\pipe.cmd tool cmake --version
.\bin\pipe.cmd tool ninja --version
.\bin\pipe.cmd tool pkg-config --version
.\bin\pipe.cmd tool ffmpeg -version
.\bin\pipe.cmd tool rg --version
```

### 実行名と配布元

| 実行名 | 配布元 |
| --- | --- |
| Workbench 本体 | [Python Build Standalone](https://github.com/astral-sh/python-build-standalone) · [CPython 3.12.16（20261211 版）](https://github.com/astral-sh/python-build-standalone/releases/tag/20261211) |
| `node`, `npm`, `npx` | [Node.js 22.23.1](https://nodejs.org/download/release/v22.23.1/) |
| `tsc` | [TypeScript 5.9.3](https://www.npmjs.com/package/typescript/v/5.9.3) |
| `uv`, `uvx` | [astral-sh/uv 0.13.5](https://github.com/astral-sh/uv/releases/tag/0.13.5) |
| `git` | [MinGit 2.56.1.2](https://github.com/git-for-windows/git/releases/tag/v2.56.1.windows.2) (Windows) · [dugite-native 2.56.1](https://github.com/desktop/dugite-native/releases/tag/v2.56.1) (Linux, macOS) |
| `cmake` | [CMake 4.5.1](https://github.com/Kitware/CMake/releases/tag/v4.5.1) |
| `ninja` | [Ninja 1.13.2](https://github.com/ninja-build/ninja/releases/tag/v1.13.2) (Windows, macOS) · [Ninja_jll 1.13.2](https://github.com/JuliaBinaryWrappers/Ninja_jll.jl/releases/tag/Ninja-v1.13.2%2B0) (Linux) |
| `rg` | [ripgrep 16.0.0](https://github.com/BurntSushi/ripgrep/releases/tag/16.0.0) |
| `pkg-config` | [JuliaBinaryWrappers/pkgconf_jll.jl (pkgconf-v3.0.0)](https://github.com/JuliaBinaryWrappers/pkgconf_jll.jl/releases/tag/pkgconf-v3.0.0) · Windows ARM64 [MSYS2 pkgconf 3.0.9-1](https://repo.msys2.org/mingw/clangarm64/mingw-w64-clang-aarch64-pkgconf-1~3.0.9-1-any.pkg.tar.zst) |
| `ffmpeg` | [binmgr/ffmpeg v9.1](https://github.com/binmgr/ffmpeg/releases/tag/v9.1) |

[runtime.yaml](runtime.yaml) に各配布物の URL と SHA-256 を記載している。例えば、`tool rg` で取得するのは ripgrep だけである。取得後に SHA-256 を照合して `runtime/tools/` 以下に配置し、移動後も取得済みのものを再利用する。通信には Workbench と同じ `proxy.yaml` の設定を使う。`tsc` は専用の Node.js も使用する。Windows ARM64 で pkg-config を展開するには Zstandard 対応の `tar.exe` が必要である。

## 独立した二つの GUI と CLI

それぞれに専用の待受先、認証情報、入力、履歴、発行記録、受信記録がある。共通の初回画面を起動する必要はない。

```powershell
.\bin\pipe.cmd unit editor start
.\bin\pipe.cmd unit counter start
```

- [editor](app/units/editor.json) で本文を変換すると、結果を `document.converted` に発行する。
- [counter](app/units/counter.json) では「購読した結果」に届いた本文を「入力欄に反映」で読み込み、「実行」で集計する。結果を `document.counted` に発行する。
- editor 側の「購読した結果」に集計値が表示される。受信しただけでは処理を実行しない。

同じ操作を CLI から実行できる。`unit` を指定して `run` の後の操作名を省略すると、その定義の先頭の操作を実行する。受信は非同期なので、反映前なら `inbox` を再度読む。

```powershell
.\bin\pipe.cmd unit editor discover
.\bin\pipe.cmd unit editor run --prop text=Example
.\bin\pipe.cmd unit counter cli inbox
.\bin\pipe.cmd unit counter run --prop text=EXAMPLE
.\bin\pipe.cmd unit editor cli inbox
```

購読側を停止したまま、他方から発行できる。再起動時には未受信分の取得を再開する。停止した画面は新しい起動 URL で開き直す。

```powershell
.\bin\pipe.cmd unit counter resident stop
.\bin\pipe.cmd unit editor run --prop text=second
.\bin\pipe.cmd unit counter start
```

## 操作の発見と診断

```powershell
.\bin\pipe.cmd guide
.\bin\pipe.cmd discover
.\bin\pipe.cmd discover text.convert
.\bin\pipe.cmd cli save text.convert --prop text=Sample --session demo
.\bin\pipe.cmd cli active --session demo --command-id sample-1
.\bin\pipe.cmd cli receipt sample-1 --session demo
.\bin\pipe.cmd cli state --session demo
.\bin\pipe.cmd debug text.convert
.\bin\pipe.cmd resident status
.\bin\pipe.cmd resident stop
```

`guide` と `discover` は処理を実行しない。`debug` は操作の定義を読み込めない場合にも診断手順を返す。通信が途切れた場合は、同じ共有先と `command_id` で結果を照会する。応答の `summary.agent_guidance.next_actions` に CLI の引数と MCP の呼出し例がある。終了値は成功が 0、処理の失敗が 1、入力の不備が 2、接続障害などが 3 である。

## MCP

stdio で起動する。次は Windows での設定例である。MCP では標準入出力を直接接続するため、PowerShell から `bin/lib/pipe.ps1` を呼び出す。相対経路の起点がこの README のある階層になるように、MCP の呼出し元の作業場所を指定する。共通画面用には `"unit", "editor",` の二つの引数を除く。counter 用には `editor` を `counter` に置き換える。

```json
{
  "mcpServers": {
    "editor": {
      "command": "powershell.exe",
      "args": ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "./bin/lib/pipe.ps1", "unit", "editor", "mcp"]
    }
  }
}
```

macOS と Linux では `command` を `bash`、`args` を `["./bin/pipe.sh", "unit", "editor", "mcp"]` とする。`tools/list` で操作を取得する。`workbench.guide` は操作案内、`workbench.debug` は診断手順、`workbench.state` は入力と実行履歴、`workbench.inbox` は購読した結果を返す。`workbench.receipt` には実行時の `command_id` を渡す。

## 配置場所の変更

移動前に共通画面と各 unit の常駐処理をそれぞれ `resident stop` で終了する。同じ OS と CPU 構成の環境に、`runtime/` と、作成していれば `proxy.yaml` を含む一式を移す。起動時には、現在の作業場所にかかわらず、移動先の `pipe.cmd` または `pipe.sh` の位置を基準に各経路が決まる。`WORKBENCH_HOME` に相対経路を指定すると、この README のある階層が起点となる。GUI は新しい起動 URL で開く。MCP の呼出し元は移動先の最上位の階層から起動するか、その階層を作業場所に指定する。設定例の相対経路はそのまま使える。

## 試験

試験専用の入口は `tests/` にある。引数なしの場合は初回案内だけを検査する。追加する試験項目と実行範囲は開発者と Agent が決める。

```powershell
.\tests\test.ps1
.\tests\test.ps1 full
```

Windows では `.\bin\pipe.cmd test` からも同じ試験を実行できる。macOS と Linux では `bash tests/test.sh` を使う。共通の GUI・CLI・MCP では `checks.run` の `suite` で同じ範囲を選べる。

| 範囲 | 内容 |
| --- | --- |
| `welcome` | 初回の HTML、操作定義、入力例、描画後の英語表示、日英の切り替えと入力内容の保持 |
| `fast` | 入力検査、診断、結果照会、重複実行の抑止 |
| `integration` | fast に加え、入口間の連携、機能の差し替え、強制終了と再接続 |
| `quality` | 依存関係、取得先、SHA-256 の書式、proxy 設定の継承、移動後の通信を伴わない起動 |
| `full` | 全件 |

Edge、Chrome、Chromium が見つからない環境では描画試験を `skipped` に記録する。合否は `ok`、個別の結果は `passed`、`failures`、`skipped` に記録する。試験用の状態は一時領域に作る。実行中の GUI から試験した場合は、その試験の結果だけが通常の実行履歴に残る。

## 取得先と通信設定

- Windows x64・ARM64、macOS x64・ARM64、Linux glibc x64・ARM64 の取得先と SHA-256 は [runtime.yaml](runtime.yaml) にある。Windows では PowerShell 5.1 以降と tar、macOS と Linux では Bash、curl、tar、sha256sum または shasum を使う。Windows で除外先から取得する場合は curl.exe を使う。
- [proxy.example.yaml](proxy.example.yaml) を `proxy.yaml` として複製する。空欄は起動元の設定を引き継ぐ。`HTTP_PROXY` と `HTTPS_PROXY` の指定値は起動中の処理に反映し、`NO_PROXY` は起動元の除外先と端末内の通信先に追記する。設定は一行に一つの `名前: 値` で記述する。利用者や OS の設定は書き換えない。
- `runtime/` と `proxy.yaml` は Git の追跡対象外である。`start --no-browser` が返す URL には接続用の秘密値が含まれる。URL と `resident.json` は共有しない。待受先は `127.0.0.1` に限定している。
- 無操作で既定 900 秒後に終了する。GUI を開いている間は表示の更新が続く。停止は `resident stop`、定義や実装の変更後は `resident restart` を使う。

[設計と機能の追加方法](docs/design.md) ・ [Agent の操作手順](AGENTS.md)

## 利用許諾

本実装には [Apache License 2.0](LICENSE) を適用する。別途取得する第三者の配布物には、それぞれの利用許諾条件が適用される。
