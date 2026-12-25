import React, { useState } from "react";
import { providers, local, redact } from "./providers.mjs";
import { X, Sparkles, Tags } from "lucide-react";
import { tags } from "./organize.mjs";
import "./controls.css";
async function send(data) {
  if(window.NotarMac)return window.NotarMac.request({...data,op:"analyze",approved:true})
  const res = await fetch("/ai", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...data, approved: true }),
  });
  if (!res.ok) throw Error((await res.text()).slice(0, 160));
  return res.json();
}
export function Connections({ config, save }) {
  const [c, C] = useState(config),
    [message, M] = useState(""),
    [pending, P] = useState(false);
  const update = (x) => {
    C({ ...c, ...x });
    M("");
  };
  const offline = c.provider === "Offline";
  return (
    <section className="connect">
      <h3>AI providers</h3>
      <label>
        Provider
        <select
          disabled={pending}
          value={c.provider}
          onChange={(e) => {
            C({ provider: e.target.value, key: "", model: "" });
            M("");
          }}
        >
          {Object.keys(providers).map((p) => (
            <option key={p}>{p}</option>
          ))}
        </select>
      </label>
      {offline ? (
        <p>
          Local suggestions use the notes in this vault. No network connection
          required.
        </p>
      ) : (
        <>
          <label>
            Model ID
            <input
              value={c.model}
              onChange={(e) => update({ model: e.target.value })}
              placeholder="Model name from your provider"
            />
          </label>
          <label>
            API key {local(c.provider) && "(optional)"}
            <input
              type="password"
              autoComplete="off"
              value={c.key}
              onChange={(e) => update({ key: e.target.value.trim() })}
              placeholder="Session only"
            />
          </label>
          <p>
            Keys stay in memory until you reload or switch providers. Testing
            sends a short prompt to {new URL(providers[c.provider]).host} and
            may incur a charge. No notes are included.
          </p>
          <button
            type="button"
            disabled={pending}
            onClick={async () => {
              P(true);
              M("Testing…");
              try {
                await send({ ...c, test: true });
                M("Connection verified");
              } catch (e) {
                M(e.message);
              } finally {
                P(false);
              }
            }}
          >
            Test connection
          </button>
        </>
      )}
      <div role="status">{message}</div>
      <button
        type="button"
        className="primary"
        disabled={pending}
        onClick={() => {
          save(c);
          M("Active for this session · " + c.provider);
        }}
      >
        Use {c.provider}
      </button>
    </section>
  );
}
export function Analysis({ config, note, files, accept, settings }) {
  const [preview, V] = useState(false),
    [text, T] = useState(() => redact(note.body).slice(0, 24000)),
    [include, I] = useState(false),
    [busy, B] = useState(false),
    [error, E] = useState("");
  if(window.NotarMac?.connection)config={provider:window.NotarMac.connection.name,model:window.NotarMac.connection.model};
  const folders = files
    .filter((x) => x.folder)
    .map((x) => x.name)
    .slice(0, 100);
  if (config.provider === "Offline")
    return (
      <button type="button" onClick={settings}>
        Connect an AI provider…
      </button>
    );
  return (
    <div className="analysis">
      <button type="button" onClick={() => V(!preview)}>
        <Sparkles />{" "}
        {preview ? "Hide preview" : "Review what to send to " + config.provider}
      </button>
      {preview && (
        <>
          <p>
            Edit the excerpt before sending. Automatic masking may miss
            sensitive information. Only the text below and any folder names you
            select will be shared. Provider charges may apply.
          </p>
          <textarea
            aria-label="AI excerpt"
            maxLength={24000}
            value={text}
            onChange={(e) => T(e.target.value)}
          />
          <label>
            <input
              type="checkbox"
              checked={include}
              onChange={(e) => I(e.target.checked)}
            />
            Include folder names for sorting
          </label>
          {include && <p>{folders.join(" · ")}</p>}
          <button
            type="button"
            disabled={busy}
            onClick={async () => {
              B(true);
              E("");
              try {
                accept(
                  await send({
                    ...config,
                    text,
                    folders: include ? folders : [],
                  }),
                );
                V(false);
              } catch (e) {
                E(e.message + " Local suggestions remain available.");
              } finally {
                B(false);
              }
            }}
          >
            {busy
              ? "Analyzing…"
              : "Send to " + config.provider + " · " + config.model}
          </button>
          <p role="status">{error}</p>
        </>
      )}
    </div>
  );
}
export function TagEditor({ body, files, change, close }) {
  const [input, I] = useState(""),
    [error, E] = useState("");
  const existing = tags(body);
  const options = [
    ...new Set(files.filter((x) => !x.folder).flatMap((x) => tags(x.body))),
  ].filter((t) => !existing.includes(t));
  return (
    <div className="shade">
      <form
        className="tagger"
        onSubmit={(e) => {
          e.preventDefault();
          const added = input
            .trim()
            .split(/[,\s]+/)
            .filter(Boolean)
            .map((t) => "#" + t.replace(/^#/, ""));
          if (
            !added.length ||
            added.some((t) => !/^#[\p{L}\d_-]+(?:\/[\p{L}\d_-]+)*$/u.test(t))
          )
            return E(
              "Use letters, numbers, dashes or underscores. Separate levels with /.",
            );
          const unique = [...new Set(added)].filter(
            (t) => !existing.some((o) => o.toLowerCase() === t.toLowerCase()),
          );
          if (!unique.length) return E("These tags are already present.");
          change(
            body +
              (body.endsWith("\n") ? "\n" : "\n\n") +
              unique.join(" ") +
              "\n",
          );
          close();
        }}
      >
        <div className="bar">
          <Tags />
          <strong>Add tags</strong>
          <span className="grow" />
          <button type="button" onClick={close}>
            <X />
          </button>
        </div>
        <p>{existing.join("  ") || "No tags on this note"}</p>
        <input
          autoFocus
          aria-label="New tags"
          value={input}
          onChange={(e) => I(e.target.value)}
          placeholder="work, ideas, technology/ai"
        />
        {options
          .filter((t) =>
            t.toLowerCase().includes(input.split(/[,\s]/).at(-1).toLowerCase()),
          )
          .slice(0, 25)
          .map((t) => (
            <button
              type="button"
              className="tag"
              key={t}
              onClick={() => I(input.replace(/[^,\s]*$/, t + " "))}
            >
              {t}
            </button>
          ))}
        <p role="status">{error}</p>
        <button className="primary">Add tags</button>
      </form>
    </div>
  );
}
