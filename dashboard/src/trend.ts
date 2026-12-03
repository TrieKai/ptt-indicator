// PTT 趨勢頁（trend/，頁名「畢業文與創作文趨勢」）：只看 PTT 篇數的走勢，給鄉民看「現在多不多」，不談回測。
// 三個區塊：現在（三格）、篇數走勢（指數、畢業文、創作文三條）、跟過去幾次比（橫條）。
import type { DailyRow, EventRow } from './data.ts';
import type { Dashboard } from './runtime.ts';
import { chartLinkUrl } from './chart-link.ts';
import type { ArticleKind } from './chart-link.ts';
import { pageUrl } from './pages.ts';
import { drawChartLabels } from './chart-labels.ts';
import { registerChartTouch } from './chart-touch.ts';
import { dualLoss, shortDay } from './signals.ts';
import type { ChartWindow } from './chart-touch.ts';

type Charts = typeof import('./charts.ts');
type DropEvent = Extract<EventRow, { signal: 'drop' }>;

// 看板 2019 年 2 月以前的一般文章已被自動刪除：那之前的 0 篇不是真的沒有，畢業文從 3 月起畫
const PTT_SINCE = '2019-03-01';
const LOSS_LINE = dualLoss;   // 雙重確認的畢業文門檻（2026/12/3 起 2 篇）
const PAST = 250;      // 創作文平常範圍：過去 250 個交易日，跟創作文熱度同一段
const APART = 20;      // 創作文高峰相隔 20 個交易日以上才算另一次；畢業文達門檻的日子相隔 20 個交易日以內算同一波
const PEAKS = 6;
const CREATIVE_FLOOR = 15;   // 還沒有平常範圍的時候（2020/3/19–2021/3/26），5 日 15 篇以上才標高峰
const DROP_OFFSETS = [20, 34, 48, -14, -28, -42] as const;   // 大跌段的跌幅先試標在最低點下方，跟首頁走勢圖一樣

type TrendRow = {
  date: string; t: Date; taiex: number;
  l5: number | null;                       // 2019/3 以前沒有文章資料
  c5: number | null;                       // 〔創作〕分類出現前沒有
  low: number | null; p90: number | null;  // 創作文平常範圍：過去 250 個交易日的中間八成（第 10 到第 90 百分位）
  dd: number; hi: number; hiDate: string;  // 加權距前 60 個交易日最高收盤
};

const parse = (date: string) => new Date(date + 'T00:00:00Z');
const slash = (date: string) => date.replaceAll('-', '/');
const md = (date: string) => { const [, mo, d] = date.split('-').map(Number); return mo + '/' + d; };   // 12/2，不補零
// 圖上標籤的日期：一年內寫「11/20」，更長的期間寫「2025/4/8」，都不補零
const shortDate = (date: string, withYear: boolean) => {
  const [y, mo, d] = date.split('-').map(Number);
  return (withYear ? y + '/' : '') + mo + '/' + d;
};
const weekday = (date: string) => '日一二三四五六'[parse(date).getUTCDay()];
const dateW = (date: string) => slash(date) + '（' + weekday(date) + '）';
const num = (x: number, d = 0) => x.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
const pct = (x: number) => (x * 100).toFixed(1) + '%';

let cached: { source: DailyRow[]; rows: TrendRow[] } | undefined;
function derive(source: DailyRow[]): TrendRow[] {
  if (cached?.source === source) return cached.rows;
  const creativeSince = source.find((r) => r.c5 > 0)?.date;
  const c5 = source.map((r) => r.c5);
  const rows = source.map((r, i): TrendRow => {
    let low: number | null = null, p90: number | null = null;
    // 創作文熱度有值的日子，過去 250 天都在分類出現之後。取第 25、225 小的值（最近排名法），中間約八成的日子落在這裡；
    // 5 日篇數比第 225 小的值多，就是比過去 250 天中至少 225 天多，也就是熱度 ≥90
    if (r.cheat != null && i >= PAST) {
      const past = c5.slice(i - PAST, i).sort((a, b) => a - b);
      low = past[Math.ceil(PAST * 0.1) - 1];
      p90 = past[Math.ceil(PAST * 0.9) - 1];
    }
    let hi = r.taiex, hiDate = r.date;
    for (let j = Math.max(0, i - 60); j <= i; j++) if (source[j].taiex > hi) { hi = source[j].taiex; hiDate = source[j].date; }
    return {
      date: r.date, t: parse(r.date), taiex: r.taiex,
      l5: r.date >= PTT_SINCE ? r.l5 : null,
      c5: creativeSince && r.date >= creativeSince ? r.c5 : null,
      low, p90, dd: r.taiex / hi - 1, hi, hiDate,
    };
  });
  cached = { source, rows };
  return rows;
}

