// 網站分成五頁（2026/11/29 起分頁，2026/12/3 加了 PTT 趨勢）：今天（首頁）、回測、PTT 趨勢、PTT 文章、方法與來源。
// 每頁的網址都取自頁首導覽的連結，所以 GitHub Pages、本機預覽，以及所有區段排在同一頁的 claude.ai 私人版都用同一套程式。
export const pageIds = ['index', 'backtest', 'trend', 'posts', 'method'] as const;
export type PageId = typeof pageIds[number];

// 區段在哪一頁；沒列出的都在首頁。scripts/build_site.py 的 LEGACY_SECTIONS 用同一份對照，把舊的單頁連結導到新頁面。
const sectionPages: Partial<Record<string, PageId>> = {
  'lb-levels-sec': 'backtest', 'lb-bottom': 'backtest', 'lb-nsf': 'backtest', 'lb-top': 'backtest', 'lb-warn': 'backtest', 'lb-events': 'backtest',
  'lb-posts': 'posts', 'lb-notes': 'method',
};

export function pageUrl(page: PageId): URL {
  const link = document.querySelector<HTMLAnchorElement>(`.lb-nav a[data-page="${page}"]`);
  return new URL(link ? link.href : location.href);
}

// 區段在這一頁就沿用目前的網址（保留其他參數），在別頁就換成那一頁的網址。
export function sectionBase(id: string): URL {
  return document.getElementById(id) ? new URL(location.href) : pageUrl(sectionPages[id] ?? 'index');
}

export function sectionHref(id: string): string {
  if (document.getElementById(id)) return '#' + id;
  const url = pageUrl(sectionPages[id] ?? 'index');
  url.hash = id;
  return url.href;
}

export function registerTodayLayout() {
  const today = document.getElementById('lb-today');
  const links = today?.querySelector('.lb-reading-links');
  const lampBacktest = today?.querySelector('[data-lamp-backtest]');
  const notice = links?.querySelector('[data-report-notice]');
  const linksHome = links?.parentElement;
  const lampHome = lampBacktest?.parentElement;
  const chart = document.getElementById('lb-thermo');
  const matrix = document.getElementById('lb-lamps');
  if (!links || !lampBacktest || !notice || !linksHome || !lampHome || !chart || !matrix) return;

  // 跟首頁單欄的 CSS 斷點一致。移動原本的節點，讓鍵盤焦點順序也跟著畫面。
  const singleColumn = matchMedia('(max-width: 960px)');
  const place = (narrow: boolean) => {
    const focused = document.activeElement;
    if (narrow) {
      lampHome.append(notice);
      chart.after(links);
      matrix.append(lampBacktest);
    } else {
      links.append(notice);
      linksHome.append(links);
      lampHome.append(lampBacktest);
    }
    if (focused instanceof HTMLElement && document.activeElement !== focused) focused.focus({ preventScroll: true });
  };
  if (singleColumn.matches) place(true);
  singleColumn.addEventListener('change', (event) => place(event.matches));
}
