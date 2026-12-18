"use strict";

// Shared pieces for every page. Pages read their data from the inline JSON
// block, so the first paint needs no request.
const LI = (() => {
  const root = document.body.dataset.root || "";
  const node = document.getElementById("data");
  const data = node ? JSON.parse(node.textContent) : {};

  function el(tag, attrs, ...kids) {
    const e = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs || {})) {
      if (v == null || v === false) continue;
      if (k === "class") e.className = v;
      else if (k === "text") e.textContent = v;
      else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
      else if (k === "style") e.style.cssText = v;
      else e.setAttribute(k, v === true ? "" : v);
    }
    for (const kid of kids.flat()) if (kid != null && kid !== false) e.append(kid);
    return e;
  }

  const msn = x => x < 10 ? x.toFixed(2) : x < 100 ? x.toFixed(1) : Math.round(x).toLocaleString("en-US");
  const mbn = kib => { const mb = kib / 1024; return mb < 1 ? mb.toFixed(2) : mb < 10 ? mb.toFixed(1) : Math.round(mb).toLocaleString("en-US"); };
  const fmt = {
    score: x => x.toFixed(1), msn, mbn,
    ms: x => msn(x) + " ms",
    mem: kib => mbn(kib) + " MB",
    tok: n => Math.round(n).toLocaleString("en-US"),
    times: r => (r < 10 ? r.toFixed(2) : r < 100 ? r.toFixed(1) : Math.round(r).toLocaleString("en-US")) + "×",
  };
  // Every measure is scored the same way: C is 50, and half the cost of C is 66.7.
  const against = (value, base) => 100 * base / (base + value);

  // A row is [index, speed, memory, code scores, ms, KiB, tokens]. Charts and
  // columns order by the number they print, scored against C's number.
  const measures = [
    { key: "index", label: "Index", head: "Index", title: "Language Index", note: "The mean of the speed, memory and code scores. Taller is better.", score: v => v[0], text: v => fmt.score(v[0]) },
    { key: "speed", label: "Speed", head: "Speed (ms)", title: "Speed", note: "Milliseconds for one run of one program. Taller is faster.", score: (v, c) => against(v[4], c[4]), text: v => msn(v[4]) },
    { key: "memory", label: "Memory", head: "Memory (MB)", title: "Memory", note: "Peak megabytes of one run. Taller is smaller.", score: (v, c) => against(v[5], c[5]), text: v => mbn(v[5]) },
    { key: "code", label: "Code size", head: "Code (tokens)", title: "Code size", note: "Tokens of source for one program. Taller is shorter.", score: (v, c) => against(v[6], c[6]), text: v => fmt.tok(v[6]) },
  ];
  const values = lang => [...lang.x, lang.m[0], lang.m[2], lang.m[3]];

  function logo(lang, cls) {
    return el("img", { class: "logo" + (cls ? " " + cls : ""), src: root + "logos/" + lang.g, alt: "", loading: "lazy", width: 20, height: 20 });
  }

  // rows: [{lang, v}] where v is the seven-value row. Sorted here, best first.
  function chart(box, rows, measure, opts = {}) {
    const c = rows.find(r => r.lang.n === "C").v;
    const order = rows.map(r => ({ ...r, s: measure.score(r.v, c) })).sort((a, b) => b.s - a.s);
    const shown = opts.limit ? order.slice(0, opts.limit) : order;
    const top = Math.max(50, ...shown.map(r => r.s));
    const cols = el("div", { class: "cols", style: `--ref:${(50 / top).toFixed(4)}` }, el("div", { class: "ref" }));
    for (const { lang, v, s } of shown) {
      cols.append(el("a", {
        class: "col" + (lang.n === "C" ? " base" : ""), href: root + "languages/" + lang.s + "/",
        style: `--h:${(100 * s / top).toFixed(2)}` + (lang.c ? `;--c:${lang.c}` : ""),
        title: `${lang.n}: ${measure.text(v)}` + (measure.key === "index" ? "" : ` (score ${fmt.score(s)})`),
        onclick: opts.pick ? e => { e.preventDefault(); opts.pick(lang); } : null,
      },
        el("span", { class: "stack" }, el("span", { class: "val", text: measure.text(v) }), el("span", { class: "fill" })),
        logo(lang), el("span", { class: "name" }, el("span", { text: lang.n }))));
    }
    box.replaceChildren(cols);
    box.scrollLeft = 0;
  }

  function tabs(box, items, current, pick) {
    box.replaceChildren(...items.map(m => el("button", {
      type: "button", role: "tab", "aria-selected": String(m.key === current), text: m.label,
      onclick: () => { for (const b of box.children) b.setAttribute("aria-selected", String(b.textContent === m.label)); pick(m); },
    })));
  }

  // One suggestion list, used as a search field and as a logo dropdown.
  function suggest(input, host, langs, choose, opts = {}) {
    let pop = null, at = 0, found = [];
    const close = () => { if (pop) pop.remove(); pop = null; input.setAttribute("aria-expanded", "false"); };
    function draw() {
      const q = input.value.trim().toLowerCase();
      found = langs().filter(l => !q || l.n.toLowerCase().includes(q)).slice(0, opts.max || 60);
      at = Math.min(at, Math.max(found.length - 1, 0));
      if (!pop) { pop = el("div", { class: opts.inline ? "list" : "pop", role: "listbox" }); host.append(pop); }
      input.setAttribute("aria-expanded", "true");
      pop.replaceChildren(...(found.length ? found.map((l, i) => el("div", {
        role: "option", "aria-selected": String(i === at),
        onmousedown: e => { e.preventDefault(); close(); choose(l); },
        onmousemove: () => { if (at !== i) { at = i; mark(); } },
      }, logo(l), l.n, el("small", { text: "#" + l.r }))) : [el("div", { class: "none", text: "No language matches" })]));
    }
    function mark() {
      [...pop.querySelectorAll("[role=option]")].forEach((o, i) => {
        o.setAttribute("aria-selected", String(i === at));
        if (i === at) o.scrollIntoView({ block: "nearest" });
      });
    }
    input.setAttribute("role", "combobox");
    input.setAttribute("aria-expanded", "false");
    input.addEventListener("focus", () => { at = 0; draw(); });
    input.addEventListener("input", () => { at = 0; draw(); });
    input.addEventListener("blur", close);
    input.addEventListener("keydown", e => {
      if (e.key === "Escape") { close(); input.blur(); }
      if (!pop) return;
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        at = (at + (e.key === "ArrowDown" ? 1 : found.length - 1)) % Math.max(found.length, 1);
        mark();
      }
      if (e.key === "Enter" && found[at]) { e.preventDefault(); const l = found[at]; close(); choose(l); }
    });
    return { close };
  }

  // A button that shows the chosen language with its logo and opens the list.
  function picker(host, langs, current, choose, small) {
    const wrap = el("div", { class: "picker" + (small ? " small" : "") });
    const button = el("button", { class: "pick-btn", type: "button", "aria-haspopup": "listbox" });
    const show = l => button.replaceChildren(logo(l, small ? "" : "lg"), l.n, el("small", { text: "#" + l.r }));
    show(current);
    button.addEventListener("click", () => {
      if (wrap.querySelector(".pop")) return;
      const input = el("input", { type: "search", placeholder: "Find a language", autocomplete: "off", spellcheck: "false" });
      const holder = el("div", { class: "pop" }, input);
      wrap.append(holder);
      suggest(input, holder, () => langs, l => { show(l); holder.remove(); button.focus(); choose(l); }, { max: 200, inline: true });
      input.addEventListener("blur", () => setTimeout(() => holder.remove(), 0));
      input.focus();
    });
    wrap.append(button);
    host.append(wrap);
    return { show };
  }

  function code(lang, title, text, links = []) {
    const pre = el("pre", {}, text.replace(/\n$/, "").split("\n").map(line => el("span", { text: line || " " })));
    const copy = el("button", { class: "btn", type: "button", text: "Copy" });
    copy.addEventListener("click", async () => {
      try { await navigator.clipboard.writeText(text); copy.textContent = "Copied"; }
      catch { copy.textContent = "Press Ctrl+C"; getSelection().selectAllChildren(pre); }
      setTimeout(() => { copy.textContent = "Copy"; }, 1400);
    });
    return el("div", { class: "code" },
      el("header", {}, el("strong", {}, logo(lang), lang.n), el("span", { text: title }), el("span", { class: "grow" }), ...links, copy), pre);
  }

  const cache = new Map();
  function load(path) {
    if (!cache.has(path)) cache.set(path, fetch(root + "data/" + path).then(r => { if (!r.ok) throw new Error(path); return r.json(); }));
    return cache.get(path);
  }

  // Header: theme switch and language search.
  const html = document.documentElement;
  document.getElementById("theme").addEventListener("click", () => {
    const dark = html.dataset.theme ? html.dataset.theme === "dark" : matchMedia("(prefers-color-scheme:dark)").matches;
    html.dataset.theme = dark ? "light" : "dark";
    try { localStorage.setItem("theme", html.dataset.theme); } catch {}
  });
  const find = document.getElementById("find");
  let all = data.langs || null;
  if (!all) find.addEventListener("focus", () => load("index.json").then(d => { all = d.languages; find.dispatchEvent(new Event("input")); }), { once: true });
  suggest(find, find.parentElement, () => all || [], l => { location.href = root + "languages/" + l.s + "/"; }, { max: 8 });
  addEventListener("keydown", e => {
    if (e.key === "/" && !/^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName)) { e.preventDefault(); find.focus(); }
  });

  // Any command line with a Copy button beside it.
  document.addEventListener("click", async event => {
    const button = event.target.closest("[data-copy]");
    if (!button) return;
    const code = button.parentElement.querySelector("code");
    try { await navigator.clipboard.writeText(code.textContent); button.textContent = "Copied"; }
    catch { button.textContent = "Press Ctrl+C"; getSelection().selectAllChildren(code); }
    setTimeout(() => { button.textContent = "Copy"; }, 1400);
  });

  return { root, data, el, fmt, against, measures, values, logo, chart, tabs, suggest, picker, code, load };
})();