// 創作文：篇數最多的幾天，彼此相隔 20 個交易日以上
function creativePeaks(rows: TrendRow[]) {
  const order = rows.flatMap((r, i) => r.c5 == null ? [] : [i]).sort((a, b) => (rows[b].c5 ?? 0) - (rows[a].c5 ?? 0) || a - b);
  const picked: number[] = [];
  for (const i of order) {
    if (picked.every((j) => Math.abs(i - j) > APART)) picked.push(i);
    if (picked.length >= PEAKS) break;
  }
  return picked.map((i) => rows[i]);
}

// 畢業文：達門檻（LOSS_LINE）的日子相隔 20 個交易日以內算同一波，每一波取篇數最多的第一天
function lossWaves(rows: TrendRow[]) {
  const waves: { start: number; end: number }[] = [];
  rows.forEach((r, i) => {
    if (r.l5 == null || r.l5 < LOSS_LINE) return;
    const last = waves.at(-1);
    if (last && i - last.end <= APART) last.end = i;
    else waves.push({ start: i, end: i });
  });
  return waves.map(({ start, end }) => {
    let peak = start;
    for (let i = start; i <= end; i++) if ((rows[i].l5 ?? 0) > (rows[peak].l5 ?? 0)) peak = i;
    return rows[peak];
  }).reverse();
}

function placeTipBeside(tip: HTMLElement, from: number, to: number, bound: number, gap = 12) {
  const lo = Math.min(from, to), hi = Math.max(from, to);
  tip.style.left = '0px';
  const width = tip.offsetWidth;
  const left = bound - hi >= lo ? Math.min(hi + gap, bound - width) : lo - gap - width;
  tip.style.left = Math.max(0, left) + 'px';
}

function make<K extends keyof HTMLElementTagNameMap>(tag: K, className?: string, text?: string) {
  const el = document.createElement(tag);
  if (className) el.className = className;
  if (text != null) el.textContent = text;
  return el;
}

function postsLink(signal: 'loss' | 'creative', text: string) {
  const url = pageUrl('posts');
  url.search = new URLSearchParams({ post: signal, date: 'window-latest' }).toString();
  url.hash = 'lb-posts';
  const a = make('a', 'lb-trend-link', text);
  a.href = url.href;
  return a;
}

function failed(el: HTMLElement, text: string) {
  el.classList.remove('dash-skeleton');
  el.replaceChildren(make('p', 'lb-err', text));
}

