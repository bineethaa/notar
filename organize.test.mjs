import { test } from "node:test";
import assert from "node:assert/strict";
import { suggest } from "./organize.mjs";
test("Local classifier learns folders and labels and marks tasks", () => {
  const a = {
    name: "Inbox.md",
    body: "- [ ] Review camera aperture and portrait lighting",
  };
  const files = [
    a,
    {
      name: "Art/Lens.md",
      body: "camera aperture lighting portrait #photography",
    },
    { name: "Food/Recipe.md", body: "Sourdough yeast bread #baking" },
  ];
  const r = suggest(a, files);
  assert.equal(r.folder, "Art");
  assert.equal(r.choices[0], "#photography");
  assert.equal(r.flag, "#follow-up");
  assert.equal(suggest(a, [a]).folder, "");
  assert.equal(suggest({ ...a, body: "urgent" }, []).flag, "#important");
});
