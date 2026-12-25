import test from "node:test";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { mkdtempSync, rmSync, readFileSync, symlinkSync } from "node:fs";
import { once } from "node:events";
test("Markdown vault lifecycle, conflicts and boundaries", async () => {
  const temp = mkdtempSync("/tmp/vesper-test-");
  const child = spawn(process.execPath, ["server.mjs"], {
    env: { ...process.env, PORT: "43519", VESPER_HOME: temp },
  });
  try {
    await once(child.stdout, "data");
    const call = (data) =>
      fetch(
        "http://127.0.0.1:43519/api",
        data
          ? {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify(data),
            }
          : {},
      );
    const name = "Ideas/Check.md",
      body = "# Hello",
      previous = "New content";
    assert.equal((await call({ op: "folder", name: "Ideas" })).status, 200);
    assert.equal((await call({ op: "create", name, body })).status, 200);
    assert.equal((await call({ op: "create", name, body })).status, 400);
    assert.equal(
      (await call({ op: "save", name, previous: body, body: previous })).status,
      200,
    );
    assert.equal(
      (await call({ op: "save", name, previous: body, body: "bad" })).status,
      400,
    );
    assert.equal(readFileSync(temp + "/" + name, "utf8"), previous);
    assert.equal(
      (await call({ op: "move", name, to: "New.md", previous })).status,
      200,
    );
    assert.equal(
      (await call({ op: "trash", name: "New.md", previous })).status,
      200,
    );
    assert.equal((await (await call()).json()).length, 1);
    symlinkSync("/tmp", temp + "/outside");
    for (const n of ["../escape.md", "outside/escape.md", ".trash/secret.md"])
      assert.equal((await call({ op: "create", name: n, body })).status, 400);
  } finally {
    child.kill();
    rmSync(temp, { recursive: true, force: true });
  }
});
