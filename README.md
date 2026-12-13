# Standalone Workbench

**English** · [日本語](README.ja.md)

Standalone Workbench is a Python application template for people and AI agents who develop and test software together on the same machine.

## Why Standalone Workbench exists

### Use loose coupling to limit what an agent needs to understand and change

When features depend on each other’s internals, even a small edit can require an agent to read several implementations, trace the effects of the change, and update related code. The more of the application the agent has to consider, the more work each change takes.

The [editor and character counter](app/units/) illustrate how to keep changes local. Each runs in its own process with its own GUI, CLI, MCP endpoint, and storage. They exchange results through publish/subscribe messaging. As long as the message fields and their meanings stay the same, an agent can change the counting rules without touching the editor. If the counter stops, editing can continue. When the counter restarts, it retrieves missed results from the editor’s retained history.

### Give people and agents the same view through the GUI, CLI, and MCP

If the input on your screen differs from what an agent ran, you can be discussing the same operation and still disagree about the result. All three interfaces share the same [operation definitions and implementations](app/features/). Within a unit and session, they also share saved inputs and execution history.

For example, you can save input in the GUI, have an agent run it through MCP, and see the result on the original screen. If an exception occurs, you can both see where it happened. If the connection drops, you can use the same `command_id` to look up the recorded result.

### Use automated tests to support human review

An AI agent can write code faster than a person can check it. By the time someone spots a regression, several more changes may have landed. Automated tests let people and agents repeat the same checks under the same conditions after each change. The [default test](tests/test_welcome.py) checks that the guide and input field appear on first launch. Developers and agents decide which additional tests to write and run.

### Use standalone runtimes to protect existing environments

When an agent changes a shared environment for one task, other applications can stop working. For example, upgrading a dependency in a shared Python environment can break a program that requires the older version. Workbench keeps its own Python and Node.js distributions under `runtime/` so setup can leave the machine’s existing runtimes alone.

[runtime.yaml](runtime.yaml) lists URLs and SHA-256 digests for direct downloads. Downloads share the same proxy settings. The launcher downloads optional tools such as Git and FFmpeg individually on first use. The launcher resolves paths relative to its location, so you can move the prepared environment with the project between machines with the same OS and CPU architecture.

## First launch

Run these commands from the directory containing this README.

On Windows, open PowerShell and run the launcher.

```powershell
.\bin\pipe.cmd start
```

On macOS or Linux, use Bash.

```sh
bash bin/pipe.sh start
```

