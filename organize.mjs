// Train a small nearest-neighbor text classifier from the current vault.
// No network requests or persistent embeddings.
export const parent = (n) => n.split("/").slice(0, -1).join("/");
export const tags = (s) => [
  ...new Set(s.match(/(?<!\S)#[\p{L}\p{N}_/-]+/gu) || []),
];
const ignore = new Set(
  "this that will from your into with have what where been were them there their they then some should about through after before first here note notes markdown vesper for and but the are you all can has was our today".split(
    " ",
  ),
);
function tokenize(s) {
  const m = new Map();
  for (const w of s.toLowerCase().match(/[\p{L}][\p{L}\p{N}-]{2,}/gu) || [])
    if (!ignore.has(w)) m.set(w, 1 + (m.get(w) || 0));
  return m;
}
export function suggest(note, files) {
  const samples = files.filter((x) => !x.folder && x.name !== note.name);
  const input = tokenize(note.body),
    words = samples.map((x) => tokenize(x.body)),
    df = new Map();
  for (const doc of words)
    for (const key of doc.keys()) df.set(key, (df.get(key) || 0) + 1);
  const weight = (k, n) =>
    (1 + Math.log(n)) *
    (1 + Math.log((words.length + 1) / (1 + (df.get(k) || 0))));
  function vector(doc) {
    const arr = Array.from(doc, ([k, n]) => [k, weight(k, n)]);
    const length = Math.sqrt(arr.reduce((s, [, v]) => s + v * v, 0)) || 1;
    return new Map(arr.map(([k, v]) => [k, v / length]));
  }
  const q = vector(input);
  const similar = words
    .map((doc, i) => ({
      note: samples[i],
      score: [...vector(doc)].reduce((s, [k, v]) => s + v * (q.get(k) || 0), 0),
    }))
    .filter((x) => x.score > 0.085)
    .sort((a, b) => b.score - a.score)
    .slice(0, 4);
  const categories = new Map(),
    labels = new Map();
  for (const { note: x, score } of similar) {
    const folder = parent(x.name);
    if (folder) categories.set(folder, (categories.get(folder) || 0) + score);
    for (const t of tags(x.body)) labels.set(t, (labels.get(t) || 0) + score);
  }
  const top = (m) => [...m].sort((a, b) => b[1] - a[1]).map(([k]) => k);
  const exists = tags(note.body);
  const keywords = top(q)
    .filter((t) => t.length > 3)
    .map((t) => "#" + t);
  const choices = [...new Set([...top(labels), ...keywords])]
    .filter(
      (t) => !exists.includes(t) && !["#important", "#follow-up"].includes(t),
    )
    .slice(0, 4);
  const flag = /\b(urgent|asap|critical|deadline|important)\b/i.test(note.body)
    ? "#important"
    : /^- \[ \]/m.test(note.body)
      ? "#follow-up"
      : null;
  return {
    folder: top(categories)[0] || parent(note.name),
    choices,
    flag: exists.includes(flag) ? null : flag,
    similar,
  };
}
