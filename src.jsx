import {VaultPane,VaultMap,useVault} from "./Vault.jsx";
import {Graph} from "./Graph.jsx";
import Ask from "./Ask.jsx";
import { MessageCircle } from "lucide-react";
import { Connections, TagEditor } from "./Connections.jsx";
import { Tags } from "lucide-react";
import { Library, Review } from "./Library.jsx";
import { Sparkles, NotebookTabs, Pin } from "lucide-react";
import React, { useState as state, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import { marked } from "marked";
import clean from "dompurify";
import {
  Calendar, Inbox, PanelsTopLeft, PanelLeftClose, Columns2, WandSparkles,
  Folder,
  FolderOpen,
  FileText,
  Search,
  Bookmark,
  PanelLeft,
  PanelRight,
  Settings,
  CalendarDays,
  Network,
  Command,
  SquarePen,
  FolderPlus,
  ChevronRight,
  ChevronDown,
  X,
  Plus,
  BookOpen,
  PenLine,
  Ellipsis,
  ArrowLeft,
  ArrowRight,
  Link2,
  List,
  Maximize2,
  Hash,
  Check,
  Database,
  ChevronsDownUp,
  Sun,
  Moon,
} from "lucide-react";
import "@fontsource-variable/inter";
import "./style.css";
import { Editor } from "./FormatBar.jsx";
import "./notar.css";
const title = (n) => n?.split("/").pop().replace(/\.md$/i, "") || "";
const wiki = /\[\[([^\]|\n]+)(?:\|([^\]]+))?\]\]/g;
const home = "Welcome to Notar.md",
  graph = "Graph view";
