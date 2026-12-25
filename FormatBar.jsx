import React, { useRef } from "react";
import {
  Heading1,
  Heading2,
  Bold,
  Italic,
  Strikethrough,
  List,
  ListOrdered,
  ListChecks,
  Quote,
  Link2,
} from "lucide-react";

const formats = [
  ["Title", Heading1, "# "],
  ["Heading", Heading2, "## "],
  ["Bold", Bold, "**", "**"],
  ["Italic", Italic, "_", "_"],
  ["Strikethrough", Strikethrough, "~~", "~~"],
  ["Bullets", List, "- "],
  ["Numbered list", ListOrdered, "1. "],
  ["Checklist", ListChecks, "- [ ] "],
  ["Quote", Quote, "> "],
  ["Note link", Link2, "[[", "]]"],
];
export function Editor({ body, change }) {
  const input = useRef(null);
  function format(prefix, suffix) {
    const field = input.current;
    let start = field.selectionStart,
      end = field.selectionEnd;
    let text = body.slice(start, end),
      offset = 0;
    if (suffix) {
      if (
        text.startsWith(prefix) &&
        text.endsWith(suffix) &&
        text.length >= prefix.length + suffix.length
      ) {
        text = text.slice(prefix.length, -suffix.length);
      } else if (
        body.slice(Math.max(0, start - prefix.length), start) === prefix &&
        body.slice(end, end + suffix.length) === suffix
      ) {
        start -= prefix.length;
        end += suffix.length;
      } else {
        text = prefix + text + suffix;
        offset = prefix.length;
      }
    } else {
      start = start === 0 ? 0 : body.lastIndexOf("\n", start - 1) + 1;
      const newline = body.indexOf(
        "\n",
        field.selectionStart === end ? end : Math.max(start, end - 1),
      );
      const collapsed = field.selectionStart === field.selectionEnd;
      end = newline < 0 ? body.length : newline;
      const lines = body.slice(start, end).split("\n");
      const strip = lines.every((line) =>
        prefix === "1. " ? /^\d+\. /.test(line) : line.startsWith(prefix),
      );
      text = lines
        .map(
          (line, index) =>
            (strip ? "" : prefix === "1. " ? index + 1 + ". " : prefix) +
            line.replace(/^(?:#{1,6} |[-*+] (?:\[[ xX]\] )?|\d+\. |> )/, ""),
        )
        .join("\n");
      if (collapsed) offset = text.length;
    }
    change(body.slice(0, start) + text + body.slice(end));
    field.focus();
    requestAnimationFrame(() =>
      field.setSelectionRange(
        start + offset,
        start + text.length - (suffix ? offset : 0),
      ),
    );
  }
  return (
    <div className="writing">
      <textarea
        ref={input}
        autoFocus
        aria-label="Markdown editor"
        value={body}
        onChange={(e) => change(e.target.value)}
      />
      <div role="group" aria-label="Format note" className="formatBar">
        {formats.map(([name, Icon, p, s]) => (
          <button
            key={name}
            title={name}
            aria-label={name}
            onMouseDown={(e) => e.preventDefault()}
            onClick={() => format(p, s)}
          >
            <Icon />
          </button>
        ))}
      </div>
    </div>
  );
}
