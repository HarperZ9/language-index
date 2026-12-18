"use strict";

(() => {
  const { el, fmt, against, measures, logo, chart, tabs, load, root } = LI;
  const { langs, summary, families, programs, excluded } = LI.data;
  const $ = id => document.getElementById(id);
  const base = langs.find(l => l.n === "C");

  // Run it locally: the panel opens in place, and the command follows the chosen mode.
  const runModes = [
    { key: "", label: "Benchmark", note: "Times every program in two sessions and prints a ranked table." },
    { key: " --check", label: "Check answers only", note: "Runs every program on fresh inputs and compares the answers. No timing." },
  ];
  const runCommand = $("run-command");
  const pickRun = mode => {
    runCommand.textContent = runCommand.dataset.base + mode.key;
    $("run-note").textContent = mode.note;
  };
  tabs($("run-mode"), runModes, "", pickRun);
  pickRun(runModes[0]);
  const showRun = open => {
    $("run").hidden = !open;
    $("run-open").setAttribute("aria-expanded", String(open));
  };
  $("run-open").addEventListener("click", () => showRun($("run").hidden));
  if (location.hash === "#run") showRun(true);

  // Startup is measured apart from the index and scored against C the same way.
  const startup = { key: "startup", label: "Startup", head: "Startup (ms)", title: "Startup",
    note: "Milliseconds to start, answer one input and exit. Not part of the index. Taller is faster.",
    score: (v, c) => against(v[7], c[7]), text: v => fmt.msn(v[7]) };
  const all = langs.map(l => ({ lang: l, v: [...LI.values(l), l.st] }));

  // Three leaders ------------------------------------------------------------
  $("highlights").replaceChildren(...measures.slice(1).map(m => {
    const box = el("div", { class: "scroller" });
    chart(box, all, m, { limit: 10 });
    return el("div", { class: "panel" },
      el("h2", {}, el("i", { class: "dot" }), { speed: "Fastest", memory: "Smallest in memory", code: "Least code" }[m.key]),
      el("p", { class: "sub", text: { speed: "Milliseconds for one run", memory: "Peak megabytes of one run", code: "Tokens of source per program" }[m.key] }), box);
  }));

  // Every language ------------------------------------------------------------
  const wide = [...measures, startup];
  function draw(m) {
    $("chart-title").textContent = m.title;
    $("chart-note").textContent = m.note + " The dashed line is C. Scroll sideways for all " + langs.length + ".";
    chart($("chart"), all, m);
  }
  tabs($("chart-measure"), wide, "index", draw);
  draw(wide[0]);
  // A mouse wheel has no sideways axis, so let it move the chart while there is somewhere to go.
  $("chart").addEventListener("wheel", e => {
    const box = e.currentTarget;
    if (Math.abs(e.deltaX) >= Math.abs(e.deltaY) || e.shiftKey) return;
    const next = box.scrollLeft + e.deltaY;
    if (next < 0 || next > box.scrollWidth - box.clientWidth) return;
    e.preventDefault();
    box.scrollLeft = next;
  }, { passive: false });

  // Leaderboard ---------------------------------------------------------------
  const columns = [...measures, startup];
  let rows = all, sort = "index", down = true, scoped = false;
  const scope = $("scope");
  scope.append(new Option(`All ${summary.programs} programs`, ""));
  const kinds = el("optgroup", { label: "A kind of program" });
  families.forEach(f => kinds.append(new Option(f, "f:" + f)));
  const single = el("optgroup", { label: "One program" });
  programs.forEach(p => single.append(new Option(p.title, "t:" + p.id)));
  scope.append(kinds, single);

  function head() {
    const shown = columns.filter(c => !(scoped && c.key === "startup"));
    const cell = (key, label) => el("th", { scope: "col", "aria-sort": sort === key ? (down ? "descending" : "ascending") : null },
      el("button", { type: "button", text: label, onclick: () => { down = sort === key ? !down : true; sort = key; render(); } }));
    $("board").tHead.replaceChildren(el("tr", {}, el("th", { scope: "col", text: "#" }), cell("name", "Language"), ...shown.map(c => cell(c.key, c.head))));
    return shown;
  }

  function render() {
    const shown = head();
    const q = $("filter").value.trim().toLowerCase();
    const c = rows.find(r => r.lang.n === "C").v;
    const scored = rows.map(r => ({ ...r, s: shown.map(m => m.score(r.v, c)) }));
    const rank = new Map(scored.slice().sort((a, b) => b.v[0] - a.v[0]).map((r, i) => [r.lang.s, scoped ? i + 1 : r.lang.r]));
    const best = shown.map((m, i) => Math.max(...scored.map(r => r.s[i])));
    const at = shown.findIndex(m => m.key === sort);
    const order = scored.slice().sort((a, b) => sort === "name" ? a.lang.n.localeCompare(b.lang.n) : b.s[at] - a.s[at]);
    if (!down) order.reverse();
    const visible = order.filter(r => !q || r.lang.n.toLowerCase().includes(q));
    $("board").tBodies[0].replaceChildren(...visible.map(({ lang, v, s }) => {
      const href = root + "languages/" + lang.s + "/";
      const tr = el("tr", { class: lang.n === "C" ? "base" : null },
        el("td", { class: "rank", text: rank.get(lang.s) }),
        el("td", {}, el("a", { class: "who", href }, logo(lang), lang.n, lang.n === "C" ? el("span", { class: "tag", text: "baseline" }) : null, el("small", { text: lang.v }))),
        ...shown.map((m, i) => el("td", { class: s[i] === best[i] ? "win" : null },
          el("span", { class: "cell" + (m.key === "index" ? " lead" : ""), style: `--w:${s[i].toFixed(1)}` + (lang.c ? `;--c:${lang.c}` : "") },
            el("b", { text: m.text(v) }), el("i")))));
      tr.addEventListener("click", e => { if (!e.target.closest("a") && !getSelection().toString()) location.href = href; });
      return tr;
    }));
    $("board-empty").hidden = visible.length > 0;
    $("board-note").textContent = (scoped ? scope.selectedOptions[0].text + ". " : "Typical result across all programs. ") +
      "Half a bar equals C. Select a column to sort.";
  }

  scope.addEventListener("change", async () => {
    const [kind, key] = [scope.value.slice(0, 1), scope.value.slice(2)];
    if (!kind) { rows = all; scoped = false; }
    else {
      const table = (await load("scopes.json"))[kind === "f" ? "families" : "tasks"][key];
      rows = langs.map(l => ({ lang: l, v: table[l.s] }));
      scoped = true;
      if (sort === "startup") sort = "index";
    }
    render();
  });
  $("filter").addEventListener("input", render);
  render();

  // Speed against code size -----------------------------------------------------
  (() => {
    const W = 1000, H = 440, pad = { l: 56, r: 24, t: 14, b: 40 };
    const xs = langs.map(l => l.m[3]), ys = langs.map(l => l.m[0]);
    const x0 = Math.min(...xs) * 0.95, x1 = Math.max(...xs) * 1.03;
    const y0 = Math.log10(Math.min(...ys) * 0.8), y1 = Math.log10(Math.max(...ys) * 1.25);
    const X = v => pad.l + (v - x0) / (x1 - x0) * (W - pad.l - pad.r);
    const Y = v => pad.t + (y1 - Math.log10(v)) / (y1 - y0) * (H - pad.t - pad.b);
    const ns = "http://www.w3.org/2000/svg";
    const s = (tag, attrs, text) => { const e = document.createElementNS(ns, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (text != null) e.textContent = text; return e; };
    const svg = s("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Time per run against tokens of source per program, one point per language" });
    for (let p = Math.ceil(y0); p <= Math.floor(y1); p++) {
      const y = Y(10 ** p);
      svg.append(s("line", { class: "grid", x1: pad.l, x2: W - pad.r, y1: y, y2: y }), s("text", { x: pad.l - 8, y: y + 4, "text-anchor": "end" }, 10 ** p + " ms"));
    }
    const step = (x1 - x0) / 6;
    for (let i = 0; i <= 6; i++) {
      const v = Math.round((x0 + i * step) / 10) * 10;
      svg.append(s("text", { x: X(v), y: H - pad.b + 18, "text-anchor": "middle" }, v));
    }
    svg.append(s("text", { x: W - pad.r, y: H - 4, "text-anchor": "end" }, "Tokens of source per program"), s("text", { x: pad.l, y: 10 }, "Time per run (log scale)"));
    const front = langs.filter(a => !langs.some(b => b !== a && b.m[3] <= a.m[3] && b.m[0] <= a.m[0] && (b.m[3] < a.m[3] || b.m[0] < a.m[0])))
      .sort((a, b) => a.m[3] - b.m[3]);
    svg.append(s("polyline", { class: "front", points: front.map(l => X(l.m[3]) + "," + Y(l.m[0])).join(" ") }));
    const tip = el("div", { class: "tip", hidden: true });
    const named = new Map([...front, base].map((l, i) => [l, i]));
    for (const l of langs) {
      const a = s("a", { href: root + "languages/" + l.s + "/", "aria-label": `${l.n}: ${fmt.ms(l.m[0])}, ${fmt.tok(l.m[3])} tokens` });
      const cx = X(l.m[3]), cy = Y(l.m[0]);
      a.append(s("rect", { x: cx - 9, y: cy - 9, width: 18, height: 18, rx: 4, fill: "#fff" }),
        s("image", { href: root + "logos/" + l.g, x: cx - 8, y: cy - 8, width: 16, height: 16 }));
      if (named.has(l)) a.append(s("text", { class: "lab", x: cx + 12, y: cy + (named.get(l) % 2 ? 16 : -6) }, l.n));
      const show = () => {
        tip.hidden = false;
        tip.textContent = `${l.n} · ${fmt.ms(l.m[0])} · ${fmt.tok(l.m[3])} tokens`;
        const box = svg.getBoundingClientRect();
        tip.style.left = cx / W * box.width + "px";
        tip.style.top = cy / H * box.height + "px";
      };
      a.addEventListener("mouseenter", show);
      a.addEventListener("focus", show);
      a.addEventListener("mouseleave", () => { tip.hidden = true; });
      a.addEventListener("blur", () => { tip.hidden = true; });
      svg.append(a);
    }
    $("frontier").replaceChildren(svg, tip);
  })();

  // Not measured ----------------------------------------------------------------
  const groups = new Map();
  for (const e of excluded) groups.set(e.group, [...(groups.get(e.group) || []), e]);
  $("excluded").replaceChildren(...[...groups].flatMap(([group, items]) => [
    el("h3", { text: group[0].toUpperCase() + group.slice(1) + " · " + items.length }),
    el("ul", { class: "reasons" }, items.map(e => el("li", {}, el("a", { href: e.url, rel: "noopener", text: e.name }), el("span", { text: e.reason })))),
  ]));
})();
