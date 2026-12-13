// Translate labels only. Operation IDs, user input and stored results stay unchanged.
const english = new Map<string, string>([
  ["本文", "Text"], ["実行例", "Scenario"], ["変換方法", "Conversion"],
  ["試験", "Tests"], ["試験範囲", "Test suite"], ["文字数と行数", "Character and line counts"],
  ["大文字と小文字の変換", "Change case"], ["文章の変換", "Text editor"], ["文字数の集計", "Character counter"],
  ["本文を変えて実行すると、入力と次の操作が表示されます。bug を選ぶと、実行中に例外が起きたときの表示を試せます。",
    "Edit the text and click Run to see the input and next actions. Choose bug to try an exception."],
  ["空白と改行を含む文字数、行数、UTF-8 での長さを返す。",
    "Count characters (including spaces and line breaks), lines and UTF-8 bytes."],
  ["本文の英字などを大文字、または小文字に変換する。", "Convert text to uppercase or lowercase."],
  ["welcome は初回案内、fast は入力と実行、integration はさらに入口間の連携、quality は構成と取得先、full は全件を調べます。試験には一時領域を使います。",
    "Choose welcome for the first-run guide, fast for inputs and execution, integration for interactions, quality for configuration and downloads, or full for all tests. Tests use temporary storage."],
  ["入力欄に反映", "Use as input"], ["完了", "Done"], ["まだ実行していません。", "No runs yet."],
  ["● 接続済み", "● Connected"], ["接続切れ", "Disconnected"],
  ["診断結果", "Diagnostics"], ["入力を保存しました", "Input saved"],
  ["実行結果が不明です", "Run status unknown"],
  ["再実行せず、同じ番号で照会してください。", "Look up this command ID before trying again."],
  ["接続できません。start で画面を開き直してください。", "Connection failed. Use start to reopen the workbench."],
  ["共有先には半角英数字と . _ - を使います。", "Use letters A–Z, numbers, dots, underscores or hyphens for the session."],
  ["保存した入力がありません。", "No input saved."],
  ["操作と入力例を確認する", "Inspect the operation and example input"],
  ["保存した入力と履歴を読む", "Read saved input and history"],
  ["保存した入力を実行する", "Run saved input"], ["保存した入力で実行する", "Run saved input"],
  ["不具合を調べる", "Diagnose a problem"], ["購読した結果を確認する", "View received results"],
  ["通信が途切れたときは再実行せず、同じ session と command_id で結果を照会します。",
    "If the connection drops, look up the result with the original session and command_id before retrying."],
  ["操作定義を読めない場合は checks の順に登録名と記述を確認します。", "If definitions cannot be loaded, inspect the files in the order shown under checks."],
  ["常駐処理の起動失敗時は runtime 配下の resident.log を確認します。", "If startup fails, check resident.log under runtime/."],
  ["処理を修正した後は resident restart で変更を反映します。", "Run resident restart after changing the implementation."],
  ["処理中に例外が発生しました。", "The operation raised an exception."],
  ["同じ実行の結果を照会する", "Look up this result"],
  ["定義と診断手順を確認する", "Check the definition and diagnostic steps"],
  ["入力名、型、必須項目を入力例と照合してください。", "Check field names, types and required inputs against the example."],
  ["例外の種類と該当行を確認してください。", "Check the exception type and source line."],
  ["共有中の入力と履歴を確認する", "Review shared input and history"],
  ["resident.log を確認してください。", "Check resident.log."],
  ["試験の失敗箇所を確認してください。", "Review the failed tests."],
  ["「入力を保存」で本文を共有できます。CLI の active または MCP の workbench.active で実行できます。",
    "Click Save input, then use cli active or workbench.active through MCP."],
  ["「入力不備を試す」で入力の検査結果を確認できます。", "Click Try invalid input to see a validation error."],
  ["実行例を bug に変えて実行すると、例外の種類と発生箇所が表示されます。通常の実行には normal を選びます。",
    "Set Scenario to bug to see an exception and its location. Select normal to return to the regular example."],
  ["履歴を選ぶと、再実行せずにその結果と command_id を確認できます。",
    "Open History to see the result and command_id without running the operation again."]
]);

const translate = (text: string) => english.get(text) ?? text;

function setLabel(node: HTMLElement, ja: string, en = translate(ja)) {
  node.dataset.ja = ja;
  node.dataset.en = en;
  node.textContent = document.documentElement.lang === "ja" ? ja : en;
}

// Only the bundled guide has translatable instructions. Never translate the user's text.
function showOutput(box: HTMLElement, result: Result) {
  const output = result.output ?? result.draft;
  const raw = JSON.stringify(output, null, 2);
  if (result.operation === "guide.start" && output && typeof output === "object" &&
      "受け取った本文" in output && "操作案内" in output && Array.isArray(output.操作案内)) {
    const view = {text: output.受け取った本文, instructions: output.操作案内.map(translate)};
    setLabel(box, raw, JSON.stringify(view, null, 2));
  } else {
    box.textContent = raw;
  }
}

function setLanguage(lang: "en" | "ja") {
  document.documentElement.lang = lang;
  const button = document.getElementById("language")!;
  button.lang = lang === "en" ? "ja" : "en";
  button.textContent = lang === "en" ? "日本語" : "English";
  document.querySelectorAll<HTMLElement>("[data-ja]").forEach(node => {
    node.textContent = node.dataset[lang]!;
  });
}

document.querySelectorAll<HTMLElement>("[data-ja]").forEach(node => {
  node.dataset.en = node.textContent!;
  english.set(node.dataset.ja!, node.textContent!);
});
setLanguage(sessionStorage.getItem("language") === "ja" ? "ja" : "en");
document.getElementById("language")!.onclick = () => {
  const lang = document.documentElement.lang === "en" ? "ja" : "en";
  sessionStorage.setItem("language", lang);
  setLanguage(lang);
};
