import { analyze } from "./providers.mjs";
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
import { randomUUID } from "node:crypto";
const port = Number(process.env.PORT || 4318),
  host = "127.0.0.1:" + port;
const root = path.resolve(process.env.VESPER_HOME || "Vesper Vault");
if (!fs.existsSync(root)) fs.cpSync("starter", root, { recursive: true });
function target(name) {
  const parts = name.split("/");
  let p = root;
  for (const part of parts) {
    if (!part.trim() || part.startsWith(".") || /[\\:\x00-\x1f]/.test(part))
      throw Error("Invalid name");
    p = path.join(p, part);
    if (fs.lstatSync(p, { throwIfNoEntry: false })?.isSymbolicLink())
      throw Error("Unsupported link");
  }
  return p;
}
function list(dir = root) {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((d) => {
    const p = path.join(dir, d.name),
      name = path.relative(root, p);
    if (d.name.startsWith(".")) return [];
    if (d.isDirectory()) return [{ name, folder: true }, ...list(p)];
    return d.isFile() && /\.md$/i.test(name)
      ? [
          {
            name,
            modified: fs.statSync(p).mtimeMs,
            body: fs.readFileSync(p, "utf8"),
          },
        ]
      : [];
  });
}
http
  .createServer(async (req, res) => {
    res.setHeader("Cache-Control", "no-store");
    try {
      if (
        req.headers.host !== host ||
        (req.headers.origin && req.headers.origin !== "http://" + host)
      )
        throw Error("Local only");
      if (req.url === "/ai") {
        if (
          req.method !== "POST" ||
          req.headers.origin !== "http://" + host ||
          req.headers["content-type"] !== "application/json"
        )
          throw Error("Invalid AI request");
        let raw = "";
        req.setEncoding("utf8");
        for await (const c of req) {
          raw += c;
          if (raw.length > 130000) throw Error("Request too large");
        }
        let data;
        try {
          data = JSON.parse(raw);
        } catch {
          throw Error("Invalid request");
        }
        res.setHeader("Content-Type", "application/json");
        return res.end(JSON.stringify(await analyze(data)));
      }
      if (req.url === "/api") {
        res.setHeader("Content-Type", "application/json");
        if (req.method === "GET") return res.end(JSON.stringify(list()));
        if (
          req.method !== "POST" ||
          req.headers["content-type"] !== "application/json"
        )
          throw Error("Invalid request");
        let raw = "";
        req.setEncoding("utf8");
        for await (const c of req) {
          raw += c;
          if (raw.length > 16000000) throw Error("Note too large");
        }
        const { op, name, to, body, previous } = JSON.parse(raw),
          p = target(name);
        if (op === "folder") fs.mkdirSync(p);
        else {
          if (!name.endsWith(".md")) throw Error("Expected Markdown");
          if (op === "create") fs.writeFileSync(p, body, { flag: "wx" });
          else {
            if (previous !== fs.readFileSync(p, "utf8"))
              throw Error(
                "Note changed on disk. Copy your edits before reloading.",
              );
            if (op === "save") {
              const tmp = path.join(path.dirname(p), "." + randomUUID());
              fs.writeFileSync(tmp, body, { flag: "wx" });
              fs.renameSync(tmp, p);
            } else if (op === "trash") {
              const bin = path.join(root, ".trash");
              if (!fs.existsSync(bin)) fs.mkdirSync(bin);
              if (fs.lstatSync(bin).isSymbolicLink())
                throw Error("Invalid trash");
              fs.renameSync(
                p,
                path.join(bin, randomUUID() + "-" + path.basename(p)),
              );
            } else if (op === "move" && to.endsWith(".md")) {
              const dest = target(to);
              if (fs.existsSync(dest)) throw Error("Name already exists");
              fs.renameSync(p, dest);
            } else throw Error("Invalid operation");
          }
        }
        return res.end("{}");
      }
      const file = req.url === "/" ? "index.html" : req.url.slice(1);
      if (!/^(index.html|notar.png|assets\/[\w.-]+)$/.test(file))
        throw Error("Missing");
      const data = fs.readFileSync("dist/" + file);
      res.setHeader(
        "Content-Type",
        {
          html: "text/html",
          css: "text/css",
          js: "text/javascript",
          png: "image/png",
          woff2: "font/woff2",
        }[file.split(".").pop()] || "application/octet-stream",
      );
      res.end(data);
    } catch (e) {
      res.writeHead(400);
      res.end(e.message);
    }
  })
  .listen(port, "127.0.0.1", () => console.log("Notar http://" + host));
