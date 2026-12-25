import React, { useState } from "react";
const recipes = [
  "Summarize",
  "Action items",
  "Decisions",
  "Suggest titles",
  "Related ideas",
];
export default function Ask({
  notes,
  active,
  selection,
  close,
  go,
  settings,
  append,
}) {
  const mac = window.NotarMac,
    profile = mac.connection;
  const [scope, setScope] = useState(selection ? "Selection" : "Current note"),
    [q, Q] = useState("Summarize"),
    [busy, B] = useState(false),
    [answer, A] = useState(""),
    [error, E] = useState("");
  const folders = Array.from(
    new Set(
      notes
        .map((n) => n.name.split("/").slice(0, -1).join("/"))
        .filter(Boolean),
    ),
  ).sort();
  const terms = Array.from(
    new Set(q.toLowerCase().match(/[\p{L}\d]{3,}/gu) || []),
  ).filter(
    (t) =>
      !"the and what are how who has can for from did was when this"
        .split(" ")
        .includes(t),
  );
  const score = (t) =>
    terms.reduce((s, w) => s + Number(t.toLowerCase().includes(w)), 0);
  const pool = notes.filter(
    (n) =>
      scope === "Vault" ||
      (scope.startsWith("/")
        ? n.name.startsWith(scope.slice(1) + "/")
        : n.name === active),
  );
  const sources = pool
    .map((n) => {
      const text = scope === "Selection" ? selection : n.body;
      const rank = score(n.name) * 3 + score(text);
      let start = 0;
      if (!recipes.includes(q) && text.length > 3800) {
        let best = 0;
        for (let i = 0; i < text.length; i += 1800) {
          const weight = score(text.slice(i, i + 1800));
          if (weight > best) {
            start = Math.max(0, i - 500);
            best = weight;
          }
        }
      }
      return {
        name: n.name,
        text: text.slice(start, start + (pool.length > 1 ? 3800 : 20000)),
        rank,
      };
    })
    .sort((a, b) => b.rank - a.rank)
    .slice(0, 5);
  const lines = sources
    .flatMap((s, i) =>
      s.text.split(/\n+/).map((line) => ({ i, line: line.trim() })),
    )
    .filter((x) => x.line && !/^# |^---$/.test(x.line));
  const hits = lines
    .filter(({ line }) =>
      q === "Action items"
        ? /\[ \]|\btodo\b|follow.up|next step/i.test(line)
        : q === "Decisions"
          ? /decid|decision|agreed|approved|chose/i.test(line)
          : recipes.includes(q) || score(line),
    )
    .sort((a, b) => score(b.line) - score(a.line))
    .slice(0, 6);
  function reset() {
    A("");
    E("");
  }
  async function ask() {
    B(true);
    reset();
    try {
      const res = await mac.request({
        op: "ask",
        question: q,
        sources: sources.map(({ name, text }) => ({ name, text })),
        approved: true,
        provider: profile.name,
        model: profile.model,
      });
      A(res.answer);
    } catch (e) {
      E(e.message);
    } finally {
      B(false);
    }
  }
  return (
    <div className="shade">
      <section className="askPanel" role="dialog" aria-label="Ask Notar">
        <header>
          <strong>Ask Notar</strong>
          <button onClick={close} aria-label="Close assistant">
            ×
          </button>
        </header>
        <select
          aria-label="Sources"
          disabled={busy}
          value={scope}
          onChange={(e) => {
            setScope(e.target.value);
            reset();
          }}
        >
          {selection && <option>Selection</option>}
          <option>Current note</option>
          <option value="Vault">Search vault</option>
          {folders.map((f) => (
            <option key={f} value={"/" + f}>
              Folder · {f}
            </option>
          ))}
        </select>
        <div>
          {recipes.map((r) => (
            <button
              key={r}
              disabled={busy}
              aria-pressed={q === r}
              onClick={() => {
                Q(r);
                reset();
              }}
            >
              {r}
            </button>
          ))}
        </div>
        <textarea
          autoFocus
          aria-label="Question"
          maxLength={1200}
          disabled={busy}
          value={q}
          onChange={(e) => {
            Q(e.target.value);
            reset();
          }}
          placeholder="Ask about these notes…"
        />
        <details>
          <summary>
            Review excerpts · {sources.length} of {pool.length} notes
          </summary>
          {sources.map((s, i) => (
            <article key={s.name}>
              <b>
                [{i + 1}] {s.name}
              </b>
              <pre>{s.text}</pre>
            </article>
          ))}
        </details>
        <small>
          Only your question, listed paths and excerpts go to the selected
          provider when you send.
        </small>
        <div>
          {profile?.name && (
            <button
              className="sendAsk"
              disabled={busy || !q.trim() || !sources.length}
              onClick={ask}
            >
              {busy
                ? "Asking…"
                : "Send to " + profile.name + " " + (profile.model || "")}
            </button>
          )}
          <button disabled={busy} onClick={settings}>
            {profile?.name ? "Change provider" : "Connect an AI provider"}
          </button>
        </div>
        {error && <p role="alert">{error}</p>}
        {answer ? (
          <article>
            <pre>{answer}</pre>
            <button onClick={() => append(answer)}>
              Append to current note
            </button>
          </article>
        ) : (
          <article>
            <b>Local excerpts</b>
            {hits.map(({ i, line }, j) => (
              <p key={j}>
                [{i + 1}] {line.slice(0, 260)}
              </p>
            ))}
            {!hits.length && <p>No matching lines in these excerpts.</p>}
          </article>
        )}
        <div>
          {sources.map((s, i) => (
            <button
              disabled={busy}
              key={s.name}
              onClick={() => {
                close();
                go(s.name);
              }}
            >
              [{i + 1}] {s.name}
            </button>
          ))}
        </div>
      </section>
    </div>
  );
}
