def start(text, scenario):
    if scenario == "bug":
        raise RuntimeError("Demonstration only")
    return {
        "受け取った本文": text,
        "操作案内": [
            "「入力を保存」で本文を共有できます。CLI の active または MCP の workbench.active で実行できます。",
            "「入力不備を試す」で入力の検査結果を確認できます。",
            "実行例を bug に変えて実行すると、例外の種類と発生箇所が表示されます。通常の実行には normal を選びます。",
            "履歴を選ぶと、再実行せずにその結果と command_id を確認できます。"
        ]
    }