const mac=window.NotarMac
const api = async (data) => {
  if(mac)return mac.request(data||{op:"list"})
  const r = await fetch(
    "/api",
    data
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(data),
          keepalive: JSON.stringify(data).length < 15000,
        }
      : {},
  );
  if (!r.ok) throw Error(await r.text());
  return r.json();
};
function B({ i: I, t, f, on }) {
  return (
    <button className={on ? "on" : ""} title={t} aria-label={t} onClick={f}>
      <I />
    </button>
  );
}
function MapView({ nodes, edges, go, small }) {
  let w = small ? 268 : 800,
    h = small ? 208 : 580;
  const pos = nodes.map((n, i) => {
    let a = ((i - 1) * Math.PI * 2) / (nodes.length - 1) - 2.43;
    return [
      w / 2 + (i ? w * 0.322 * Math.cos(a) : 0),
      h / 2 - 6 + (i ? h * 0.364 * Math.sin(a) : 0),
    ];
  });
  return (
    <svg className="map" viewBox={"0 0 " + w + " " + h}>
      {edges.map(([x, y], i) =>
        pos[nodes.indexOf(x)] && pos[nodes.indexOf(y)] ? (
          <line
            key={i}
            x1={pos[nodes.indexOf(x)][0]}
            y1={pos[nodes.indexOf(x)][1]}
            x2={pos[nodes.indexOf(y)][0]}
            y2={pos[nodes.indexOf(y)][1]}
          />
        ) : null,
      )}
      {nodes.map((n, i) => (
        <g
          key={n}
          onClick={() => go(n)}
          transform={"translate(" + pos[i].join(" ") + ")"}
        >
          <circle
            r={(i ? 5 : 8) * (small ? 1 : 1.6)}
            fill={
              i
                ? ["#95a9ec", "#75c9b7", "#b39aff", "#e1af85"][i % 4]
                : "#b79aff"
            }
          />
          <text
            y={small ? 19 : 32}
            fontSize={small ? 10 : 16}
            textAnchor="middle"
          >
            {small && title(n).length > 17
              ? title(n).slice(0, 14) + "…"
              : title(n)}
          </text>
        </g>
      ))}
    </svg>
  );
}
function Render({ body, follow, change, tag }) {
  const html = clean.sanitize(marked.parse(body), {
    FORBID_TAGS: ["style", "img", "form", "svg", "math"],
    FORBID_ATTR: ["style"],
  });
  const doc = new DOMParser().parseFromString(html, "text/html");
  const walk = doc.createTreeWalker(doc.body, NodeFilter.SHOW_TEXT),
    texts = [];
  while (walk.nextNode()) texts.push(walk.currentNode);
  for (const node of texts) {
    if (node.parentElement.closest("code,pre,a")) continue;
    const s = node.data,
      frag = document.createDocumentFragment();
    let last = 0;
    for (const m of s.matchAll(
      /\[\[([^\]|\n]+)(?:\|([^\]]+))?\]\]|(?<!\S)#[\p{L}\d_/-]+/gu,
    )) {
      frag.append(s.slice(last, m.index));
      const a = document.createElement("a");
      a.href = "#";
      a.dataset.note = m[1] || m[0];
      a.textContent = m[2] || m[1] || m[0];
      if (!m[1]) a.className = "tag";
      frag.append(a);
      last = m.index + m[0].length;
    }
    if (last) {
      frag.append(s.slice(last));
      node.replaceWith(frag);
    }
  }
  doc.querySelectorAll("input[type=checkbox]").forEach((x, i) => {
    x.disabled = false;
    x.dataset.task = i;
    x.parentElement.classList.add("task");
  });
  return (
    <article
      onClick={(e) => {
        const a = e.target.closest("a"),
          k = e.target.dataset.task;
        if (k != null) {
          let i = 0;
          change(
            body.replace(/^(\s*[-*+] )\[([ xX])\]/gm, (m, p, c) =>
              i++ === +k ? p + (c === " " ? "[x]" : "[ ]") : m,
            ),
          );
        }
        if (a) {
          e.preventDefault();
          const n = a.dataset.note || a.getAttribute("href") || "";
          if (n.startsWith("#")) tag(n);
          else if (/^https?:\/\//i.test(n))
            window.open(n, "_blank", "noopener,noreferrer");
          else if (n) follow(decodeURI(n));
        }
      }}
      dangerouslySetInnerHTML={{ __html: doc.body.innerHTML }}
    />
  );
}
function App({ initial }) {
  const scope=mac?mac.key:''
  const [focus,Focus]=state(false)
  const [selection,Selected]=state("")
  function openAsk(){
    const field=area.current?.querySelector("textarea")
    const range=window.getSelection()
    Selected((field?.value.slice(field.selectionStart,field.selectionEnd)||(area.current?.contains(range?.anchorNode)&&area.current?.contains(range?.focusNode)?range.toString():"")).slice(0,20000))
    popup("Ask Notar")
  }
  const [split,Split]=state(false)
  function nativePage(number){
    D("")
    flush().then(()=>mac.tools(number)).catch(()=>{})
  }
  useEffect(()=>{
    if(!mac)return
    mac.showGraph=()=>{go(graph);if(large)L(false)}
    mac.showFiles=()=>{M("Files");L(true);vault.set({kind:"All",q:"",folder:""})}
    mac.openTools=nativePage
    mac.palette=()=>popup("Commands")
    mac.sidebar=()=>L(!left)
    mac.refresh=(items,path)=>{
      set(items)
      const valid=n=>n===graph||items.some(x=>!x.folder&&x.name===n)
      const target=path&&valid(path)?path:valid(active)?active:items.find(x=>!x.folder)?.name||graph
      T(old=>Array.from(new Set([...old.filter(valid),target])))
      if(path||target!==active){select(target);E(false)}
      history.current=[target];idx.current=0
    }
  })

  const [config, saveConfig] = state({
    provider: "Offline",
    model: "",
    key: "",
  });
  const large=!!mac?.inventory
  const vault=useVault(large)
  const [files, set] = state(initial),
    [active, select] = state(
      initial.find(x=>!x.folder&&mac&&x.name===mac.last())?.name || initial.find((x) => x.name === home)?.name ||
        initial.find((x) => x.name === "Welcome to Vesper.md")?.name ||
        initial.find((x) => !x.folder)?.name ||
        graph,
    );
  const [tabs, T] = state([active]),
    [mode, M] = state("Notes"),
    [left, L] = state(innerWidth > 840),
    [right, R] = state(false),
    [edit, E] = state(false),
    [open, O] = state(["Projects", "Resources", "Journal", "Ideas"]),
    [q, Q] = state(""),
    [dialog, D] = state(""),
    [val, V] = state(""),
    [saved, S] = state("Saved"),
    [marks, K] = state(JSON.parse(localStorage[scope+"marks"] || "[]")),
    [light, H] = state(localStorage.light !== "false");
  const queue = useRef(Promise.resolve()),
    history = useRef([active]),
    idx = useRef(0),
    area = useRef(),
    draft = useRef({}),
    timer = useRef();
  const notes = files.filter((x) => !x.folder),
    names = notes.map((x) => x.name),
    body = notes.find((x) => x.name === active)?.body || "";
  const find = (n) =>
    names.find(
      (x) => x.toLowerCase() === n.replace(/\.md$/i, "").toLowerCase() + ".md",
    ) || names.find((x) => title(x).toLowerCase() === n.toLowerCase());
  const edges = notes.flatMap((x) =>
    Array.from(x.body.matchAll(wiki), (m) => [x.name, find(m[1])]).filter(
      (e) => e[1],
    ),
  );
  const back = [
      ...new Set(edges.filter((e) => e[1] === active).map((e) => e[0])),
    ],
    local = [
      ...new Set([active, ...edges.filter((e) => e.includes(active)).flat()]),
    ];
  function popup(d, v = "") {
    V(v);
    D(d);
  }
  function enqueue(data) {
    S("Saving…");
    const p = (queue.current = queue.current.catch(()=>{}).then(() => api(data)));
    p.then(
      () => {
        if (queue.current === p && !draft.current.name) { S("Saved"); if(mac)mac.saved(data) }
      },
      (e) => {
        S("Save failed");
        if (queue.current === p) alert(e.message);
      },
    );
    return p;
  }
  function flush() {
    clearTimeout(timer.current);
    const d = draft.current;
    if (d.name) {
      draft.current = {};
      enqueue(d);
    }
    return queue.current;
  }
  function change(text) {
    if (!draft.current.name)
      draft.current = { name: active, previous: body, op: "save" };
    draft.current.body = text;
    S("Saving…");
    if(mac)mac.draft(draft.current)
    clearTimeout(timer.current);
    timer.current = setTimeout(flush, 350);
    set(
      files.map((x) =>
        x.name === active ? { ...x, body: text, modified: Date.now() } : x,
      ),
    );
  }
  const opening=useRef(0)
  async function openFile(name,resolve=false){
    const seq=++opening.current
    try{
      await flush()
      let item=await api(resolve?{op:"resolve",target:name,source:active}:{op:"read",name})
      if(seq!==opening.current)return
      if(item.reveal)return mac.reveal(item.reveal)
      if(!item.name){
        M("Search");L(true);vault.set({folder:"",q:name.split("#")[0],kind:"All"})
        return
      }
      set(old=>[...old.filter(x=>x.name!==item.name),item])
      go(item.name,false,true,true)
    }catch(e){alert(e.message)}
  }
  function go(n, writing = false, record = true, loaded=false) {
    if(large&&!loaded&&!writing&&n!==graph&&!notes.some(x=>x.name===n))return openFile(n)
    ++opening.current
    flush();
    if (record) {
      history.current.splice(++idx.current, Infinity, n);
    }
    T((t) => (t.includes(n) ? t : [...t, n]));
    select(n);
    E(writing);
    D("");
    if (innerWidth < 841) L(false);
    if (innerWidth <= 1100) R(false);
    const parts = n.split("/");
    O((o) => [
      ...new Set([
        ...o,
        ...parts.slice(1).map((_, i) => parts.slice(0, i + 1).join("/")),
      ]),
    ]);
  }
  function travel(delta) {
    let n = history.current[idx.current + delta];
    if (n) {
      idx.current += delta;
      go(n, false, false);
    }
  }
  async function create(n, folder = false, content) {
    if (!n.trim()) return;
    const name = n.trim().replace(/\.md$/i, "") + (folder ? "" : ".md");
    if (files.some((x) => x.name === name))
      return folder ? alert("Folder exists") : go(name);
    const body = content ?? "# " + title(name) + "\n\n";
    await flush();
    try {
      await api({ op: folder ? "folder" : "create", name, body });
    } catch (e) {
      return alert(e.message);
    }
    set((f) => [
      ...f,
      folder ? { name, folder } : { name, body, modified: Date.now() },
    ]);
    D("");
    if (mode !== "Notes") M("Files");
    if(large)vault.reload()
    if (folder) {
      O([...open, name]);
      setFilter(name);
      setQuery("");
      showFolders(false);
    } else go(name, true);
  }
  function follow(n) {
    const x = find(n);
    x ? go(x) : large ? openFile(n,true) : create(n);
  }
  function tag(n) {
    M("Search");
    if(large)vault.set({q:n,kind:"Notes",folder:""})
    Q(n);
    L(true);
  }
  function daily() {
    const d = new Date();
    create(
      (files.some((x) => x.folder && x.name === "Journal") ? "Journal/" : "") +
        new Date(+d - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10),
    );
  }
  function bookmark() {
    const m = marks.includes(active)
      ? marks.filter((n) => n !== active)
      : [...marks, active];
    localStorage[scope+"marks"] = JSON.stringify(m);
    K(m);
  }
  async function move(trash, destination, updated = body) {
    await flush();
    const to = trash
      ? ""
      : destination || val.trim().replace(/\.md$/i, "") + ".md";
    if (!trash && to === active) {
      if (updated !== body) {
        change(updated);
        flush();
      }
      return D("");
    }
    try {
      await api({
        op: trash ? "trash" : "move",
        name: active,
        to,
        previous: body,
      });
    } catch (e) {
      return alert(e.message);
    }
    let content = body;
    if (updated !== body) {
      try {
        await api({ op: "save", name: to, previous: body, body: updated });
        content = updated;
      } catch (e) {
        alert("Moved the note, but tags could not be saved. " + e.message);
      }
    }
    const next = to || names.find((n) => n !== active) || graph;
    set(
      files.flatMap((x) =>
        x.name !== active
          ? x
          : trash
            ? []
            : [{ ...x, name: to, body: content, modified: Date.now() }],
      ),
    );
    T((t) => t.filter((n) => n !== active));
    history.current = [next];
    idx.current = 0;
    const m = marks.flatMap((n) => (n !== active ? n : to || []));
    K(m);
    localStorage[scope+"marks"] = JSON.stringify(m);
    if(large)vault.reload()
    go(next, false, false,true);
  }
  const actions = {
    "New note": () => popup("New note"),
    "New folder": () => popup("New folder"),
    "Open daily note": daily,
    "Quick switcher": () => large?tag(""):popup("Open note"),
    "Graph view": () => {go(graph);if(large)L(false)},
    "Search vault": () => tag(""),
    "Toggle theme": () => {
      localStorage.light = !light;
      H(!light);
    },
  };
  if(mac)for(const [id,label] of mac.pages)actions[label]=()=>nativePage(id)
  if (active !== graph)
    Object.assign(actions, {
      ...(mac?{"Ask Notar":openAsk}:{}),
      "Focus mode":()=>Focus(!focus),
      "Add tags": () => popup("Add tags"),
      "Organize with AI": () => popup("Organize with AI"),
      "Rename or move": () => popup("Rename or move", active.slice(0, -3)),
      Duplicate: () => popup("Duplicate", active.slice(0, -3) + " copy"),
      "Toggle bookmark": bookmark,
      "Move to trash": () => popup("Move to trash"),
      "Toggle editing": () => E(!edit),
    });
  useEffect(() => {
    function keys(e) {
      if(mac&&!mac.visible())return;
      if (e.key === "Escape") {
        if (dialog) D("");
        else if(focus)Focus(false);else if (innerWidth <= 1100 && right) R(false);
        else if (innerWidth <= 840) L(false);
      }
      if (!e.metaKey && !e.ctrlKey) return;
      const fn = {
        k: actions["Quick switcher"],
        p: () => popup("Commands"),
        n: actions["New note"],
        e: actions["Toggle editing"],
        s: flush,
        o: actions["Quick switcher"],
      }[e.key.toLowerCase()];
      if (fn) {
        e.preventDefault();
        fn();
      }
    }
    function unload(e) {
      if (saved !== "Saved") {
        flush();
        e.preventDefault();
        e.returnValue = "";
      }
    }
    window.addEventListener("keydown", keys);
    window.addEventListener("beforeunload", unload);
    return () => {
      window.removeEventListener("keydown", keys);
      window.removeEventListener("beforeunload", unload);
    };
  });
  useEffect(() => {
    area.current?.scrollTo?.(0, 0);
    document
      .querySelector(".tabs .current")
      ?.scrollIntoView?.({ inline: "nearest", block: "nearest" });
    if(mac)mac.remember(active);
    document.title = title(active) + " · Notar";
  }, [active, edit]);
  function tree(path = "") {
    return files
      .filter((x) => x.name.split("/").slice(0, -1).join("/") === path)
      .sort(
        (a, b) =>
          Number(!!b.folder) - Number(!!a.folder) ||
          a.name.localeCompare(b.name),
      )
      .map(({ folder, name: n }) => {
        const expanded = open.includes(n),
          C = expanded ? ChevronDown : ChevronRight,
          I = folder ? (expanded ? FolderOpen : Folder) : FileText;
        return (
          <React.Fragment key={n}>
            <button
              className={"row " + (n === active ? "on" : "")}
              onClick={() =>
                folder
                  ? O(expanded ? open.filter((x) => x !== n) : [...open, n])
                  : go(n)
              }
              onContextMenu={(e) => {
                e.preventDefault();
                if (folder) popup("New note", n + "/");
                else {
                  go(n);
                  popup("Note actions");
                }
              }}
            >
              {folder ? <C size={13} /> : <span style={{ width: 13 }} />}
              <I />
              {title(n)}
            </button>
            {folder && expanded && <div className="indent">{tree(n)}</div>}
          </React.Fragment>
        );
      });
  }
  const results = (
    dialog === "Open note" ? names : Object.keys(actions)
  ).filter((n) => n.toLowerCase().includes(val.toLowerCase()));
  function run(n) {
    if (!n) return;
    D("");
    dialog === "Open note" ? go(n) : actions[n]();
  }
  const graphing = active === graph;
  const [mobileFolders, showFolders] = state(false);
  const [filter, setFilter] = state("All notes");
  const [query, setQuery] = state("");
  return (
    <div className={light ? "app light" : "app"}>
      <nav aria-label="Workspace">
        <B i={SquarePen} t="Compose note" f={actions["New note"]} />
        <img src={mac?"mark.png":"/notar.png"} width="34" alt="Notar" />
        {[
          [NotebookTabs, "Notes"],
          [Folder, "Files"],
          [Search, "Search"],
          [Bookmark, "Bookmarks"],
        ].map(([i, t]) => (
          <B
            key={t}
            i={i}
            t={t}
            on={left && mode === t}
            f={() => {
              M(t);
              if(large)vault.set({kind:t==="Notes"?"Notes":"All",folder:"",q:""})
              L(!(left && mode === t));
              if (innerWidth <= 1100) R(false);
            }}
          />
        ))}
        <hr />
        <B i={Network} t="Graph view" f={actions["Graph view"]} />
        <B i={CalendarDays} t="Daily note" f={daily} />
        {mac&&<>
        <B i={Inbox} t="Quick capture" f={()=>nativePage(12)}/>
        <B i={Calendar} t="Calendar" f={()=>nativePage(11)}/>
        <B i={WandSparkles} t="Organizer and review" f={()=>nativePage(14)}/>
        <B i={PanelsTopLeft} t="Library and attachments" f={()=>nativePage(9)}/>
        </>}
        <B i={Command} t="Commands" f={() => popup("Commands")} />
        <div className="grow" />
        <B
          i={light ? Moon : Sun}
          t="Toggle theme"
          f={actions["Toggle theme"]}
        />
        {mac&&<B i={Database} t="Switch vault" f={()=>nativePage(-1)}/>}
        <B i={Settings} t="Settings" f={() => mac?nativePage(6):popup("Settings")} />
      </nav>
      {left&&large&&mode!=="Bookmarks"&&<VaultPane vault={vault} active={active} marks={marks} open={openFile} close={()=>L(false)} graph={actions["Graph view"]} newNote={f=>popup("New note",f?f+"/":"")} newFolder={f=>popup("New folder",f?f+"/":"")}/>}
      {left && !large && mode === "Notes" && (
        <Library
          {...{
            files,
            go,
            active,
            marks,
            mobileFolders,
            showFolders,
            filter,
            setFilter,
            query,
            setQuery,
          }}
          close={() => L(false)}
          newNote={(path) => popup("New note", path)}
          newFolder={actions["New folder"]}
        />
      )}
      {left && (!large||mode==="Bookmarks") && mode !== "Notes" && (
        <aside>
          <header>
            <strong>Notar</strong>
            <span className="grow" />
            <B i={PanelLeft} t="Hide sidebar" f={() => L(false)} />
          </header>
          <section>
            <div className="bar">
              <b>{mode}</b>
              <span className="grow" />
              <B i={SquarePen} t="New note" f={actions["New note"]} />
              <B i={FolderPlus} t="New folder" f={actions["New folder"]} />
              <B i={ChevronsDownUp} t="Collapse folders" f={() => O([])} />
            </div>
            {mode === "Search" && (
              <input
                autoFocus
                placeholder="Search vault…"
                value={q}
                onChange={(e) => Q(e.target.value)}
              />
            )}
            {mode === "Files"
              ? tree()
              : notes
                  .filter((x) =>
                    mode === "Search"
                      ? (x.name + x.body)
                          .toLowerCase()
                          .includes(q.toLowerCase())
                      : marks.includes(x.name),
                  )
                  .map((x) => (
                    <button
                      className="row"
                      key={x.name}
                      onClick={() => go(x.name)}
                    >
                      <FileText />
                      {title(x.name)}
                    </button>
                  ))}
            {mode === "Bookmarks" && !marks.length && (
              <p>Bookmark a note to find it here.</p>
            )}
          </section>
          <footer>
            <Database /> {mac?.name||"Personal vault"} <span className="grow" />
            {large?mac.inventory.Notes:names.length} notes
          </footer>
        </aside>
      )}
      <main>
        <header>
          {!left && <B i={PanelLeft} t="Show sidebar" f={() => L(true)} />}
          <div className="tabs">
            {tabs.map((n) => (
              <button
                key={n}
                className={active === n ? "current" : ""}
                onClick={() => go(n)}
              >
                {n === graph ? <Network /> : <FileText />}
                {title(n)}
                <X
                  onClick={(e) => {
                    e.stopPropagation();
                    const rest = tabs.filter((x) => x !== n);
                    T(rest);
                    if (n === active) go(rest.at(-1) || graph);
                  }}
                />
              </button>
            ))}
          </div>
          <B i={Plus} t="Open note" f={actions["Quick switcher"]} />
          <span className="grow" />
          <B i={PanelRight} t="Toggle details" f={() => R(!right)} />
        </header>
        <div className="bar tools">
          {focus&&<button className="focusExit" onClick={()=>Focus(false)}>Exit focus</button>}
          <B i={ArrowLeft} t="Back" f={() => travel(-1)} />
          <B i={ArrowRight} t="Forward" f={() => travel(1)} />
          <span className="grow" />
          {!graphing && (
            <>
              <B
                i={Pin}
                t="Pin note"
                f={bookmark}
                on={marks.includes(active)}
              />
              <B
                i={edit ? Check : PenLine}
                t={edit ? "Reading view" : "Edit note"}
                f={() => {
                  flush();
                  E(!edit);
                }}
              />
              {edit&&<B i={Columns2} t="Split preview" on={split} f={()=>Split(!split)}/>}
              {mac&&<B i={MessageCircle} t="Ask Notar" f={openAsk}/>}
              <B i={Tags} t="Add tags" f={() => popup("Add tags")} />
              <B
                i={Sparkles}
                t="Organize with AI"
                f={() => {
                  flush();
                  popup("Organize with AI");
                }}
              />
              <B
                i={Ellipsis}
                t="Note actions"
                f={() => popup("Note actions")}
              />
            </>
          )}
        </div>
        <div className="paper" ref={area} key={active}>
          {graphing ? (
            large?<VaultMap vault={vault} open={openFile}/>:<Graph nodes={names} edges={edges} go={go} />
          ) : edit ? (
            <div className={split?"twoPanes":"singlePane"}>
              <Editor body={body} change={change} />
              {split&&<div className="readingPane"><div className="page"><Render {...{ body,follow,change,tag }}/></div></div>}
            </div>
          ) : (
            <div
              className="page"
              onDoubleClick={(e) => {
                if (!e.target.closest("a,input")) E(true);
              }}
            >
              <div className="contextLine">
                <Folder />
                {active.split("/").slice(0, -1).join(" / ") || (mac?.name||"Personal vault")}
              </div>
              <Render {...{ body, follow, change, tag }} />
            </div>
          )}
        </div>
        <footer>
          <Check />
          {saved}
          <span className="grow" />
          {!graphing && (
            <>
              {back.length} backlinks　 {body.match(/\S+/g)?.length || 0}{" "}
              words　 {body.length} characters
            </>
          )}
        </footer>
      </main>
      {right && !graphing && (
        <aside className="details">
          <header>
            <Network />
            Local graph
            <span className="grow" />
            <B i={Maximize2} t="Expand graph" f={() => go(graph)} />
          </header>
          <MapView nodes={local.slice(0, 7)} edges={edges} go={go} small />
          <section>
            <h4>
              <Link2 />
              Backlinks <small>{back.length}</small>
            </h4>
            {back.map((n) => (
              <button className="row" key={n} onClick={() => go(n)}>
                <FileText />
                {title(n)}
              </button>
            ))}
            <h4>
              <List />
              Outline
            </h4>
            {Array.from(body.matchAll(/^(#+) (.+)$/gm), ([m, h, t], i) => (
              <button
                key={i}
                className="row"
                style={{ paddingLeft: h.length * 12 }}
                onClick={() => {
                  if (edit) E(false);
                  requestAnimationFrame(() =>
                    area.current
                      .querySelectorAll("h1,h2,h3,h4,h5,h6")
                      [i]?.scrollIntoView(),
                  );
                }}
              >
                {t}
              </button>
            ))}
            <h4>
              <Hash />
              Tags
            </h4>
            {[...new Set(body.match(/(?<!\S)#[\p{L}\d_/-]+/gu))].map((n) => (
              <button className="tag" key={n} onClick={() => tag(n)}>
                {n}
              </button>
            ))}
          </section>
        </aside>
      )}
      {dialog === "Organize with AI" && !graphing && (
        <Review
          config={config}
          settings={() => mac?nativePage(6):popup("Settings")}
          files={files}
          note={{ name: active, body }}
          close={() => D("")}
          apply={(folder, chosen) =>
            move(
              false,
              (folder ? folder + "/" : "") + active.split("/").pop(),
              chosen.length ? body + "\n\n" + chosen.join(" ") + "\n" : body,
            )
          }
        />
      )}
      {dialog==="Ask Notar"&&<Ask {...{notes,active,selection,go}} settings={()=>nativePage(6)} close={()=>D("")} append={answer=>{change(body+"\n\n## Notar\n\n"+answer+"\n");D("")}}/>}
      {dialog === "Add tags" && (
        <TagEditor
          body={body}
          files={files}
          change={change}
          close={() => D("")}
        />
      )}
      {dialog && dialog!=="Ask Notar" && dialog !== "Add tags" && dialog !== "Organize with AI" && (
        <div className="shade" onMouseDown={() => D("")}>
          <form
            onMouseDown={(e) => e.stopPropagation()}
            onSubmit={(e) => {
              e.preventDefault();
              if (dialog === "Settings") return;
              if (["Open note", "Commands"].includes(dialog)) run(results[0]);
              else if (["Rename or move", "Move to trash"].includes(dialog))
                move(dialog === "Move to trash");
              else
                create(
                  val,
                  dialog === "New folder",
                  dialog === "Duplicate" ? body : undefined,
                );
            }}
          >
            <div className="bar">
              <strong>{dialog}</strong>
              <span className="grow" />
              <B
                i={X}
                t="Close"
                f={(e) => {
                  e.preventDefault();
                  D("");
                }}
              />
            </div>
            {dialog === "Settings" ? (
              <>
                <Connections config={config} save={saveConfig} />
                <p>{mac?.name||"Personal vault"} · Local Markdown files</p>
                <button type="button" onClick={actions["Toggle theme"]}>
                  Switch to {light ? "dark" : "light"} theme
                </button>
                <p>
                  ⌘ K　 Open note
                  <br />⌘ P　 Commands
                  <br />⌘ E　 Edit or read
                  <br />⌘ N　 New note
                </p>
              </>
            ) : dialog === "Note actions" ? (
              Object.keys(actions)
                .slice(7)
                .map((n) => (
                  <button
                    type="button"
                    className="row"
                    key={n}
                    onClick={() => run(n)}
                  >
                    {n}
                  </button>
                ))
            ) : (
              <>
                {dialog === "Move to trash" ? (
                  <p>Move {active} to the vault’s .trash folder?</p>
                ) : (
                  <input
                    autoFocus
                    required={!["Open note", "Commands"].includes(dialog)}
                    value={val}
                    placeholder="Type a name…"
                    onChange={(e) => V(e.target.value)}
                  />
                )}
                {["Open note", "Commands"].includes(dialog) ? (
                  results.map((n) => (
                    <button
                      className="row"
                      key={n}
                      type="button"
                      onClick={() => run(n)}
                    >
                      {n}
                    </button>
                  ))
                ) : (
                  <button className="primary">
                    {dialog === "Move to trash" ? "Move to trash" : "Save"}
                  </button>
                )}
              </>
            )}
          </form>
        </div>
      )}
    </div>
  );
}
if(mac){
  let view
  mac.mount=(host,initial)=>{
    view?.unmount()
    view=createRoot(host)
    view.render(<App initial={initial}/>)
  }
  mac.unmount=()=>{view?.unmount();view=null}
}else api()
  .then((initial) =>
    createRoot(document.getElementById("root")).render(
      <App initial={initial} />,
    ),
  )
  .catch((e) => {
    document.getElementById("root").textContent = e.message;
    console.error(e);
  });
