import { Analysis } from "./Connections.jsx";
import React, { useState } from "react";
import {
  Pin,
  Folder,
  FolderOpen,
  Layers,
  Flag,
  ListChecks,
  Sparkles,
  X,
  Search,
  ArrowDownAZ,
  SquarePen,
  ChevronLeft,
  FolderPlus,
  PanelLeftClose,
} from "lucide-react";
import { parent, tags, suggest } from "./organize.mjs";
import "./library.css";
const label = (n) => n.split("/").pop().replace(/\.md$/, "");
export function Library({
  files,
  go,
  active,
  marks,
  close,
  newNote,
  newFolder,
  mobileFolders,
  showFolders,
  filter,
  setFilter,
  query,
  setQuery: Q,
}) {
  function F(value) {
    setFilter(value);
    showFolders(false);
    Q("");
  }
  const [sort, A] = useState(localStorage.vesperSort || "Recent first");
  const docs = files.filter((x) => !x.folder);
  const folders = files.filter((x) => x.folder).map((x) => x.name);
  const topics = [
    ...new Set(
      docs.flatMap((x) =>
        tags(x.body).flatMap((t) =>
          t.split("/").map((_, i) =>
            t
              .split("/")
              .slice(0, i + 1)
              .join("/"),
          ),
        ),
      ),
    ),
  ].sort();
  function match(x, key) {
    if (key === "All notes") return true;
    if (key === "Pinned") return marks.includes(x.name);
    if (key === "Flagged") return /#(important|follow-up)\b/.test(x.body);
    if (key === "Open tasks") return /^\s*[-*] \[ \]/m.test(x.body);
    if (key.startsWith("#"))
      return tags(x.body).some((t) => t === key || t.startsWith(key + "/"));
    return x.name.startsWith(key + "/");
  }
  const visible = docs
    .filter(
      (x) =>
        match(x, filter) &&
        (x.name + " " + x.body).toLowerCase().includes(query.toLowerCase()),
    )
    .sort(
      (a, b) =>
        Number(marks.includes(b.name)) - Number(marks.includes(a.name)) ||
        {
          "Title A–Z": label(a.name).localeCompare(label(b.name)),
          "Title Z–A": label(b.name).localeCompare(label(a.name)),
          "Oldest edit": (a.modified || 0) - (b.modified || 0),
          Folder: parent(a.name).localeCompare(parent(b.name)),
          "Most tags": tags(b.body).length - tags(a.body).length,
          "Recent first": (b.modified || 0) - (a.modified || 0),
        }[sort] ||
        label(a.name).localeCompare(label(b.name)),
    );
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const since = (days) =>
    new Date(today.getFullYear(), today.getMonth(), today.getDate() - days);
  function group(x) {
    if (marks.includes(x.name)) return "Pinned";
    if (sort !== "Recent first" || !x.modified) return "Notes";
    if (x.modified >= today) return "Today";
    if (x.modified >= since(1)) return "Yesterday";
    if (x.modified >= since(7)) return "Previous 7 days";
    if (x.modified >= since(30)) return "Previous 30 days";
    return "Older";
  }
  const item = (key, Icon) => (
    <button
      className={"row " + (filter === key ? "on" : "")}
      key={key}
      onClick={() => F(key)}
    >
      <Icon />
      <span>{key}</span>
      <small>{docs.filter((x) => match(x, key)).length}</small>
    </button>
  );
  return (
    <div className={"library " + (mobileFolders ? "foldersOpen" : "listOpen")}>
      <aside>
        <header>
          <strong>Notar</strong>
          <button className="mobileOnly" onClick={() => showFolders(false)}>
            Notes
          </button>
          <span className="grow" />
          <button title="Close library" onClick={close}>
            <PanelLeftClose />
          </button>
        </header>
        <section>
          {item("All notes", Layers)}
          {item("Pinned", Pin)}
          {item("Flagged", Flag)}
          {item("Open tasks", ListChecks)}
          <h4>
            Folders <span className="grow" />
            <button title="Create folder" onClick={newFolder}>
              <FolderPlus />
            </button>
          </h4>
          {folders.map((f) => item(f, filter === f ? FolderOpen : Folder))}
          <h4>Tags</h4>
          {topics.map((t) => (
            <button
              key={t}
              className={"tag " + (filter === t ? "on" : "")}
              onClick={() => F(t)}
            >
              {t}
            </button>
          ))}
        </section>
      </aside>
      <aside className="previews">
        <header>
          <button
            className="mobileOnly"
            title="Show folders"
            onClick={() => showFolders(true)}
          >
            <ChevronLeft />
          </button>
          <strong title={filter}>{filter}</strong>
          <span className="grow" />

          <button
            title="Compose"
            onClick={() =>
              newNote(folders.includes(filter) ? filter + "/" : "")
            }
          >
            <SquarePen />
          </button>
        </header>
        <section>
          <label className="findNotes">
            <Search />
            <input
              aria-label="Search notes"
              type="search"
              placeholder="Search notes"
              value={query}
              onChange={(e) => Q(e.target.value)}
            />
          </label>
          <div className="order">
            <span>
              {visible.length} {visible.length === 1 ? "note" : "notes"}
            </span>
            <ArrowDownAZ />
            <select
              className="sort"
              aria-label="Sort notes"
              value={sort}
              onChange={(e) => {
                localStorage.vesperSort = e.target.value;
                A(e.target.value);
              }}
            >
              {[
                "Recent first",
                "Oldest edit",
                "Title A–Z",
                "Title Z–A",
                "Folder",
                "Most tags",
              ].map((x) => (
                <option key={x}>{x}</option>
              ))}
            </select>
          </div>
          {visible.map((x, index) => (
            <React.Fragment key={x.name}>
              {(!index || group(x) !== group(visible[index - 1])) && (
                <h3>{group(x)}</h3>
              )}
              <button
                key={x.name}
                className={"preview " + (x.name === active ? "on" : "")}
                onClick={() => go(x.name)}
              >
                <strong>
                  {marks.includes(x.name) && <Pin />} {label(x.name)}
                </strong>
                <span>
                  {x.body
                    .replace(/^# .+$/m, "")
                    .replace(/[\[\]*`#>]/g, "")
                    .trim()
                    .slice(0, 120) || "Empty note"}
                </span>
                <small>
                  <Folder />
                  {x.modified
                    ? new Date(x.modified).toLocaleDateString(undefined, {
                        month: "short",
                        day: "numeric",
                      }) + " · "
                    : ""}
                  {parent(x.name) || (window.NotarMac?.name||"Personal vault")}
                </small>
              </button>
            </React.Fragment>
          ))}
          {!visible.length && <p>No matching notes</p>}
        </section>
      </aside>
    </div>
  );
}
export function Review({ note, files, close, apply, config, settings }) {
  const [source, setSource] = useState("Local suggestions");
  const [r, setR] = useState(() => suggest(note, files));
  const [folder, F] = useState(r.folder),
    [chosen, C] = useState([
      ...(r.flag ? [r.flag] : []),
      ...r.choices.slice(0, 2),
    ]),
    [busy, B] = useState(false);
  const toggle = (t) =>
    C(chosen.includes(t) ? chosen.filter((x) => x !== t) : [...chosen, t]);
  return (
    <div className="shade">
      <form
        className="review"
        onSubmit={async (e) => {
          e.preventDefault();
          B(true);
          try {
            await apply(folder, chosen);
          } finally {
            B(false);
          }
        }}
      >
        <div className="bar">
          <Sparkles />
          <strong>Organize with AI</strong>
          <span className="grow" />
          <button type="button" onClick={close}>
            <X />
          </button>
        </div>
        <h3>{label(note.name)}</h3>
        <Analysis
          {...{ config, note, files, settings }}
          accept={(result) => {
            const choices = result.choices.filter(
              (t) =>
                !tags(note.body).includes(t) &&
                !["#important", "#follow-up"].includes(t),
            );
            setSource((window.NotarMac?.connection?.name||config.provider) + " suggestions");
            setR({ ...r, choices });
            C(choices);
            F(result.folder || parent(note.name));
          }}
        />
        <strong>{source}</strong>
        <p>
          {r.similar.length
            ? "Similar notes in this vault include " +
              r.similar
                .slice(0, 2)
                .map((x) => label(x.note.name))
                .join(" and ") +
              "."
            : "No close matches yet. Suggestions use keywords from this note."}
        </p>
        <label>
          Folder
          <select value={folder} onChange={(e) => F(e.target.value)}>
            <option value="">Personal vault</option>
            {files
              .filter((x) => x.folder)
              .map((x) => (
                <option key={x.name}>{x.name}</option>
              ))}
          </select>
        </label>
        <h4>Tags and marks</h4>
        {[...r.choices, "#important", "#follow-up"]
          .filter((t) => !tags(note.body).includes(t))
          .map((t) => (
            <label key={t}>
              <input
                type="checkbox"
                checked={chosen.includes(t)}
                onChange={() => toggle(t)}
              />
              {t}
            </label>
          ))}
        <p>
          Review selected changes. Selected tags are appended to the Markdown
          file. Moving a note leaves existing path links unchanged.
        </p>
        <button disabled={busy} className="primary">
          Apply changes
        </button>
      </form>
    </div>
  );
}
