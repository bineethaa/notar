import test from "node:test";
import assert from "node:assert/strict";
import { analyze, providers, redact } from "./providers.mjs";
test("Only approved requests leave the app, test sends no note and results are restricted", async () => {
  for (const provider of Object.keys(providers).slice(1)) {
    const config = {
      provider,
      model: "example",
      key: "fake",
      text: "private note",
      folders: ["Projects"],
    };
    let count = 0;
    const mock = async (url, options) => {
      count++;
      assert.equal(url, providers[provider]);
      assert.equal(options.redirect, "error");
      if (count === 1) assert.ok(!options.body.includes("private note"));
      const content =
        '{"tags":["#work","bad!","new tag"],"folder":"../outside"}';
      return Response.json({
        choices: [{ message: { content } }],
        content: [{ type: "text", text: content }],
      });
    };
    await assert.rejects(analyze(config, mock));
    assert.equal(count, 0);
    await analyze({ ...config, test: true, approved: true }, mock);
    assert.deepEqual(await analyze({ ...config, approved: true }, mock), {
      folder: null,
      choices: ["#work", "#new-tag"],
    });
  }
  assert.equal(redact("password: test"), "[hidden]");
});