On first launch, Workbench downloads [CPython 3.12.16 (build 20261211)](https://github.com/astral-sh/python-build-standalone/releases/tag/20261211) from [Python Build Standalone](https://github.com/astral-sh/python-build-standalone). It selects the URL for your platform from [runtime.yaml](runtime.yaml), verifies the SHA-256 digest, and extracts Python under `runtime/`.

The GUI opens in English. The language button at the top switches between English and Japanese without clearing your input.

The GUI also uses the project’s own Node.js and TypeScript compiler. It checks [ui.ts](app/web/ui.ts) in strict mode and writes browser JavaScript under `runtime/web/`. Subsequent launches reuse the build unless the source or settings change. No system installation of Python, pip, Node.js, or TypeScript is required.

1. In **Getting started**, edit the text and click **Run**. The result shows your input, a unique `command_id`, and the next actions.
2. Click **Save input**. Run `cli active` from the CLI or call `workbench.active` through MCP. The result appears in the GUI for the same session.
3. Click **Try invalid input** to see a validation error without changing the saved input. To see an exception and its location, set **Scenario** to `bug` and click **Run**. Select `normal` to return to the regular example.
4. Click **Tests**, leave `welcome` selected, and click **Run** to check the first-run guide in an empty temporary directory.

On Windows, `bin\pipe.cmd` invokes `bin\lib\pipe.ps1`. On macOS and Linux, pass the same arguments to `bash bin/pipe.sh`.

## Run standalone development tools

The `tool` command runs independently of the workbench and Python Build Standalone (PBS). Use `tool list` to see the available commands without downloading anything. Arguments after the tool name go directly to that tool.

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

### Commands and distributions

| Commands | Distribution |
| --- | --- |
| Workbench itself | [Python Build Standalone](https://github.com/astral-sh/python-build-standalone) · [CPython 3.12.16 (build 20261211)](https://github.com/astral-sh/python-build-standalone/releases/tag/20261211) |
| `node`, `npm`, `npx` | [Node.js 22.23.1](https://nodejs.org/download/release/v22.23.1/) |
| `tsc` | [TypeScript 5.9.3](https://www.npmjs.com/package/typescript/v/5.9.3) |
| `uv`, `uvx` | [astral-sh/uv 0.13.5](https://github.com/astral-sh/uv/releases/tag/0.13.5) |
| `git` | [MinGit 2.56.1.2](https://github.com/git-for-windows/git/releases/tag/v2.56.1.windows.2) (Windows) · [dugite-native 2.56.1](https://github.com/desktop/dugite-native/releases/tag/v2.56.1) (Linux, macOS) |
| `cmake` | [CMake 4.5.1](https://github.com/Kitware/CMake/releases/tag/v4.5.1) |
| `ninja` | [Ninja 1.13.2](https://github.com/ninja-build/ninja/releases/tag/v1.13.2) (Windows, macOS) · [Ninja_jll 1.13.2](https://github.com/JuliaBinaryWrappers/Ninja_jll.jl/releases/tag/Ninja-v1.13.2%2B0) (Linux) |
| `rg` | [ripgrep 16.0.0](https://github.com/BurntSushi/ripgrep/releases/tag/16.0.0) |
| `pkg-config` | [JuliaBinaryWrappers/pkgconf_jll.jl (pkgconf-v3.0.0)](https://github.com/JuliaBinaryWrappers/pkgconf_jll.jl/releases/tag/pkgconf-v3.0.0) · Windows ARM64 [MSYS2 pkgconf 3.0.9-1](https://repo.msys2.org/mingw/clangarm64/mingw-w64-clang-aarch64-pkgconf-1~3.0.9-1-any.pkg.tar.zst) |
| `ffmpeg` | [binmgr/ffmpeg v9.1](https://github.com/binmgr/ffmpeg/releases/tag/v9.1) |

Each tool has its own download URL and SHA-256 digest in [runtime.yaml](runtime.yaml). For example, `tool rg` downloads only ripgrep. The launcher verifies the download before installing it under `runtime/tools/`. Later calls reuse the local copy, even after a move. Downloads use the same `proxy.yaml` settings as Workbench. The `tsc` command also needs the local Node.js runtime. Windows ARM64 needs a Zstandard-capable `tar.exe` for pkg-config.

## Two independent units, each with a GUI and CLI

Each unit has its own listening address, credentials, saved input, execution history, and records of published and received messages. You can start either unit without launching the first-run guide.

```powershell
.\bin\pipe.cmd unit editor start
.\bin\pipe.cmd unit counter start
```

- In [editor](app/units/editor.json), convert the text. The editor publishes the result to `document.converted`.
- In [counter](app/units/counter.json), find the text under **Received results**. Click **Use as input**, then **Run** to count the characters. The counter publishes the result to `document.counted`.
- The counts appear under **Received results** in the editor. Receiving a message does not automatically run an operation.

You can also use the CLI. When you specify a unit and omit the operation name after `run`, the launcher uses the first operation in that unit’s definition. Delivery is asynchronous. If the result has not arrived yet, check `inbox` again.

```powershell
.\bin\pipe.cmd unit editor discover
.\bin\pipe.cmd unit editor run --prop text=Example
.\bin\pipe.cmd unit counter cli inbox
.\bin\pipe.cmd unit counter run --prop text=EXAMPLE
.\bin\pipe.cmd unit editor cli inbox
```

The publisher can keep publishing while the subscriber is stopped. When the subscriber restarts, it resumes retrieving messages it missed. Reopen the restarted unit’s GUI using its new launch URL.

```powershell
.\bin\pipe.cmd unit counter resident stop
.\bin\pipe.cmd unit editor run --prop text=second
.\bin\pipe.cmd unit counter start
```

## Operation discovery and diagnostics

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

`guide` and `discover` do not execute operations. `debug` returns troubleshooting steps even if it cannot load the operation definitions. If the connection drops, look up the result with the original session and `command_id`. The response includes CLI arguments and MCP call examples in `summary.agent_guidance.next_actions`.

The CLI exits with code 0 on success, 1 if the operation fails, 2 for invalid input, and 3 for connection or related errors.

## MCP

The MCP server uses stdio. On Windows, the MCP host invokes `bin/lib/pipe.ps1` directly through PowerShell. Set the MCP host’s working directory to the repository root so the relative path resolves correctly. For the main workbench, remove the two arguments `"unit", "editor"`. For the counter, replace `editor` with `counter`.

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

On macOS and Linux, set `command` to `bash` and `args` to `["./bin/pipe.sh", "unit", "editor", "mcp"]`.

Use `tools/list` to discover operations. `workbench.guide` returns usage instructions, `workbench.debug` returns diagnostic steps, `workbench.state` returns saved input and execution history, and `workbench.inbox` returns messages received through subscriptions. To retrieve a specific result, pass the original `command_id` to `workbench.receipt`.

## Moving the workbench

Stop the main resident and each running unit with `resident stop` before moving the directory. Move the entire directory, including `runtime/` and any local `proxy.yaml`, to a machine with the same OS and architecture. Run the launcher from its new location. It resolves files relative to the launcher, regardless of your current directory. Reopen the GUI with the new launch URL. For MCP, launch the host from the new root or set its working directory there. The example paths stay the same. If you set `WORKBENCH_HOME` to a relative path, it resolves from the repository root.

## Tests

Test launchers live under `tests/`. With no arguments, the test launcher checks only the first-run guide. Developers and agents decide which additional tests to define and run.

```powershell
.\tests\test.ps1
.\tests\test.ps1 full
```

On Windows, `.\bin\pipe.cmd test` also runs the same suite. On macOS and Linux, use `bash tests/test.sh`. In the main workbench, the GUI, CLI, and MCP all expose the same suites through the `suite` parameter of `checks.run`.

| Suite | What it checks |
| --- | --- |
| `welcome` | Initial HTML, operation definitions, sample input, rendered English labels, and switching to Japanese and back without losing input |
| `fast` | Input validation, diagnostics, result lookup, and duplicate execution prevention |
| `integration` | The fast suite plus interaction across interfaces, feature replacement, forced process termination, and reconnection |
| `quality` | Dependencies, download URLs, SHA-256 digest format, inherited proxy settings, and offline tool startup after a move |
| `full` | All tests |

If Edge, Chrome, and Chromium are all unavailable, the runner records the rendering test as `skipped`. The report gives the overall result in `ok` and individual outcomes in `passed`, `failures`, and `skipped`. Tests use temporary storage. When you start a test from the running GUI, only the test report appears in the regular execution history.

## Runtime downloads and network settings

- [runtime.yaml](runtime.yaml) lists download URLs and SHA-256 digests for x64 and ARM64 builds on Windows, macOS, and Linux with glibc. Windows uses PowerShell 5.1 or later and tar. Downloads that bypass the proxy on Windows use curl.exe. macOS and Linux use Bash, curl, tar, and either sha256sum or shasum.
- Copy [proxy.example.yaml](proxy.example.yaml) to `proxy.yaml`. Blank values inherit the launch environment. Values for `HTTP_PROXY` and `HTTPS_PROXY` apply to the launcher and its child processes. The launcher merges `NO_PROXY` with inherited exclusions and local addresses. Write one `name: value` pair per line. The launcher leaves user and operating system settings unchanged.
- Git ignores `runtime/` and `proxy.yaml`. The URL returned by `start --no-browser` contains an access token. Keep that URL and `resident.json` private. Each process listens only on `127.0.0.1`.
- The resident process exits after 900 seconds of inactivity by default. An open GUI continues to request updates. Use `resident stop` to stop the process and `resident restart` after changing definitions or code.

[Design and adding features (Japanese)](docs/design.md) · [Agent instructions (Japanese)](AGENTS.md)

## License

Standalone Workbench is licensed under the [Apache License, Version 2.0](LICENSE). Third-party software downloaded separately remains subject to its own license terms.
