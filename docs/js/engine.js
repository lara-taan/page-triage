// The rule from src/pagetriage, in the browser. tests/test_browser_engine.py checks that both give the same list.
(root => {
  const FADING_LIMIT = 0.35, MIN_MISSING = 10, MIN_CLICKS = 10, LATE_DAYS = 15;
  const ACTIONS = {
    'Whole site fading': 'Check the site once, not page by page',
    'Nearly gone': 'Check that the page opens and is still in Google',
    'One-day spike': 'Wait and look again next month',
    'Losing its place': 'Compare it with the pages now above it, then decide on a refresh',
    'Shown less': 'Check if people still search for this',
    'Shown but not clicked': 'Look at the title and snippet, change little',
  };
  const COLUMN_NAMES = {
    page: ['page', 'url', 'top pages', 'landing page'], date: ['date', 'day'], clicks: ['clicks'],
    views: ['impressions', 'views'], position: ['position', 'average position', 'avg. position'], site: ['site', 'property'],
  };

  const daysIn = month => { const [y, m] = month.split('-').map(Number); return new Date(Date.UTC(y, m, 0)).getUTCDate(); };
  const siteOf = page => { const m = /^https?:\/\/([^/?#]+)/i.exec(page); return m ? m[1].toLowerCase() : 'my site'; };
  const compare = (a, b) => (a < b ? -1 : a > b ? 1 : 0);
  // Round to one decimal like NumPy: a tie goes to the even number
  const round1 = x => { const v = x * 10, f = Math.floor(v), d = v - f; return (d > 0.5 || (d === 0.5 && f % 2) ? f + 1 : f) / 10; };

  function splitCsv(text) {
    const rows = [[]];
    let field = '', quoted = false;
    for (let i = text.charCodeAt(0) === 0xfeff ? 1 : 0; i < text.length; i++) {
      const c = text[i];
      if (quoted) {
        if (c !== '"') field += c;
        else if (text[i + 1] === '"') { field += c; i++; } else quoted = false;
      } else if (c === '"') quoted = true;
      else if (c === ',') { rows.at(-1).push(field); field = ''; }
      else if (c === '\n') { rows.at(-1).push(field); field = ''; rows.push([]); }
      else if (c !== '\r') field += c;
    }
    rows.at(-1).push(field);
    return rows.filter(r => r.length > 1 || r[0].trim());
  }

  /** Turn CSV text into rows of {site, page, date, clicks, views, position}. Throws an Error that a person can read. */
  function parse(text) {
    const [head, ...lines] = splitCsv(text);
    if (!head || !lines.length) throw new Error('The file is empty.');
    const names = head.map(h => h.trim().toLowerCase()), at = {};
    for (const [ours, options] of Object.entries(COLUMN_NAMES)) at[ours] = names.indexOf(options.find(o => names.includes(o)));
    const missing = Object.keys(at).filter(k => at[k] < 0 && k !== 'site').map(k => (k === 'views' ? 'impressions' : k));
    if (missing.length) throw new Error(`The file needs these columns too: ${missing.join(', ')}. It has: ${names.join(', ')}.`);
    return lines.map((line, i) => {
      const number = key => {
        const raw = (line[at[key]] ?? '').trim(), n = Number(raw);
        if (!raw || !Number.isFinite(n)) throw new Error(`Row ${i + 2}: "${raw}" is not a number in the column ${key === 'views' ? 'impressions' : key}.`);
        return n;
      };
      const page = line[at.page], date = (line[at.date] ?? '').trim();
      if (!/^\d{4}-\d{2}-\d{2}$/.test(date)) throw new Error(`Row ${i + 2}: "${date}" should be a date like 2026-05-31.`);
      return { page, date, site: at.site < 0 ? siteOf(page) : line[at.site], clicks: number('clicks'), views: number('views'), position: number('position') };
    });
  }

  /** Months that the data covers from the first to the last day. */
  function fullMonths(rows) {
    let first = rows[0].date, last = first;
    for (const { date } of rows) { if (date < first) first = date; if (date > last) last = date; }
    return [...new Set(rows.map(r => r.date.slice(0, 7)))].sort()
      .filter(m => first <= `${m}-01` && last >= `${m}-${daysIn(m)}`);
  }

  /** One object per page with 10 or more clicks, fading or not. */
  function pagesOf(rows, month) {
    const days = daysIn(month), early = days - LATE_DAYS, pages = new Map();
    for (const r of rows) {
      if (!r.date.startsWith(month)) continue;
      const key = JSON.stringify([r.site, r.page]);
      let p = pages.get(key);
      if (!p) pages.set(key, p = { site: r.site, page: r.page, daily: Array(days).fill(0), views: 0, lateViews: 0, sumPosition: 0, lateSumPosition: 0 });
      const day = +r.date.slice(8), position = (r.position - 1) * r.views;
      p.daily[day - 1] += r.clicks; p.views += r.views; p.sumPosition += position;
      if (day > early) { p.lateViews += r.views; p.lateSumPosition += position; }
    }
    const sum = list => list.reduce((a, b) => a + b, 0), out = [];
    for (const p of pages.values()) {
      p.clicks = sum(p.daily);
      if (p.clicks < MIN_CLICKS) continue;
      p.lateClicks = sum(p.daily.slice(early));
      const earlyViews = p.views - p.lateViews;
      p.earlyPerDay = (p.clicks - p.lateClicks) / early;
      p.latePerDay = p.lateClicks / LATE_DAYS;
      p.lateShare = p.lateClicks / p.clicks;
      p.viewsVsEarly = p.lateViews / LATE_DAYS / (earlyViews / early);
      p.positionChange = p.lateSumPosition / p.lateViews - (p.sumPosition - p.lateSumPosition) / earlyViews;
      p.bestDayShare = Math.max(...p.daily) / p.clicks;
      p.fading = p.lateShare <= FADING_LIMIT;
      p.missingClicks = p.fading ? round1(p.clicks * LATE_DAYS / days - p.lateClicks) : 0;
      out.push(p);
    }
    const sites = {};
    for (const p of out) { const s = sites[p.site] ??= { size: 0, fading: 0 }; s.size++; s.fading += p.fading; }
    for (const p of out) {
      const s = sites[p.site], v = p.viewsVsEarly;
      const codes = {
        whole_site_fading: s.fading / s.size >= 0.4 && s.size >= 20, views_near_zero: v <= 0.1, one_day_spike: p.bestDayShare >= 0.25,
        views_falling: v > 0.1 && v < 0.8, position_dropped: p.positionChange >= 2,
      };
      p.reasons = Object.keys(codes).filter(k => codes[k]).join(' + ') || 'only_clicks_fell';
      p.type = codes.whole_site_fading ? 'Whole site fading' : codes.views_near_zero ? 'Nearly gone' : codes.one_day_spike ? 'One-day spike'
        : codes.views_falling ? (codes.position_dropped ? 'Losing its place' : 'Shown less') : 'Shown but not clicked';
      p.firstStep = ACTIONS[p.type];
    }
    return out;
  }

  /** The ranked list: fading pages with enough missing clicks, the biggest loss first. */
  const reviewList = pages => pages.filter(p => p.fading && p.missingClicks >= MIN_MISSING)
    .sort((a, b) => b.missingClicks - a.missingClicks || compare(a.page, b.page) || compare(a.site, b.site));

  const engine = { parse, fullMonths, pagesOf, reviewList, daysIn, ACTIONS, LATE_DAYS };
  if (typeof module === 'object') module.exports = engine; else root.PageTriage = engine;
})(globalThis);