export function registerTrend(dash: Dashboard, charts: () => Charts) {
  // 期間與放大：滑鼠框選、雙指縮放後選單顯示「自訂期間」，出現「重設範圍」，按了回到上次選的期間
  const rangeSelect = document.getElementById('lb-trend-range');
  const resetButton = document.getElementById('lb-trend-zreset');
  const chartBox = document.getElementById('lb-trend-chart');
  const rangeLabel = document.getElementById('lb-trend-date-range');
  const daySummary = document.getElementById('lb-trend-selection');
  const dayReading = daySummary?.querySelector('.lb-trend-reading');
  const dayArticles = daySummary?.querySelector('a');
  let lastRange = rangeSelect instanceof HTMLSelectElement ? rangeSelect.value : '1y';
  let zoom: [Date, Date] | null = null;
  let chartWindow: ChartWindow | null = null;
  let selectedDay: string | null = null;
  let selectedKind: ArticleKind | null = null;
  let revealDay = false;
  let lastZoom = 0;   // 剛放大完的那一下不要當成「點一下查那天」
  let cancelDrag: (() => void) | undefined;
  const setZoom = (next: [Date, Date] | null) => {
    zoom = next;
    if (rangeSelect instanceof HTMLSelectElement) rangeSelect.value = next ? 'custom' : lastRange;
    if (resetButton) resetButton.hidden = !next;
    dash.draw('trend-chart');
  };
  if (rangeSelect instanceof HTMLSelectElement) rangeSelect.addEventListener('change', () => {
    if (rangeSelect.value === 'custom') return;
    lastRange = rangeSelect.value;
    setZoom(null);
  });
  resetButton?.addEventListener('click', () => {
    setZoom(null);
    if (rangeSelect instanceof HTMLSelectElement) rangeSelect.focus();   // 按鈕按完會藏起來，焦點交給期間選單
  });
  if (chartBox) {
    chartBox.addEventListener('pointerdown', () => { lastZoom = 0; });
    registerChartTouch(chartBox, () => chartWindow, (start, end) => setZoom([new Date(start), new Date(end)]), () => { lastZoom = Date.now(); });
  }
  const showDay = (row: TrendRow | undefined) => {
    if (!daySummary || !dayReading || !dayArticles) return;
    daySummary.hidden = !row;
    dayArticles.hidden = !row || (row.l5 == null && row.c5 == null);
    if (!row) return;
    const count = (value: number | null) => value == null ? '—' : value + ' 篇';
    const reading = make('p', 'lb-cap');
    reading.append(make('b', '', dateW(row.date)),
      make('span', '', '畢業／虧損文 ' + count(row.l5)), make('span', '', '創作文 ' + count(row.c5)));
    const context = make('p', 'lb-cap lb-trend-day-context');
    context.append(make('span', '', '加權收盤 ' + num(row.taiex, 2)),
      make('span', '', '距 60 日高點 ' + pct(row.dd)));
    if (row.c5 != null) context.append(make('span', '', '創作文平常範圍 ' +
      (row.low != null && row.p90 != null ? row.low + '–' + row.p90 + ' 篇' : '資料未滿一年')));
    dayReading.replaceChildren(reading, context);
    if (!dayArticles.hidden) {
      const kind = selectedKind ?? (row.c5 ? 'creative' : 'loss');
      dayArticles.href = chartLinkUrl(pageUrl('index'), { key: 'chart', day: row.date, market: 'TAIEX',
        range: null, strip: null, articles: kind });
    }
  };

  dash.draw('trend-now', (el) => {
    const d = dash.data('daily');
    if (d.status !== 'ok') { failed(el, '篇數資料載入失敗。'); return; }
    const rows = derive(d.data);
    const last = rows[rows.length - 1], prev = rows[rows.length - 6];
    el.classList.remove('dash-skeleton');
    el.replaceChildren();
    // 每格：標題、數字（篇數旁是多不多的標籤，跟首頁溫度旁的等級一樣）、幾行說明。加權只當對照，數字小一級
    const cell = (title: string, value: string, unit: string, chip: { text: string; high: boolean } | null,
      lines: (string | Node)[], ref = false) => {
      const box = make('div', ref ? 'lb-trend-cell lb-trend-cell--ref' : 'lb-trend-cell');
      const big = make('p', 'lb-trend-num');
      const figure = make('span', 'lb-trend-figure');
      figure.append(make('b', '', value), make('small', '', unit));
      big.append(figure);
      if (chip) {
        const tag = make('span', 'lb-chip lb-level', chip.text);
        if (chip.high) tag.dataset.tone = 'bottom';   // 達到雙重確認那一項的條件：跟首頁一樣用藍色
        big.append(tag);
      }
      const text = make('div', 'lb-trend-lines');   // 手機上放在數字右邊
      lines.forEach((line) => text.append(typeof line === 'string' ? make('p', '', line) : line));
      box.append(make('h3', '', title), big, text);
      el.append(box);
    };
    const year = rows.slice(-PAST);
    // 數字和單位、括號裡的說明不拆行：窄欄時在詞與詞之間換行
    const nobr = (text: string) => make('span', 'lb-nobr', text);
    const line = (...parts: (string | Node)[]) => { const p = make('p'); p.append(...parts); return p; };

    // 畢業文：過去一年大多是 0 篇，所以 0 篇就是平常；LOSS_LINE 是雙重確認的畢業文門檻
    const l5 = last.l5 ?? 0;
    const zeroDays = year.filter((r) => r.l5 === 0).length;
    const lossDays = year.filter((r) => (r.l5 ?? 0) >= LOSS_LINE).length;
    cell('畢業／虧損文', String(last.l5 ?? '—'), '篇', last.l5 == null ? null
      : { text: l5 >= LOSS_LINE ? '達 ' + LOSS_LINE + ' 篇' : l5 > 0 ? '未達 ' + LOSS_LINE + ' 篇' : '平常', high: l5 >= LOSS_LINE }, [
      ...(prev?.l5 != null ? ['前 5 個交易日 ' + prev.l5 + ' 篇'] : []),
      line('過去一年：', nobr(zeroDays + ' 天 0 篇'), '、', nobr(lossDays + ' 天達 ' + LOSS_LINE + ' 篇')),
      postsLink('loss', '看這幾天的畢業文'),
    ]);

    // 創作文：跟平常範圍（過去一年中間八成）比，再給過去一年最多的那次當尺度
    const c5 = last.c5 ?? 0;
    const band = last.low != null && last.p90 != null ? [last.low, last.p90] as const : null;
    const top = year.reduce((best, r) => (r.c5 ?? 0) > (best.c5 ?? 0) ? r : best, year[0]);
    cell('創作文', String(last.c5 ?? '—'), '篇', !band || last.c5 == null ? null
      : { text: c5 > band[1] ? '比平常多' : c5 >= band[0] ? '平常' : '比平常少', high: c5 > band[1] }, [
      ...(prev?.c5 != null ? ['前 5 個交易日 ' + prev.c5 + ' 篇'] : []),
      ...(band ? [line('平常 ', nobr(band[0] + '–' + band[1] + ' 篇'), nobr('（過去一年中間八成）'))] : []),
      ...(top?.c5 ? [line('過去一年最多 ', nobr(top.c5 + ' 篇（' + md(top.date) + '）'))] : []),
      postsLink('creative', '看這幾天的創作文'),
    ]);

    // 加權：距前 60 個交易日最高收盤
    const ddLine = make('p');
    ddLine.append('距 60 日高點 ', make('b', last.dd < 0 ? 'lb-down' : '', pct(last.dd)));
    cell('加權指數', num(last.taiex), '點', null, [shortDay(last.date) + '收盤', ddLine], true);
  });

  dash.draw('trend-chart', (el) => {
    const d = dash.data('daily'), e = dash.data('events');
    cancelDrag?.();
    chartWindow = null;
    if (d.status !== 'ok') { failed(el, '篇數資料載入失敗。'); return; }
    const d3 = charts();
    const all = derive(d.data);
    const end = all[all.length - 1].t;
    const back = lastRange === '6m' ? d3.utcMonth.offset(end, -6) : lastRange === '3y' ? d3.utcYear.offset(end, -3) : lastRange === 'all' ? null : d3.utcYear.offset(end, -1);
    const span = zoom;
    const rows = span ? all.filter((r) => r.t >= span[0] && r.t <= span[1]) : back ? all.filter((r) => r.t >= back) : all;
    el.classList.remove('dash-skeleton');
    el.replaceChildren();
    if (rows.length < 2) {
      el.removeAttribute('tabindex');
      el.onkeydown = null;
      if (rangeLabel) rangeLabel.textContent = '';
      showDay(undefined);
      failed(el, '這段期間沒有資料，請按「重設範圍」。');
      return;
    }
    const rangeText = slash(rows[0].date) + ' – ' + slash(rows[rows.length - 1].date);
    if (rangeLabel && rangeLabel.textContent !== rangeText) rangeLabel.textContent = rangeText;

    const W = Math.max(280, el.clientWidth), narrow = W < 560;
    const priceH = narrow ? 84 : 116, lossH = narrow ? 102 : 122, creH = narrow ? 134 : 166, gap = 34;
    const room = 26;   // 畢業文、創作文軌道頂端留給標籤：最高點的標籤放在點上方，不撞到軌道標題
    const pTop = 22, pBot = pTop + priceH, lTop = pBot + gap, lBot = lTop + lossH, cTop = lBot + gap, cBot = cTop + creH;
    const H = cBot + 26;
    const svg = d3.select(el).append('svg').attr('viewBox', `0 0 ${W} ${H}`).attr('role', 'img')
      .attr('aria-label', '加權指數（灰色區塊是大跌段）、畢業／虧損文與創作文近 5 個交易日篇數的走勢，創作文附平常範圍');

    // 刻度
    const [lo, hi] = d3.extent(rows, (r) => r.taiex);
    if (lo == null || hi == null) return;
    const yP = d3.scaleLog().domain([lo * 0.97, hi * 1.03]).range([pBot, pTop]);
    // 對數刻度太多時，先留 1、2、5 開頭的整數（10,000、20,000、50,000），不夠再隔一個留一個
    let pTicks = yP.ticks(4).filter((v) => v >= lo * 0.97 && v <= hi * 1.03);
    if (pTicks.length > 4) {
      const round = pTicks.filter((v) => [1, 2, 5].includes(Math.round(v / 10 ** Math.floor(Math.log10(v)))));
      pTicks = round.length >= 2 ? round : pTicks;
    }
    while (pTicks.length > 4) pTicks = pTicks.filter((_, i) => i % 2 === 0);
    const lossMax = Math.max(LOSS_LINE + 1, d3.max(rows, (r) => r.l5) ?? 0);
    const yL = d3.scaleLinear().domain([0, lossMax]).range([lBot, lTop + room]);
    const lTicks = [0, LOSS_LINE, ...(lossMax >= LOSS_LINE * 2 ? [lossMax] : [])];
    const creMax = Math.max(8, d3.max(rows, (r) => Math.max(r.c5 ?? 0, r.p90 ?? 0)) ?? 0);
    const yC = d3.scaleLinear().domain([0, creMax]).nice(4).range([cBot, cTop + room]);
    const cTicks = yC.ticks(4).filter(Number.isInteger);

    const labels = [...pTicks.map((v) => num(v)), ...lTicks.map(String), ...cTicks.map(String)];
    const probe = svg.append('g').selectAll<SVGTextElement, string>('text').data(labels).join('text').text((t) => t);
    const labW = Math.max(...probe.nodes().map((n) => n.getComputedTextLength()));
    probe.remove();
    const m = { l: Math.ceil(labW) + 10, r: narrow ? 34 : 54 };   // 右邊留給最新一天的數值
    const x = d3.scaleUtc().domain([rows[0].t, rows[rows.length - 1].t]).range([m.l, W - m.r]);
    chartWindow = { start: +rows[0].t, end: +rows[rows.length - 1].t, min: +all[0].t, max: +all[all.length - 1].t,
      left: m.l, width: W - m.l - m.r, viewWidth: W };

    const grid = (ticks: number[], y: (v: number) => number, format: (v: number) => string) => {
      svg.append('g').attr('class', 'lb-grid').selectAll('line').data(ticks).join('line')
        .attr('x1', m.l).attr('x2', W - m.r).attr('y1', y).attr('y2', y);
      svg.append('g').selectAll('text').data(ticks).join('text')
        .attr('x', m.l - 6).attr('y', (v) => y(v) + 4).attr('text-anchor', 'end').text(format);
    };
    grid(pTicks, yP, (v) => num(v));
    grid(lTicks, yL, String);
    grid(cTicks, yC, String);
    const track = (y: number, text: string) => {
      const node = svg.append('text').attr('class', 'lb-chart-track').attr('x', m.l).attr('y', y).text(text).node();
      const box = node?.getBBox();
      return box ? { left: box.x - 4, top: box.y - 2, right: box.x + box.width + 6, bottom: box.y + box.height + 2 } : null;
    };
    const priceTitle = track(pTop - 9, '加權指數（點）');
    const lossTitle = track(lTop - 11, '畢業／虧損文（5 日篇數）');
    const creTitle = track(cTop - 11, '創作文（5 日篇數）');

    const year = d3.utcFormat('%Y'), month = d3.utcFormat('%-m月'), day = d3.utcFormat('%m/%d');
    svg.append('g').attr('class', 'lb-axis').attr('transform', `translate(0,${H - 20})`)
      .call(d3.axisBottom<Date>(x).ticks(narrow ? 4 : 8).tickSizeOuter(0)
        .tickFormat((t) => t.getUTCDate() !== 1 ? day(t) : t.getUTCMonth() === 0 ? year(t) : month(t)));

    // 大跌段（跟首頁走勢圖同一份資料）：加權比 60 日高點跌 10% 以上，灰色區塊從高點畫到最低收盤，只畫在指數軌。
    // 文章資料載入失敗時照樣畫圖，只是沒有大跌段
    const first = rows[0].t, lastT = rows[rows.length - 1].t;
    const drops = e.status !== 'ok' ? [] : e.data.filter((r): r is DropEvent => r.signal === 'drop' && parse(r.end) >= first && parse(r.start) <= lastT);
    const dropX0 = (r: DropEvent) => Math.max(m.l, x(parse(r.start))), dropX1 = (r: DropEvent) => Math.min(W - m.r, x(parse(r.end)));
    svg.append('g').attr('aria-hidden', 'true').selectAll('rect').data(drops).join('rect').attr('class', 'lb-drop')
      .attr('x', dropX0).attr('width', (r) => Math.max(1, dropX1(r) - dropX0(r))).attr('y', pTop).attr('height', priceH);

    // 加權指數
    svg.append('path').datum(rows).attr('fill', 'none').attr('stroke-width', 1.4).style('stroke', 'var(--ink-2)')
      .attr('d', d3.line<TrendRow>().x((r) => x(r.t)).y((r) => yP(r.taiex)));

    // 畢業文：篇數是整數，畫成階梯
    const hasLoss = (r: TrendRow) => r.l5 != null;
    svg.append('path').datum(rows).style('fill', 'var(--wash-blue)')
      .attr('d', d3.area<TrendRow>().defined(hasLoss).curve(d3.curveStepAfter).x((r) => x(r.t)).y0(yL(0)).y1((r) => yL(r.l5 ?? 0)));
    svg.append('path').datum(rows).attr('fill', 'none').attr('stroke-width', 1.3).style('stroke', 'var(--lamp-blue)')
      .attr('d', d3.line<TrendRow>().defined(hasLoss).curve(d3.curveStepAfter).x((r) => x(r.t)).y((r) => yL(r.l5 ?? 0)));
    svg.append('line').attr('x1', m.l).attr('x2', W - m.r).attr('y1', yL(LOSS_LINE)).attr('y2', yL(LOSS_LINE))
      .style('stroke', 'var(--ink-3)').attr('stroke-dasharray', '4 3');

    // 創作文：灰色帶是平常範圍，超出的部分填淺藍
    const hasBand = (r: TrendRow) => r.low != null && r.p90 != null;
    svg.append('path').datum(rows).attr('class', 'lb-trend-band')
      .attr('d', d3.area<TrendRow>().defined(hasBand).x((r) => x(r.t)).y0((r) => yC(r.low ?? 0)).y1((r) => yC(r.p90 ?? 0)));
    const hasCreative = (r: TrendRow) => r.c5 != null;
    svg.append('path').datum(rows).style('fill', 'var(--wash-blue)')
      .attr('d', d3.area<TrendRow>().defined((r) => hasCreative(r) && hasBand(r)).x((r) => x(r.t))
        .y0((r) => yC(r.p90 ?? 0)).y1((r) => yC(Math.max(r.c5 ?? 0, r.p90 ?? 0))));
    svg.append('path').datum(rows).attr('fill', 'none').attr('stroke-width', 1.4).style('stroke', 'var(--lamp-blue)')
      .attr('d', d3.line<TrendRow>().defined(hasCreative).x((r) => x(r.t)).y((r) => yC(r.c5 ?? 0)));

    // 自動標點：畫面內創作文的高峰（高出平常範圍、彼此相隔夠遠，手機 2 個、電腦 4 個）、
    // 畢業文達門檻的每一波（標篇數最多的那天）。標籤放不下就略過，不蓋到線、標題和其他標籤。
    // 畫面包含最新一天時，三條線的尾端畫空心圈，右邊留白寫最新的數值
    const latest = rows[rows.length - 1] === all[all.length - 1];
    const withYear = +rows[rows.length - 1].t - +rows[0].t > 400 * 86400000;
    const inner = (i: number) => i > 0 && i < rows.length - 1;   // 頭尾可能是被切掉的半段，不算高峰
    const peakIdx: number[] = [];
    const apart = Math.max(5, Math.min(APART, Math.round(rows.length / 12)));   // 放大後高峰可以靠近一點（最少 5 個交易日）
    rows.flatMap((r, i) => r.c5 != null && inner(i) && r.c5 >= (rows[i - 1].c5 ?? 0) && r.c5 >= (rows[i + 1].c5 ?? 0)
      && (r.p90 != null ? r.c5 > r.p90 : r.c5 >= CREATIVE_FLOOR) ? [i] : [])
      .sort((a, b) => (rows[b].c5 ?? 0) - (rows[a].c5 ?? 0) || b - a)
      .forEach((i) => { if (peakIdx.length < (narrow ? 2 : 4) && peakIdx.every((j) => Math.abs(i - j) > apart)) peakIdx.push(i); });
    const waves: { last: number; peak: number }[] = [];
    rows.forEach((r, i) => {
      if (r.l5 == null || r.l5 < LOSS_LINE) return;
      const wave = waves[waves.length - 1];
      if (wave && i - wave.last <= APART) { wave.last = i; if (r.l5 > (rows[wave.peak].l5 ?? 0)) wave.peak = i; }
      else waves.push({ last: i, peak: i });
    });
    const waveIdx = waves.map((w) => w.peak).filter(inner);   // 最多的那天在畫面頭尾：那一波被切到，不標
    const lastRow = rows[rows.length - 1];
    const stepLine = rows.flatMap((r, i) => r.l5 == null ? [] : [{ x: x(r.t), y: yL(r.l5) }, ...(rows[i + 1] ? [{ x: x(rows[i + 1].t), y: yL(r.l5) }] : [])]);
    const creLine = rows.flatMap((r) => r.c5 == null ? [] : [{ x: x(r.t), y: yC(r.c5) }]);
    const markGroup = svg.append('g').attr('aria-hidden', 'true');
    const ends = !latest ? [] : [
      ...(lastRow.c5 == null ? [] : [{ y: yC(lastRow.c5), text: lastRow.c5 + '篇' }]),
      ...(lastRow.l5 == null ? [] : [{ y: yL(lastRow.l5), text: lastRow.l5 + '篇' }]),
      ...(narrow ? [] : [{ y: yP(lastRow.taiex), text: num(lastRow.taiex) }]),   // 手機右邊放不下指數
    ].map((end) => ({ ...end, x: x(lastRow.t), radius: 4 }));
    ([[peakIdx, (r: TrendRow) => r.c5, yC, lBot + 6, cBot + 2, creLine, creTitle],
      [waveIdx, (r: TrendRow) => r.l5, yL, pBot + 6, lBot + 2, stepLine, lossTitle]] as const).forEach(([idx, value, y, top, bottom, line, title]) => {
      const points = idx.map((i) => ({ x: x(rows[i].t), y: y(value(rows[i]) ?? 0), radius: 4 }));
      // 放不下全部時，篇數多的先標，一樣多就先標近的
      const rank = [...idx].sort((a, b) => (value(rows[b]) ?? 0) - (value(rows[a]) ?? 0) || b - a);
      const placed = drawChartLabels(svg, idx.map((i, k) => ({ x: points[k].x, y: points[k].y, day: i, priority: rank.indexOf(i), manual: false,
        text: shortDate(rows[i].date, withYear) + ' ' + (value(rows[i]) ?? 0) + '篇' })), [...points, ...ends],
      { left: m.l, top, right: W - m.r, bottom }, line, title ? [title] : []);
      // 只替放得下標籤的高峰畫點，免得圖上有點沒字
      placed.forEach((label) => markGroup.append('circle').attr('class', 'lb-trend-mark').attr('cx', label.x).attr('cy', label.y).attr('r', 3.5));
    });
    ends.forEach((end) => {
      markGroup.append('circle').attr('class', 'lb-trend-mark lb-trend-mark--now').attr('cx', end.x).attr('cy', end.y).attr('r', 3.5);
      markGroup.append('text').attr('class', 'lb-chart-label').attr('data-manual', '').attr('x', W - m.r + 7).attr('y', end.y + 4).text(end.text);
    });
    // 大跌段的最低點：小圓點，下方標這段的跌幅（放不下改標上方，再不行標在這段的中間）；跌得深的先標
    const dayOf = new Map(rows.map((r, i) => [r.date, i]));
    const lows = drops.flatMap((r) => {
      const i = dayOf.get(r.end);
      if (i == null) return [];
      const mid = rows[Math.round(((dayOf.get(r.start) ?? 0) + i) / 2)];
      return [{ depth: r.depth, day: i, x: x(rows[i].t), y: yP(rows[i].taiex), radius: 4, alternates: [{ x: x(mid.t), y: yP(mid.taiex) }] }];
    });
    lows.forEach((low) => markGroup.append('circle').attr('class', 'lb-drop-low').attr('cx', low.x).attr('cy', low.y).attr('r', 2.5));
    const dropRank = [...lows].sort((a, b) => a.depth - b.depth || b.day - a.day);
    drawChartLabels(svg, lows.map((low) => ({ x: low.x, y: low.y, day: low.day, text: low.depth.toFixed(1) + '%',
      priority: dropRank.indexOf(low), manual: false, offsets: DROP_OFFSETS, alternates: low.alternates })),
    [...lows, ...ends], { left: m.l, top: 4, right: W - m.r, bottom: pBot + 10 }, rows.map((r) => ({ x: x(r.t), y: yP(r.taiex) })),
    [priceTitle, lossTitle].filter((box) => box != null));

    // 查某一天
    const tip = make('div', 'lb-tip');
    tip.hidden = true;
    tip.setAttribute('aria-hidden', 'true');
    el.append(tip);
    const rule = svg.append('line').attr('y1', pTop - 4).attr('y2', H - 20).style('stroke', 'var(--cds-chart-reference)').attr('opacity', 0);
    // 游標那天在三條線上的點
    const dots = ([['taiex', yP], ['l5', yL], ['c5', yC]] as const).map(([key, y]) => ({ key, y,
      dot: svg.append('circle').attr('class', 'lb-trend-dot').attr('r', 3.5).attr('opacity', 0) }));
    const bis = d3.bisector((r: TrendRow) => r.t).center;
    const slotAt = (px: number) => bis(rows, x.invert(px));
    let activeSlot = rows.findIndex((r) => r.date === selectedDay);
    let hoverSlot = -1;
    const mark = (r: TrendRow | undefined, selected = false) => {
      const cx = r ? x(r.t) : 0;
      rule.attr('x1', cx).attr('x2', cx).attr('opacity', r ? 1 : 0).classed('lb-pick', selected);
      dots.forEach(({ key, y, dot }) => {
        const value = r?.[key];
        dot.attr('opacity', value == null ? 0 : 1).attr('cx', cx).attr('cy', value == null ? 0 : y(value));
      });
    };
    const hide = () => {
      hoverSlot = -1;
      tip.hidden = true;
      mark(rows[activeSlot], true);
    };
    const select = (slot: number, kind: ArticleKind | null = null) => {
      activeSlot = slot;
      selectedDay = rows[slot].date;
      selectedKind = kind;
      hide();
      showDay(rows[slot]);
    };
    const show = (px: number) => {
      const slot = slotAt(px);
      if (slot === hoverSlot) return;
      hoverSlot = slot;
      const r = rows[slot];
      mark(r);
      const count = (n: number | null) => n == null ? '—' : n + ' 篇';
      tip.replaceChildren(make('b', '', dateW(r.date)), make('div', '', '畢業／虧損文 ' + count(r.l5)),
        make('div', '', '創作文 ' + count(r.c5)));
      tip.hidden = false;
      const k = el.clientWidth / W;
      placeTipBeside(tip, x(r.t) * k, x(r.t) * k, el.clientWidth);
      tip.style.top = '8px';
    };
    el.tabIndex = 0;
    el.onkeydown = (event) => {
      if (event.key === 'Enter') {
        event.preventDefault();
        if (activeSlot < 0) select(rows.length - 1);
        if (dayArticles && !dayArticles.hidden) dayArticles.click();
        return;
      }
      if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return;
      event.preventDefault();
      const offset = event.key === 'ArrowLeft' ? -1 : 1;
      select(activeSlot < 0 ? rows.length - 1 : Math.max(0, Math.min(rows.length - 1, activeSlot + offset)));
    };
    hide();
    showDay(rows[activeSlot]);
    if (revealDay) {
      revealDay = false;
      el.focus({ preventScroll: true });
      el.scrollIntoView({ block: 'center' });
    }
    // 電腦：按住滑鼠左右拖曳放大（手機的雙指縮放在 chart-touch.ts）
    const selection = svg.append('rect').attr('y', pTop - 4).attr('height', H - 20 - (pTop - 4)).attr('width', 0)
      .style('fill', 'var(--cds-chart-muted)').style('pointer-events', 'none').attr('opacity', 0.35);
    const node = svg.node();
    // 刻度旁與底部日期軸都能起拖；查那天與提示框仍由繪圖區接收（同首頁走勢圖）
    const interaction = svg.append('g').attr('fill', 'transparent').style('cursor', 'crosshair')
      .on('pointerdown', (evt: PointerEvent) => {
        if (evt.pointerType !== 'mouse' || evt.button !== 0 || !node) return;
        evt.preventDefault();
        cancelDrag?.();
        const plotX = (event: PointerEvent) => Math.max(m.l, Math.min(W - m.r, d3.pointer(event, node)[0]));
        const startX = plotX(evt), { pointerId } = evt;
        const drag = new AbortController();
        const finish = (next: [Date, Date] | null = null) => {
          drag.abort();
          cancelDrag = undefined;
          selection.attr('width', 0);
          if (next) setZoom(next);
        };
        cancelDrag = () => finish();
        hide();
        let endX = startX;   // 灰框目前的另一端
        const release = (px: number) => {
          if (Math.abs(px - startX) <= 8) { finish(); return; }   // 沒拖動：當成點一下
          lastZoom = Date.now();
          const a = bis(rows, x.invert(Math.min(px, startX))), b = bis(rows, x.invert(Math.max(px, startX)));
          finish(a < b ? [rows[a].t, rows[b].t] : null);
        };
        const options = { capture: true, signal: drag.signal };
        window.addEventListener('pointermove', (event) => {
          if (event.pointerId !== pointerId) return;
          // 已經沒按著，pointerup 卻還沒到：當成在灰框的位置放開。Mac 用觸控板按壓拖動時，Chrome 放開前有時會先送來這種移動
          if (!(event.buttons & 1)) { release(endX); return; }
          endX = plotX(event);
          selection.attr('x', Math.min(endX, startX)).attr('width', Math.abs(endX - startX));
        }, options);
        window.addEventListener('pointerup', (event) => {
          if (event.pointerId === pointerId) release(plotX(event));
        }, options);
        window.addEventListener('pointercancel', (event) => { if (event.pointerId === pointerId) finish(); }, options);
        window.addEventListener('blur', () => finish(), { signal: drag.signal });
      });
    interaction.append('rect').attr('width', W).attr('height', H);
    interaction.append('rect').attr('x', m.l).attr('width', W - m.l - m.r).attr('height', H - 20)
      .on('pointermove', (evt: PointerEvent) => { if (evt.pointerType !== 'touch' && !cancelDrag) show(d3.pointer(evt)[0]); })
      .on('click', (evt: MouseEvent) => {
        if (Date.now() - lastZoom < 400) return;
        const [px, py] = d3.pointer(evt);
        select(slotAt(px), py >= cTop - 15 ? 'creative' : py >= lTop - 15 ? 'loss' : null);
      })
      .on('pointerleave', (evt: PointerEvent) => { if (evt.pointerType !== 'touch' && !cancelDrag) hide(); });
  });

  dash.draw('trend-waves', (el) => {
    const d = dash.data('daily');
    if (d.status !== 'ok') { failed(el, '篇數資料載入失敗。'); return; }
    const rows = derive(d.data);
    const last = rows[rows.length - 1];
    el.classList.remove('dash-skeleton');
    el.replaceChildren();
    const wrap = make('div', 'lb-trend-waves');
    const list = (title: string, now: number, past: TrendRow[], kind: ArticleKind, value: (r: TrendRow) => number) => {
      const box = make('div', 'lb-trend-list');
      const ul = make('ul', 'lb-trend-bars');
      const max = Math.max(now, ...past.map(value), 1);
      const item = (row: TrendRow, v: number, current: boolean) => {
        const li = make('li', current ? 'is-now' : '');
        const name = make('span', 'lb-trend-bar-label');
        if (current) name.append('現在（' + md(row.date) + '）');
        else {
          const date = make('button', 'lb-trend-wave-date', slash(row.date));
          date.type = 'button';
          date.setAttribute('aria-label', '在篇數走勢查看 ' + slash(row.date));
          date.onclick = () => {
            selectedDay = row.date;
            selectedKind = kind;
            revealDay = true;
            if (chartWindow && +row.t >= chartWindow.start && +row.t <= chartWindow.end) dash.draw('trend-chart');
            else {
              const position = rows.indexOf(row);
              setZoom([rows[Math.max(0, position - 15)].t, rows[Math.min(rows.length - 1, position + 15)].t]);
            }
            dash.openSection?.('lb-trend');
          };
          name.append(date);
        }
        name.append(make('small', '', '加權距高點 ' + pct(row.dd)));
        const bar = make('span', 'lb-trend-bar');
        const fill = make('i');
        fill.style.width = (v / max * 100).toFixed(1) + '%';
        bar.append(fill);
        li.append(name, bar, make('b', '', String(v)));
        ul.append(li);
      };
      item(last, now, true);
      past.forEach((r) => item(r, value(r), false));
      box.append(make('h3', '', title), ul);
      wrap.append(box);
    };
    const peaks = creativePeaks(rows), waves = lossWaves(rows);
    list('創作文：5 日篇數最多的 ' + peaks.length + ' 次', last.c5 ?? 0, peaks, 'creative', (r) => r.c5 ?? 0);
    list('畢業／虧損文：5 日達 ' + LOSS_LINE + ' 篇的 ' + waves.length + ' 波', last.l5 ?? 0, waves, 'loss', (r) => r.l5 ?? 0);
    el.append(wrap);
  });
}
