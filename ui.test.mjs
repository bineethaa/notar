import test from "node:test";
import assert from "node:assert/strict";
import { JSDOM } from "jsdom";
import { readFileSync } from "node:fs";
import { setTimeout as wait } from "node:timers/promises";
test("Read, follow link, edit, check task and open graph", async () => {
  const dom = new JSDOM(readFileSync("dist/index.html", "utf8"), {
    url: "http://127.0.0.1:4317",
  });
  for (const k of [
    "window",
    "document",
    "localStorage",
    "NodeFilter",
    "DOMParser",
    "innerWidth",
    "HTMLElement",
    "MutationObserver",
    "Node",
    "Event",
  ])
    globalThis[k] = dom.window[k];
  globalThis.alert = (message) => {
    throw Error(message);
  };
  globalThis.self = window;
  globalThis.requestAnimationFrame = (fn) => setTimeout(fn, 1);
  globalThis.getComputedStyle = window.getComputedStyle;
  window.HTMLElement.prototype.attachEvent = () => {};
  window.HTMLElement.prototype.detachEvent = () => {};
  HTMLElement.prototype.scrollTo = () => {};
  const notes = ["Welcome to Notar", "Projects/Project Atlas"].map((n) => ({
    name: n + ".md",
    body: readFileSync("starter/" + n + ".md", "utf8"),
  }));
  let saved;
  globalThis.fetch = async (u, opt) => {
    if (opt?.body) saved = JSON.parse(opt.body);
    return Response.json(notes);
  };
  const el = (s) => document.querySelector(s);
  await import("./dist" + el("script").getAttribute("src"));
  for (let i = 0; i < 50 && !el("article"); i++) await wait(20);
  assert.equal(el("h1").textContent, "Welcome to Notar");
  el("article input").click();
  await wait(450);
  assert.match(saved.body, /\[ \] Open your first note/);
  el('[data-note="Project Atlas"]').click();
  await wait(50);
  assert.equal(el("h1").textContent, "Project Atlas");

  assert.ok(el(".library .preview"));
  el('[title="Pin note"]').click();
  await wait(70);
  assert.ok(el(".preview strong svg"));
  el('[title="Organize with AI"]').click();
  await wait(70);
  assert.ok(el(".review"));
  assert.match(el(".review").textContent, /#follow-up/);
  el(".review .primary").click();
  await wait(500);
  assert.match(saved.body, /#follow-up/);
  el('[title="Edit note"]').click();
  await wait(50);
  assert.match(el("textarea").value, /Project Atlas/);
  const editor = el("textarea");
  const original = editor.value;
  const start = original.indexOf("Project Atlas");
  editor.setSelectionRange(start, start + 13);
  el('[title="Bold"]').click();
  await wait(80);
  assert.match(editor.value, /\*\*Project Atlas\*\*/);
  el('[title="Bold"]').click();
  await wait(80);
  assert.equal(editor.value, original);
  assert.ok(el(".previews h3"));
  el('[title="Add tags"]').click();
  await wait(80);
  const field = el('[aria-label="New tags"]');
  Object.getOwnPropertyDescriptor(
    window.HTMLInputElement.prototype,
    "value",
  ).set.call(field, "testing/notes, review");
  field.dispatchEvent(new window.Event("input", { bubbles: true }));
  await wait(100);
  el(".tagger .primary").click();
  await wait(600);
  assert.match(saved.body, /#testing\/notes #review/);
  const sort = el('[aria-label="Sort notes"]');
  sort.value = "Title A–Z";
  sort.dispatchEvent(new window.Event("change", { bubbles: true }));
  await wait(60);
  assert.equal(localStorage.vesperSort, "Title A–Z");
  el('[title="Settings"]').click();
  await wait(80);
  assert.equal(el(".connect select").options.length, 7);
  assert.equal(el(".connect select").value, "Offline");
  el(".connect select").value = "Anthropic";
  el(".connect select").dispatchEvent(
    new window.Event("change", { bubbles: true }),
  );
  await wait(80);
  assert.ok(el(".connect input[type=password]"));
  el('[title="Close"]').click();
  await wait(80);
  el('[title="Graph view"]').click();
  await wait(50);
  assert.equal(document.querySelectorAll("main .map circle").length, 2);
  dom.window.close();
});
