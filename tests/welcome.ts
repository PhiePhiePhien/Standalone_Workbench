const observe = new MutationObserver(() => {
  const guide = document.querySelector<HTMLElement>("#welcome");
  const input = document.querySelector<HTMLInputElement | HTMLTextAreaElement>("#prop-text");
  const selected = document.querySelector<HTMLSelectElement>("#op");
  if (document.body.dataset.ready && guide?.offsetHeight && input?.offsetWidth &&
      getComputedStyle(guide).visibility === "visible" &&
      guide.innerText.includes("入力例を試す") && input.value === "Hello, Workbench!" &&
      selected?.value === "guide.start") {
    observe.disconnect();
    void fetch("/visible");
  }
});
observe.observe(document.body, {attributes: true});
