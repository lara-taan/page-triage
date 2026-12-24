{
  const { parse, fullMonths, pagesOf, reviewList, LATE_DAYS } = PageTriage;
  const $ = q => document.querySelector(q);
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
  const shape = (tag, attrs, parent, text) => { const e = document.createElementNS('http://www.w3.org/2000/svg', tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (text != null) e.textContent = text; parent.append(e); return e; };
  const count = (n, word) => `${n.toLocaleString('en')} ${word}${n === 1 ? '' : 's'}`;
  const monthName = m => new Date(`${m}-15T12:00Z`).toLocaleDateString('en', { month: 'long', year: 'numeric', timeZone: 'UTC' });
  const pathOf = p => p.page.replace(/^https?:\/\/[^/?#]+(?=.)/i, '');
  const state = { rows: [], pages: [], list: [], chosen: 0 };

  // ---- Loading data ----
  function load(text, name) {
    const rows = parse(text), months = fullMonths(rows);
    if (!months.length) throw new Error('The file needs at least one full month, from the first to the last day.');
    state.rows = rows;
    $('#month').replaceChildren(...months.reverse().map(m => new Option(monthName(m), m)));
    $('#source').textContent = name ? `Your file: ${name}` : 'You are looking at an example with three made-up websites.';
    $('#example').hidden = !name;
    analyse();
  }
  function analyse() {
    state.pages = pagesOf(state.rows, $('#month').value);
    const sites = [...new Set(state.pages.map(p => p.site))].sort();
    $('#site').replaceChildren(new Option('All websites', ''), ...sites.map(s => new Option(s, s)));
    render();
  }
  const say = message => { $('#error').hidden = !message; $('#error').textContent = message ?? ''; };

  $('#open').onclick = () => $('#file').click();
  $('#file').onchange = async e => {
    const file = e.target.files[0];
    e.target.value = '';
    if (!file) return;
    try { load(await file.text(), file.name); say(); $('.tool').scrollIntoView(); } catch (error) { say(error.message); $('#error').scrollIntoView({ block: 'center' }); }
  };
  $('#example').onclick = () => { load(SAMPLE_CSV); say(); };
  $('#help').onclick = () => { const box = $('#format'); box.hidden = !box.hidden; $('#help').setAttribute('aria-expanded', !box.hidden); if (!box.hidden) box.scrollIntoView({ block: 'center' }); };
  $('#month').onchange = analyse;
  $('#site').onchange = $('#top').oninput = () => render();

  // ---- The list ----
  function render() {
    const site = $('#site').value, k = +$('#top').value, pages = state.pages.filter(p => !site || p.site === site);
    const all = reviewList(pages), missing = list => list.reduce((s, p) => s + p.missingClicks, 0);
    state.list = all.slice(0, k); state.chosen = 0;
    $('#topn').textContent = k;
    $('#summary').textContent = !pages.length ? 'No page has 10 or more clicks in this month.'
      : !all.length ? `None of the ${count(pages.length, 'page')} is fading enough to need a review.`
      : `${all.length} of ${count(pages.length, 'page')} faded enough to need a review. ` + (state.list.length < all.length
        ? `The ${state.list.length} below hold ${Math.round(100 * missing(state.list) / missing(all))}% of their missing clicks.` : 'All of them are below.');
    $('#list').replaceChildren(...state.list.map((p, i) => {
      const item = el('li'), button = el('button');
      button.type = 'button';
      const name = el('span', 'name', pathOf(p));
      name.append(el('span', 'type', p.type));
      button.append(el('span', 'no', i + 1), name, spark(p.daily), el('span', 'lost', Math.round(p.missingClicks).toLocaleString('en')));
      button.onclick = () => { choose(i); if (matchMedia('(max-width:860px)').matches) { $('#detail').focus({ preventScroll: true }); $('#detail').scrollIntoView(); } };
      item.append(button);
      return item;
    }));
    triage(state.list.length, all.length - state.list.length, pages.length - all.length);
    $('.work').hidden = !state.list.length;
    if (state.list.length) choose(0);
  }

  function spark(daily) {
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg'), w = 110 / daily.length, tall = Math.max(...daily);
    svg.setAttribute('viewBox', '0 0 110 32'); svg.setAttribute('aria-hidden', 'true');
    daily.forEach((v, d) => { const h = v / tall * 32; shape('rect', { x: d * w, y: 32 - h, width: w - 0.8, height: h, fill: d >= daily.length - LATE_DAYS ? 'var(--rule)' : 'var(--early)' }, svg); });
    return svg;
  }
  // One square for each page. On a big site, one square stands for several pages.
  function triage(now, fade, fine) {
    const each = Math.ceil((now + fade + fine) / 90) || 1;
    $('#squares').replaceChildren(...[['now', now], ['fade', fade], ['', fine]].flatMap(([kind, n]) => Array.from({ length: Math.ceil(n / each) }, () => el('i', kind))));
    for (const [id, n] of [['#nnow', now], ['#nfade', fade], ['#nfine', fine]]) $(id).textContent = n.toLocaleString('en');
    $('#each').textContent = each > 1 ? `One square is about ${each} pages` : '';
  }

  // ---- One page ----
  const change = x => { const p = Math.round(100 * (x - 1)); return p === 0 ? 'no change' : `${p > 0 ? '+' : '−'}${Math.abs(p)}%`; };
  function choose(i) {
    state.chosen = i;
    document.querySelectorAll('#list button').forEach((b, j) => b.setAttribute('aria-pressed', i === j));
    const p = state.list[i], days = p.daily.length, facts = el('dl'), step = el('div', 'step');
    const moved = p.positionChange, places = Math.abs(moved).toFixed(1);
    step.append(el('span', '', 'First step'), el('b', '', p.firstStep));
    for (const [name, value] of [
      ['Clicks a day', `${p.earlyPerDay.toFixed(1)}, then ${p.latePerDay.toFixed(1)}`],
      ['Views in Google', Number.isFinite(p.viewsVsEarly) ? change(p.viewsVsEarly) : 'no early views'],
      ['Position in Google', !Number.isFinite(moved) ? 'not shown anymore' : places === '0.0' ? 'no change' : `${places} places ${moved > 0 ? 'lower' : 'higher'}`],
      ['Clicks from the best day', `${Math.round(100 * p.bestDayShare)}%`],
      ['Missing clicks', p.missingClicks.toLocaleString('en')],
    ]) facts.append(el('dt', '', name), el('dd', '', value));
    const note = el('p', 'chartnote', `Clicks a day. ${Math.round(100 * p.lateShare)}% came in the last 15 days.`), plot = el('div', 'plot');
    $('#detail').replaceChildren(el('h2', '', pathOf(p)), el('p', 'where', `${p.site} · ${p.type}`), note, plot, step, facts);
    bars(plot, p, days);
  }
  function bars(plot, p, days) {
    const svg = shape('svg', { height: 170, role: 'img', 'aria-label': `Clicks for each day: ${p.daily.join(', ')}` }, plot);
    const W = plot.clientWidth, H = 170, base = H - 24, w = W / days, tall = Math.max(...p.daily), Y = v => base - v / tall * (base - 20);
    svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
    p.daily.forEach((v, d) => {
      const late = d >= days - LATE_DAYS, g = shape('g', {}, svg);
      shape('title', {}, g, `Day ${d + 1}: ${count(v, 'click')}`);
      shape('rect', { x: d * w, y: 0, width: w, height: base, fill: 'transparent' }, g);
      if (v) shape('rect', { x: d * w + 1, y: Y(v), width: w - 2, height: base - Y(v), rx: 2, fill: late ? 'var(--rule)' : 'var(--early)' }, g);
    });
    const steady = Y(p.clicks / days);
    shape('line', { x1: 0, x2: W, y1: steady, y2: steady, stroke: 'var(--soft)', 'stroke-width': 1.5, 'stroke-dasharray': '6 4' }, svg);
    shape('text', { x: W, y: steady - 7, 'text-anchor': 'end', style: 'fill:var(--ink)' }, svg, 'If it were steady');
    shape('text', { x: 0, y: H - 5 }, svg, 'Day 1');
    shape('text', { x: (days - LATE_DAYS) * w, y: H - 5 }, svg, 'Last 15 days');
  }

  $('#download').onclick = () => {
    const quote = v => `"${String(v).replaceAll('"', '""')}"`;
    const lines = state.list.map((p, i) => [i + 1, quote(p.site), quote(p.page), p.clicks, p.missingClicks, p.earlyPerDay.toFixed(2), p.latePerDay.toFixed(2), quote(p.reasons), quote(p.type), quote(p.firstStep)].join(','));
    const link = el('a');
    link.href = URL.createObjectURL(new Blob([['rank,site,page,clicks,missing_clicks,early_per_day,late_per_day,reasons,type,first_step', ...lines].join('\n') + '\n'], { type: 'text/csv' }));
    link.download = `review-list-${$('#month').value}.csv`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  };

  // ---- The six monthly tests ----
  const LISTS = [['The rule', '--rule'], ['The model', '--model'], ['Random pick', '--ink']], MONTHS = BACKTEST.months;
  const at = (list, m) => BACKTEST.precision_at_50[list][m], pct = v => (v == null ? 'not tested' : `${Math.round(100 * v)}%`);
  const short = m => new Date(`${m}-15T12:00Z`).toLocaleDateString('en', { month: 'short', timeZone: 'UTC' });
  const swatch = (color, dashed) => { const i = el('i'); i.style.borderColor = `var(${color})`; if (dashed) i.style.borderTopStyle = 'dashed'; return i; };
  for (const [name, c] of LISTS) { const s = el('span'); s.append(swatch(c, name === 'Random pick'), name); $('#legend').append(s); }
  let mark, X, now = MONTHS.length - 1;
  function lines() {
    const svg = $('#lines svg'), W = svg.clientWidth, H = 260, L = 46, R = 8, T = 10, B = 28;
    X = i => L + 16 + i * (W - L - R - 32) / (MONTHS.length - 1);
    const Y = v => T + (1 - v) * (H - T - B);
    svg.replaceChildren(); svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
    for (const v of [0, 0.25, 0.5, 0.75, 1]) { shape('line', { x1: L, x2: W - R, y1: Y(v), y2: Y(v), stroke: 'var(--line)' }, svg); shape('text', { x: L - 8, y: Y(v) + 5, 'text-anchor': 'end' }, svg, pct(v)); }
    MONTHS.forEach((m, i) => shape('text', { x: X(i), y: H - 6, 'text-anchor': 'middle' }, svg, short(m)));
    mark = shape('line', { y1: T, y2: H - B, stroke: 'var(--soft)', visibility: 'hidden' }, svg);
    for (const [name, c] of [...LISTS].reverse()) {
      const points = MONTHS.map((m, i) => [i, at(name, m)]).filter(p => p[1] != null);
      shape('path', { d: 'M' + points.map(([i, v]) => `${X(i)} ${Y(v)}`).join('L'), fill: 'none', stroke: `var(${c})`, 'stroke-width': name === 'The rule' ? 3 : 2, ...(name === 'Random pick' && { 'stroke-dasharray': '6 4' }) }, svg);
      for (const [i, v] of points) shape('circle', { cx: X(i), cy: Y(v), r: name === 'The rule' ? 5 : 4, fill: `var(${c})`, stroke: 'var(--bg)', 'stroke-width': 2 }, svg);
    }
  }
  const box = $('#lines'), tip = $('#tip');
  function show(i) {
    now = i;
    for (const [k, v] of [['x1', X(i)], ['x2', X(i)], ['visibility', 'visible']]) mark.setAttribute(k, v);
    tip.replaceChildren(`List of ${monthName(MONTHS[i])}`);
    for (const [name, c] of LISTS) { const d = el('div'); d.append(swatch(c, name === 'Random pick'), el('b', '', pct(at(name, MONTHS[i]))), ` ${name}`); tip.append(d); }
    tip.hidden = false;
    tip.style.left = `${X(i) + 14 + tip.offsetWidth > box.clientWidth ? Math.max(0, X(i) - tip.offsetWidth - 14) : X(i) + 14}px`;
  }
  const hide = () => { tip.hidden = true; mark?.setAttribute('visibility', 'hidden'); };
  box.addEventListener('pointermove', e => { const x = e.clientX - box.getBoundingClientRect().left; show(MONTHS.reduce((best, _, i) => (Math.abs(X(i) - x) < Math.abs(X(best) - x) ? i : best), 0)); });
  box.addEventListener('pointerleave', hide); box.addEventListener('blur', hide); box.addEventListener('focus', () => show(now));
  box.addEventListener('keydown', e => { const step = { ArrowLeft: -1, ArrowRight: 1 }[e.key]; if (step) { e.preventDefault(); show(Math.min(MONTHS.length - 1, Math.max(0, now + step))); } });
  $('#linetable').innerHTML = `<table><tr><th>List</th>${MONTHS.map(m => `<th>${short(m)}</th>`).join('')}</tr>${LISTS.map(([n]) => `<tr><th>${n}</th>${MONTHS.map(m => `<td>${at(n, m) == null ? '–' : pct(at(n, m))}</td>`).join('')}</tr>`).join('')}</table>`;

  load(SAMPLE_CSV);
  let width = 0;
  new ResizeObserver(([entry]) => { if (entry.contentRect.width === width) return; width = entry.contentRect.width; lines(); hide(); if (state.list.length) choose(state.chosen); }).observe($('main'));
}
