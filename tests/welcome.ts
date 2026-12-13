const observe = new MutationObserver(() => {
  const guide = document.querySelector<HTMLElement>("#welcome");
  const input = document.querySelector<HTMLInputElement | HTMLTextAreaElement>("#prop-text");
  const selected = document.querySelector<HTMLSelectElement>("#op");
  if (document.body.dataset.ready && guide?.offsetHeight && input?.offsetWidth &&
      getComputedStyle(guide).visibility === "visible" &&
      guide.innerText.includes("Try the example") && input.value === "Hello, Workbench!" &&
      selected?.value === "guide.start") {
    observe.disconnect();
    const language = document.querySelector<HTMLButtonElement>("#language");
    const run = document.querySelector<HTMLButtonElement>("#run");
    const scenario = document.querySelector("label[for=prop-scenario]");
    const shortcut = Array.from(document.querySelectorAll(".bar button")).find(button => button.textContent === "Tests") ?? null;
    const label = (el: Element | null) => el?.textContent;
    if (!language || label(run) !== "Run" || label(scenario) !== "Scenario" || label(shortcut) !== "Tests") return;
    input.value = "Unsubmitted text";
    language.click();
    if (label(run) !== "実行" || !guide.innerText.includes("入力例を試す") || label(shortcut) !== "試験") return;
    language.click();
    if (label(run) === "Run" && input.value === "Unsubmitted text" && selected.value === "guide.start") {
      void fetch("/visible");
    }
  }
});
observe.observe(document.body, {attributes: true});
