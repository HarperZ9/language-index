"use strict";

(() => {
  const { el, fmt, measures, chart, tabs, picker, load, root } = LI;
  const { langs, programs, families } = LI.data;
  const $ = id => document.getElementById(id);
  const query = new URLSearchParams(location.search);
  let program = programs.find(p => p.id === query.get("p")) || programs[0];
  let lang = langs.find(l => l.s === query.get("l")) || langs[0];
  let measure = measures[0];

  const links = new Map();
  $("program-list").replaceChildren(...Object.entries(families).flatMap(([family, ids]) => [
    el("h3", { text: family }),
    ...ids.map(id => {
      const p = programs.find(x => x.id === id);
      const a = el("a", { href: "?p=" + id, text: p.title, title: p.does });
      a.addEventListener("click", e => { e.preventDefault(); program = p; draw(); });
      links.set(id, a);
      return a;
    }),
  ]));

  const choose = picker($("program-lang"), langs, lang, l => { lang = l; draw(); }, true);
  tabs($("program-measure"), measures, "index", m => { measure = m; draw(); });

  async function draw() {
    history.replaceState(null, "", `?p=${program.id}&l=${lang.s}`);
    for (const [id, a] of links) a.toggleAttribute("aria-current", id === program.id);
    $("program-title").textContent = program.title;
    $("program-does").textContent = (program.does ? program.does + " " : "") + measure.note;
    const mine = [program, lang];
    const scopes = await load("scopes.json");
    if (mine[0] !== program) return;
    const table = scopes.tasks[program.id];
    chart($("program-chart"), langs.map(l => ({ lang: l, v: table[l.s] })), measure, { pick: l => { lang = l; choose.show(l); draw(); } });
    const codes = await load("program/" + program.id + ".json");
    if (mine[0] !== program || mine[1] !== lang) return;
    const v = table[lang.s];
    const place = langs.map(l => table[l.s][0]).filter(x => x > v[0]).length + 1;
    $("program-code-note").textContent = `${lang.n} is #${place} of ${langs.length} on this program: ${fmt.ms(v[4])}, ${fmt.mem(v[5])}, ${fmt.tok(v[6])} tokens.`;
    $("program-code").replaceChildren(LI.code(lang, program.title, codes[lang.s], [
      el("a", { class: "btn", href: `${root}compare/?a=${lang.s}&p=${program.id}`, text: "Compare" }),
      el("a", { class: "btn", href: `${root}languages/${lang.s}/?p=${program.id}`, text: lang.n + " page" }),
    ]));
  }
  choose.show(lang);
  draw();
  const current = links.get(program.id);
  if (current && query.get("p")) current.scrollIntoView({ block: "center" });
})();
