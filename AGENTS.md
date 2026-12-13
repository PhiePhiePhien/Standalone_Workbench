# Agent の操作手順

作業場所はこの文書のある階層である。Windows では `.\bin\pipe.cmd`、macOS と Linux では `bash bin/pipe.sh` に以下の引数を渡す。独立して起動する場合は先頭に `unit editor` または `unit counter` を付ける。

1. `guide` と `discover` で操作を確認する。`discover <operation-id>` の `inputSchema` と `example` が入力の定義と使用例である。
2. `cli state --session <name>` で保存済みの入力と結果、`cli inbox --session <name>` で受信した結果を確認する。読み取りのみの依頼では `active` や `run` を使わない。
3. 実行には `cli run <operation-id> --prop name=value` を使う。GUI で保存した入力をそのまま使う場合は `cli active` を使う。実行ごとに `--command-id` を指定できる。
4. 成功時と失敗時の `summary.agent_guidance.next_actions` は案内である。通信断後は再実行せず、同じ処理、共有先、識別子で `cli receipt <command_id> --session <name>` を照会する。該当する記録がない場合、完了の有無は未確認である。
5. `debug [operation-id]` で診断手順を確認する。例外の種類、発生箇所、再現入力、期待した結果、実際の結果を区別する。認証情報、起動 URL、proxy の秘密値は出力に含めない。
6. 引数なしの `test` は初回案内を検査する。変更内容に応じて、開発者と Agent が追加の試験項目を決める。実行した範囲、失敗、未実行を分けて記録する。

画面の実装は `app/web/ui.ts`、通信に使う型は `app/web/contracts.d.ts` にある。`tool tsc --project app/web --noEmit` で型を検査する。`runtime/web/` は自動生成される。配布先と SHA-256 は `runtime.yaml` に記載し、作業場所に固有の絶対経路を設定に保存しない。

機能ごとの入力定義と実装は `app/features/` に置く。機能間の通信では発行内容と購読先を `app/units/` に宣言する。各入口に個別の処理を重複して実装しない。
