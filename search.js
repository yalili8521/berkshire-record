/* BM25 search over corpus chunks. Works in the browser (window.OracleSearch) and in node (module.exports). */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.OracleSearch = factory();
})(typeof self !== "undefined" ? self : this, function () {
  const STOP = new Set(("a an and are as at be but by for from has have he her his i if in into is it its of on or our she so that the their them they this to was we were what when which who will with would you your not no do does did can could should about than then there these those been being am over under up down out very just also more most such only own same too").split(" "));

  function stem(w) {
    if (w.length <= 4 || w.endsWith("ss")) return w;   // "business" must not become "busines" while "businesses" becomes "business"
    return w.replace(/(ingly|edly|ies|ing|ed|ly|es|s)$/, (m) => (m === "ies" ? "y" : ""));
  }
  function tokenize(text) {
    const out = [];
    for (const w of String(text).toLowerCase().split(/[^a-z0-9']+/)) {
      if (!w || STOP.has(w)) continue;
      const t = stem(w.replace(/'s$/, "").replace(/'/g, ""));
      if (t.length > 1) out.push(t);
    }
    return out;
  }

  function buildIndex(chunks) {
    const N = chunks.length, df = new Map(), tfs = new Array(N), len = new Array(N);
    let total = 0;
    for (let i = 0; i < N; i++) {
      // A passage held as an excerpt carries its word counts (tf) and length from the full text,
      // so it is found by its full wording even though only the excerpt is here.
      let tf, n;
      if (chunks[i].tf) { tf = new Map(Object.entries(chunks[i].tf)); n = chunks[i].len; }
      else {
        const toks = tokenize(chunks[i].title + " " + chunks[i].text);
        tf = new Map(); n = toks.length;
        for (const t of toks) tf.set(t, (tf.get(t) || 0) + 1);
      }
      for (const t of tf.keys()) df.set(t, (df.get(t) || 0) + 1);
      tfs[i] = tf; len[i] = n; total += n;
    }
    const avg = total / Math.max(1, N);
    const postings = new Map();
    for (let i = 0; i < N; i++) for (const [t, f] of tfs[i]) {
      let p = postings.get(t); if (!p) postings.set(t, (p = []));
      p.push([i, f]);
    }
    const idf = new Map();
    for (const [t, d] of df) idf.set(t, Math.log(1 + (N - d + 0.5) / (d + 0.5)));
    return { chunks, N, avg, len, postings, idf };
  }

  function search(index, query, opts) {
    opts = opts || {};
    const k1 = 1.4, b = 0.75, limit = opts.limit || 6;
    const q = Array.from(new Set(tokenize(query)));
    const scores = new Map();
    for (const t of q) {
      const p = index.postings.get(t); if (!p) continue;
      const w = index.idf.get(t);
      for (const [i, f] of p) {
        const s = w * (f * (k1 + 1)) / (f + k1 * (1 - b + b * index.len[i] / index.avg));
        scores.set(i, (scores.get(i) || 0) + s);
      }
    }
    let hits = Array.from(scores, ([i, s]) => {
      const c = index.chunks[i];
      let bonus = 1;
      if (c.kind === "letter" || c.kind === "talk" || c.kind === "essay") bonus = 1.15; // his own words first
      if (c.kind === "timeline") bonus = 1.05;
      return { i, s: s * bonus };
    });
    if (opts.year) hits = hits.filter((h) => index.chunks[h.i].year === opts.year);
    if (opts.yearFrom) hits = hits.filter((h) => index.chunks[h.i].year >= opts.yearFrom);
    if (opts.yearTo) hits = hits.filter((h) => index.chunks[h.i].year <= opts.yearTo);
    if (opts.kind) hits = hits.filter((h) => index.chunks[h.i].kind === opts.kind);
    if (opts.notKind) hits = hits.filter((h) => index.chunks[h.i].kind !== opts.notKind);
    hits.sort((a, b) => b.s - a.s);
    // at most two chunks per document so one letter does not crowd out the rest,
    // and unless a kind was asked for, at most half the slots go to compiled wiki pages
    const perDoc = new Map(), out = [];
    const maxWiki = opts.kind ? Infinity : Math.ceil(limit / 2);
    let nWiki = 0;
    for (const h of hits) {
      const c = index.chunks[h.i];
      const n = perDoc.get(c.doc) || 0;
      if (n >= 2) continue;
      if (c.kind === "wiki") { if (nWiki >= maxWiki) continue; nWiki++; }
      perDoc.set(c.doc, n + 1);
      out.push({ score: Math.round(h.s * 100) / 100, chunk: c });
      if (out.length >= limit) break;
    }
    return out;
  }

  return { tokenize, buildIndex, search };
});
