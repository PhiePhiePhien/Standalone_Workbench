# Standalone Workbench

[日本語](README.md) · **English**

Standalone Workbench is a Python application template for running the same operations through a GUI, a CLI, and MCP. It includes a first-run guide that works on its own and an example in which two independent processes exchange results through publish/subscribe messaging.

## First launch

Run these commands from the directory containing this README.

On Windows, open PowerShell and run the launcher.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\bin\pipe.ps1 start
```

On macOS or Linux, use Bash.

```sh
bash bin/pipe.sh start
```

On first launch, the launcher downloads Python from the URL in [runtime.yaml](runtime.yaml), verifies the SHA-256 digest, and extracts it into `runtime/`. It reuses that version on subsequent launches. It does not require a system installation of Python, pip, or Node.js. The GUI opens in a web browser on your computer.

The GUI labels are in Japanese. The steps below pair the labels you see with their English meanings.

1. In **はじめての操作** (Getting started), edit the text and click **実行** (Run). The response shows the input, the result, a unique `command_id` for the run, and the available next actions.
2. Click **入力を保存** (Save input). Run `cli active` from the CLI or call `workbench.active` through MCP. The result appears in the GUI for the same session.
3. Click **入力不備を試す** (Try invalid input) to see a validation error without changing the saved input. To see an exception type and its location, set **実行例** (Scenario) to `bug` and click **実行** (Run). Select `normal` to return to the regular example.
4. Select **試験** (Tests), leave `welcome` selected, and click **実行** (Run). The test checks the first-run guide in an empty temporary directory.

The remaining PowerShell examples use `.\bin\pipe.ps1` as shorthand for `powershell -NoProfile -ExecutionPolicy Bypass -File .\bin\pipe.ps1`. On macOS and Linux, pass the same arguments to `bash bin/pipe.sh`.

## Two independent units, each with a GUI and CLI

Each unit has its own listening address, credentials, saved input, execution history, and records of published and received messages. You can start either unit without launching the first-run guide.

```powershell
.\bin\pipe.ps1 unit editor start
.\bin\pipe.ps1 unit counter start
```

- In [editor](app/units/editor.json), convert the text. The editor publishes the result to `document.converted`.
- In [counter](app/units/counter.json), find the text under **購読した結果** (Received results). Click **入力欄に反映** (Use as input), then **実行** (Run) to count the characters. The counter publishes the result to `document.counted`.
- The counts appear under **購読した結果** in the editor. Receiving a message does not automatically run an operation.

You can also use the CLI. When you specify a unit and omit the operation name after `run`, the launcher uses the first operation in that unit’s definition. Delivery is asynchronous. If the result has not arrived yet, check `inbox` again.

```powershell
.\bin\pipe.ps1 unit editor discover
.\bin\pipe.ps1 unit editor run --prop text=Example
.\bin\pipe.ps1 unit counter cli inbox
.\bin\pipe.ps1 unit counter run --prop text=EXAMPLE
.\bin\pipe.ps1 unit editor cli inbox
```

The publisher can keep publishing while the subscriber is stopped. When the subscriber restarts, it resumes retrieving messages it missed. Reopen the restarted unit’s GUI using its new launch URL.

```powershell
.\bin\pipe.ps1 unit counter resident stop
.\bin\pipe.ps1 unit editor run --prop text=second
.\bin\pipe.ps1 unit counter start
```

## Operation discovery and diagnostics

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

`guide` and `discover` do not execute operations. `debug` returns troubleshooting steps even if it cannot load the operation definitions. If the connection drops, look up the result with the original session and `command_id`. The response includes CLI arguments and MCP call examples in `summary.agent_guidance.next_actions`.

The CLI exits with code 0 on success, 1 if the operation fails, 2 for invalid input, and 3 for connection or related errors.

## MCP

The MCP server uses stdio. In this Windows example, replace the absolute path with the path to your launcher. For the main workbench, remove the two arguments `"unit", "editor"`. For the counter, replace `editor` with `counter`.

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

On macOS and Linux, set `command` to `bash` and `args` to `["/path/to/bin/pipe.sh", "unit", "editor", "mcp"]`.

Use `tools/list` to discover operations. `workbench.guide` returns usage instructions, `workbench.debug` returns diagnostic steps, `workbench.state` returns saved input and execution history, and `workbench.inbox` returns messages received through subscriptions. To retrieve a specific result, pass the original `command_id` to `workbench.receipt`.

## Tests

With no arguments, the test launcher checks only the first-run guide. Developers and agents decide which additional tests to define and run.

```powershell
.\bin\test.ps1
.\bin\test.ps1 full
```

On macOS and Linux, use `bash bin/test.sh`. In the main workbench, the GUI, CLI, and MCP all expose the same suites through the `suite` parameter of `checks.run`.

| Suite | What it checks |
| --- | --- |
| `welcome` | Initial HTML, operation definitions, sample input, and the guide and input fields after rendering |
| `fast` | Input validation, diagnostics, result lookup, and duplicate execution prevention |
| `integration` | The fast suite plus interaction across interfaces, feature replacement, forced process termination, and reconnection |
| `quality` | Dependencies, download URLs, SHA-256 digest format, and inherited proxy settings |
| `full` | All tests |

If Edge, Chrome, and Chromium are all unavailable, the runner records the rendering test as `skipped`. The report gives the overall result in `ok` and individual outcomes in `passed`, `failures`, and `skipped`. Tests use temporary storage. When you start a test from the running GUI, only the test report appears in the regular execution history.

## Runtime downloads and network settings

- [runtime.yaml](runtime.yaml) lists download URLs and SHA-256 digests for x64 and ARM64 builds on Windows, macOS, and Linux with glibc. Windows uses PowerShell 5.1 or later and tar. Downloads that bypass the proxy on Windows use curl.exe. macOS and Linux use Bash, curl, tar, and either sha256sum or shasum.
- Copy [proxy.example.yaml](proxy.example.yaml) to `proxy.yaml`. Blank values inherit the launch environment. Values for `HTTP_PROXY` and `HTTPS_PROXY` apply to the launcher and its child processes. The launcher merges `NO_PROXY` with inherited exclusions and local addresses. Write one `name: value` pair per line. The launcher leaves user and operating system settings unchanged.
- Git ignores `runtime/` and `proxy.yaml`. The URL returned by `start --no-browser` contains an access token. Keep that URL and `resident.json` private. Each process listens only on `127.0.0.1`.
- The resident process exits after 900 seconds of inactivity by default. An open GUI continues to request updates. Use `resident stop` to stop the process and `resident restart` after changing definitions or code.

[Design and adding features (Japanese)](docs/design.md) · [Agent instructions (Japanese)](AGENTS.md)
