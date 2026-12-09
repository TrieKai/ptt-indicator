"""台指 VIX 與小台散戶多空比能不能當新的燈號（2026/12/7）。只是研究，不影響網站分數。

起因：有讀者覺得評估的要素太少。網站已經有美國 VIX 與臺指選擇權 P/C 比，這裡測兩個台灣市場常用、網站還沒有的：
  台指 VIX         期交所的臺指選擇權波動率指數（TAIWAN VIX），台灣版的恐慌指數
  小台散戶多空比   小型臺指期貨的散戶（全市場扣掉三大法人）淨多單 ÷ 全市場未平倉，常被當成反向指標

用法: python3 -I scripts/twvix_retail_research.py data [指令]
  fetch   抓資料到 logs/twvix_retail/（已抓過的月份略過；FinMind 約 190 個請求，免 token 每小時上限 300 個）
  test    （預設）算兩項數值、核對台指 VIX、用儀表板同一套程式回測

資料（都不進 repo，要重跑先 fetch）：
  txo/YYYY-MM.csv.gz    FinMind TaiwanOptionDaily（TXO）：一般交易時段、月契約的每日結算價
  mtx_oi.csv            FinMind TaiwanFuturesDaily（MTX）：一般交易時段的未平倉，全部契約（不含價差）與只算月契約
  mtx_inst.csv          FinMind TaiwanFuturesInstitutionalInvestors（MTX）：自營商、投信、外資的多空未平倉（2018/6/5 起才有）
  twvix_official.csv    期交所「前 3 個月每日收盤之臺指選擇權波動率指數」（期交所只公布最近幾個月，更早的要另外申請）

台指 VIX：期交所只免費公布最近幾個月，所以照期交所的編製方法（CBOE VIX 公式；近月與次近月的月契約，近月剩 2 個交易日就換月；
  插補到 30 天）用每天的結算價自己算。期交所用盤中買賣報價的中價，這裡用結算價，所以只是近似值，先跟期交所公布的那幾個月核對。
小台散戶多空比 = −（三大法人小台多單未平倉 − 空單未平倉）÷ 小台全市場未平倉（不含價差單，含週契約）。
  法人資料 2018/6/5 起才有，門檻要過去 250 個交易日，所以 2019/6 起才能亮燈。微台（2024/7 上市）沒算進來。

== 判定標準（2026/12/7 看結果之前寫好，之後不改）==
候選燈號跟網站的美國 VIX、P/C 比同一套規則：數值跟過去 250 個交易日比，≥ 第 95 百分位或 ≤ 第 5 百分位亮燈，隔天收盤進場，
熄燈後再亮、而且距上一個事件滿 10 個交易日才算新事件；回測、超額、跌深配對、p 值都直接用 build_dashboard_data.py 的 summarize。
  twvix_high    台指 VIX 偏高（≥95）              落底：預期之後比較好
  twvix_low     台指 VIX 偏低（≤5）               過熱：預期之後比較差
  retail_short  散戶多空比偏低（≤5，散戶很空）    落底：反向指標，預期之後比較好
  retail_long   散戶多空比偏高（≥95，散戶很多）   偏空：反向指標，預期之後比較差
每個候選要下面 5 項都過，才算有用：
  A. 加權後 20 日有報酬的事件 ≥ 10 次
  B. 加權 20 日超額（同年度、前 5 日漲跌最接近的 10 天）方向對，而且同年度隨機對照 p20 < 0.05；
     一次測 4 個，p20 < 0.0125 才算明確，0.0125–0.05 算勉強
  C. 加權 20 日跌深配對方向也對（不是只因為跌深才反彈）
  D. 櫃買 20 日超額方向對（不要求顯著）
  E. 事件依時間分成前後兩半，兩半的加權 20 日超額方向都對
另外列出、不當通過條件：跟現有同一側燈號在前後 5 個交易日內一起亮的比例；落底的候選加進落底分數（變成 8 個燈）後，
落底分數 ≥3、≥4 有沒有變好。
台指 VIX 近似值要先過核對：跟期交所公布的每日收盤相關係數 ≥ 0.95 才拿來回測，不到就只報告核對結果。

== 結論（2026/12/8，資料到 2026/12/7）：4 個都沒過，網站不採用 ==
核對：近似值跟期交所公布的 65 天（2026/9/1–12/7）相關係數 0.967，平均差 +0.39。只有 2026/11/24 差很多：那天加權大漲 9%，
  期交所公布 26.18（前後兩天都在 55 以上），近似值 47.6，應該是期交所當天的報價不完整；不算那天的話相關 0.9998、每天差不到 1 點。
  更早的官方數字拿不到，2015–2026/8 的近似值沒辦法逐日核對。
  台指 VIX 偏高   41 次，加權 20 日超額 +0.58%（p=0.24），跌深配對 −0.07%，前半段（2015–2022/8）超額是負的。
                  37% 在距 60 日高點 5% 以內亮燈（2024/3–7、2026/4–6 大漲時波動也大），不全是恐慌；
                  83% 在前後 5 個交易日內有現有的落底燈號也亮。跟美國 VIX 的水準相關 0.60、每日變化相關 0.15（2015 年起）；
                  同一套回測裡美國 VIX 恐慌仍比較好（+2.24%，p=0.028）。
  台指 VIX 偏低   48 次，加權 20 日超額 +0.54%，方向相反。
  散戶很空        30 次，加權 20 日超額 −0.47%，跌深配對 −0.77%；70% 在距 60 日高點 5% 以內亮燈（散戶在漲勢中放空）。
                  60 日報酬比同年度隨機日子好（p=0.043；換門檻在 0.04–0.07），但不是事先訂的 20 日，只當觀察。
  散戶很多        35 次，加權 20 日超額 +0.71%，方向相反（例如 2020/3/18 散戶在低點附近加碼多單）。
加進落底分數也沒有明顯變好：加台指 VIX 偏高後 ≥3、≥4 的加權 20 日超額是 −0.66%、+0.83%，加散戶很空後是 −0.17%、+1.16%
（原本 7 個燈是 −0.56%、+1.20%），p 值都在 0.29 以上。門檻換成第 90、97.5 百分位，加權 20 日超額的 p 值都在 0.11 以上，結論不變。

== 較早測過的指標與現有落底燈號，用同樣五項再看一次（2026/12/8，不是事先訂的；網站方法頁「測過、沒有採用的指標」的數字）==
build_dashboard_data.py 一直有算、但沒放進分數的 EXTRA 燈號（外資、違約的未正規化版本只是算法比較，略過）：
  P/C 未平倉比偏高  64 次，+1.57%（p=0.024），跌深配對 +1.84%，五項都過，比網站用的成交量比（+0.58%）好；
                    但一次看了 10 個市場指標（上面 4 個加這裡 6 個），一個 p 值低於 0.05 不意外，看過結果才換燈會偏樂觀，網站沒有換。
  P/C 未平倉比偏低  55 次，−0.38%（p=0.32）。      台幣 5 日急貶  54 次，−0.41%，方向相反。
  台幣 5 日急升     51 次，−0.74%（p=0.078），只差 B。
  外資淨多單佔比    20 次，+1.91%，方向相反。      外資 5 日大增多單  39 次，+1.22%，方向相反。
現有 7 個落底燈號只有美國 VIX 恐慌五項都過；這裡的 p 值每次重抽，跟網站的 summary.json 差一點（例如美國 VIX 0.025 對 0.028）。
"""
import sys, os, re, csv, gzip, json, time, math, random, calendar, contextlib, io, collections, statistics as st, datetime as dt
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
D = sys.argv[1]; CMD = sys.argv[2] if len(sys.argv) > 2 else "test"
OUT = os.path.join(HERE, "..", "logs", "twvix_retail")
FIRST_MONTH = (2013, 1)                     # 跟 build_dashboard_data.py 的交易日一樣從 2013/1 起：2015/1 起的門檻要過去 250 個交易日
UA = {"User-Agent": "Mozilla/5.0"}

# ---------- 抓資料 ----------
FM = "https://api.finmindtrade.com/api/v4/data"
def finmind(dataset, data_id, a, b):
    url = f"{FM}?dataset={dataset}&data_id={data_id}&start_date={a}&end_date={b}"
    for attempt in range(8):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r:
                j = json.load(r)
            if j.get("status") == 200:
                time.sleep(1)
                return j.get("data") or []
            msg = str(j.get("msg"))
        except Exception as e:
            msg = f"{type(e).__name__}: {e}"
        wait = 600 if "limit" in msg.lower() else 20 * (attempt + 1)   # 到了每小時上限就等 10 分鐘
        print(f"  重試 {attempt + 1} {dataset} {a}：{msg[:120]}，等 {wait} 秒", flush=True)
        time.sleep(wait)
    raise RuntimeError(f"FinMind {dataset} {a}–{b} 抓不到")

def months(until):
    y, m = FIRST_MONTH
    while (y, m) <= (until.year, until.month):
        yield y, m
        m += 1
        if m == 13: y, m = y + 1, 1

def fetch_txo(today):
    os.makedirs(f"{OUT}/txo", exist_ok=True)
    for y, m in months(today):
        path = f"{OUT}/txo/{y}-{m:02d}.csv.gz"
        current = (y, m) == (today.year, today.month)
        if os.path.exists(path) and not current: continue     # 過去的月份抓過就不再抓；這個月每次重抓
        end = min(dt.date(y, m, calendar.monthrange(y, m)[1]), today)
        rows = finmind("TaiwanOptionDaily", "TXO", f"{y}-{m:02d}-01", end.isoformat())
        keep = [[r["date"], r["contract_date"], r["strike_price"], r["call_put"], r["settlement_price"], r["close"], r["volume"], r["open_interest"]]
                for r in rows if r.get("trading_session") == "position" and re.fullmatch(r"\d{6}", str(r["contract_date"]).strip())]
        with gzip.open(path, "wt", newline="") as f:
            w = csv.writer(f); w.writerow(["date", "contract", "strike", "cp", "settle", "close", "volume", "oi"]); w.writerows(keep)
        print(f"TXO {y}-{m:02d}：{len(rows)} 列，留 {len(keep)} 列", flush=True)

def fetch_mtx(today):
    oi = collections.defaultdict(lambda: [0, 0])                # date → [全部契約（不含價差）, 只算月契約]
    for y in range(FIRST_MONTH[0], today.year + 1):
        for r in finmind("TaiwanFuturesDaily", "MTX", f"{y}-01-01", min(dt.date(y, 12, 31), today).isoformat()):
            c = str(r["contract_date"]).strip()
            if r.get("trading_session") != "position" or "/" in c: continue
            oi[r["date"]][0] += r["open_interest"] or 0
            if re.fullmatch(r"\d{6}", c): oi[r["date"]][1] += r["open_interest"] or 0
        print(f"MTX 未平倉 {y}：累計 {len(oi)} 天", flush=True)
    with open(f"{OUT}/mtx_oi.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["date", "oi_all", "oi_monthly"]); w.writerows([d, *v] for d, v in sorted(oi.items()))
    inst = collections.defaultdict(dict)
    for y in range(2018, today.year + 1):
        for r in finmind("TaiwanFuturesInstitutionalInvestors", "MTX", f"{y}-01-01", min(dt.date(y, 12, 31), today).isoformat()):
            inst[r["date"]][r["institutional_investors"]] = (r["long_open_interest_balance_volume"], r["short_open_interest_balance_volume"])
        print(f"MTX 三大法人 {y}：累計 {len(inst)} 天", flush=True)
    who = ["自營商", "投信", "外資"]
    with open(f"{OUT}/mtx_inst.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["date"] + [f"{k}_{s}" for k in ["dealer", "trust", "foreign"] for s in ["long", "short"]])
        for d in sorted(inst):
            if all(k in inst[d] for k in who): w.writerow([d] + [x for k in who for x in inst[d][k]])

def fetch_official():
    req = lambda url: urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60).read()
    page = req("https://www.taifex.com.tw/cht/7/vixDaily3MNew").decode("utf-8", "replace")
    files = sorted(set(re.findall(r"log2data/(\d{6})new\.txt", page)))
    rows = {}
    for name in files:
        t = req(f"https://www.taifex.com.tw/file/taifex/Dailydownload/vix/log2data/{name}new.txt").decode("big5", "replace")
        for line in t.splitlines():
            x = line.split()
            if len(x) >= 3 and re.fullmatch(r"\d{8}", x[0]):
                rows[f"{x[0][:4]}-{x[0][4:6]}-{x[0][6:]}"] = float(x[2])
        time.sleep(2)
    with open(f"{OUT}/twvix_official.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["date", "twvix"]); w.writerows(sorted(rows.items()))
    print(f"期交所台指 VIX：{files[0]}–{files[-1]}，{len(rows)} 天", flush=True)

if CMD == "fetch":
    os.makedirs(OUT, exist_ok=True)
    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=8))).date()
    fetch_official(); fetch_mtx(today); fetch_txo(today)
    sys.exit(0)

# ---------- 台指 VIX 近似值：CBOE VIX 公式，用每日結算價 ----------
R = 0.01                                    # 無風險利率：期交所用的利率不影響結果多少（期間約 1 個月），取 1%
N30, N365 = 30 * 1440, 365 * 1440           # 分鐘
def third_wed(c):
    y, m = int(c[:4]), int(c[4:])
    d = dt.date(y, m, 1)
    d += dt.timedelta(days=(2 - d.weekday()) % 7)
    return d + dt.timedelta(days=14)

def load_txo():
    """date → contract → strike → [call, put] 結算價；contract → 最後一個有資料的交易日（= 到期日）"""
    chains, last = collections.defaultdict(lambda: collections.defaultdict(lambda: collections.defaultdict(lambda: [None, None]))), {}
    files = sorted(f for f in os.listdir(f"{OUT}/txo") if f.endswith(".csv.gz"))
    for name in files:
        with gzip.open(f"{OUT}/txo/{name}", "rt", newline="") as f:
            for r in csv.DictReader(f):
                c = r["contract"]
                if r["date"] > last.get(c, ""): last[c] = r["date"]
                p = float(r["settle"]) if r["settle"] not in ("", "None") else None
                chains[r["date"]][c][float(r["strike"])][0 if r["cp"] == "call" else 1] = p if p and p > 0 else None
    return chains, last

def variance(chain, T):
    """CBOE VIX 公式的單一月份變異數；chain: strike → [call, put]"""
    ks = sorted(chain)
    both = [k for k in ks if chain[k][0] and chain[k][1]]
    if len(ks) < 5 or not both: return None
    ks_ = min(both, key=lambda k: abs(chain[k][0] - chain[k][1]))
    F = ks_ + math.exp(R * T) * (chain[ks_][0] - chain[ks_][1])
    below = [k for k in ks if k <= F]
    if not below: return None
    K0 = max(below)
    q = {}
    for side, seq in [(1, [k for k in reversed(ks) if k < K0]), (0, [k for k in ks if k > K0])]:   # 價外賣權往下、價外買權往上
        zeros = 0
        for k in seq:
            x = chain[k][side]
            if not x:
                zeros += 1
                if zeros >= 2: break            # 連續兩檔沒有價格就停（CBOE：連續兩檔零買價）
                continue
            zeros = 0; q[k] = x
    at = [x for x in chain[K0] if x]
    if not at: return None
    q[K0] = sum(at) / len(at)
    sk = sorted(q)
    if len(sk) < 3: return None
    tot = 0.0
    for j, k in enumerate(sk):
        dk = sk[1] - sk[0] if j == 0 else sk[-1] - sk[-2] if j == len(sk) - 1 else (sk[j + 1] - sk[j - 1]) / 2
        tot += dk / k ** 2 * math.exp(R * T) * q[k]
    return 2 / T * tot - (F / K0 - 1) ** 2 / T

def twvix_series(trading_days):
    chains, last = load_txo()
    tdays = sorted(chains)
    end = tdays[-1]
    pos = {d: j for j, d in enumerate(tdays)}
    expiry = {c: (dt.date.fromisoformat(l) if l < end else third_wed(c)) for c, l in last.items()}
    def left(t, E):                         # t 之後到到期日還有幾個交易日
        if E.isoformat() in pos: return pos[E.isoformat()] - pos[t]
        n, d = len(tdays) - 1 - pos[t], dt.date.fromisoformat(end)
        while d < E:
            d += dt.timedelta(days=1)
            if d.weekday() < 5: n += 1
        return n
    out = {}
    for t in tdays:
        td = dt.date.fromisoformat(t)
        cs = sorted((c for c in chains[t] if expiry[c] >= td), key=lambda c: expiry[c])
        cs = [c for c in cs if left(t, expiry[c]) > 2]      # 近月剩 2 個交易日就換到次近月與第 2 個次近月（期交所的換月規則）
        if len(cs) < 2: continue
        vs = []
        for c in cs[:2]:
            m = (dt.datetime.combine(expiry[c], dt.time(9, 15)) - dt.datetime.combine(td, dt.time(13, 45))).total_seconds() / 60   # 到最後結算（開盤 15 分鐘平均）
            vs.append((m, variance(chains[t][c], m / N365)))
        (m1, v1), (m2, v2) = vs
        if v1 is None or v2 is None or m2 <= m1: continue
        s2 = (m1 / N365 * v1 * (m2 - N30) / (m2 - m1) + m2 / N365 * v2 * (N30 - m1) / (m2 - m1)) * N365 / N30
        if s2 > 0: out[t] = 100 * math.sqrt(s2)
    return out

def corr(a, b):
    ma, mb = st.mean(a), st.mean(b)
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))

# ---------- 小台散戶多空比 ----------
def retail_series():
    oi = {r["date"]: int(r["oi_all"]) for r in csv.DictReader(open(f"{OUT}/mtx_oi.csv"))}
    out = {}
    for r in csv.DictReader(open(f"{OUT}/mtx_inst.csv")):
        d = r["date"]
        if not oi.get(d): continue
        net = sum(int(r[f"{k}_long"]) - int(r[f"{k}_short"]) for k in ["dealer", "trust", "foreign"])
        out[d] = -net / oi[d]
    return out

# ---------- 用儀表板同一套程式回測 ----------
def run_dashboard():
    """執行 build_dashboard_data.py（輸出到 logs/，不動 dashboard/data），回傳它的全域變數"""
    src = os.path.join(HERE, "build_dashboard_data.py")
    g, argv = {"__name__": "__main__", "__file__": src}, sys.argv
    sys.argv = [src, D, f"{OUT}/build"]
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            exec(compile(open(src, encoding="utf-8").read(), src, "exec"), g)
    finally:
        sys.argv = argv
    return g

if CMD != "test": sys.exit(f"不認得的指令：{CMD}")
t0 = time.time()
g = run_dashboard()
days, N, start, PTT_SINCE, GAP = g["days"], g["N"], g["start"], g["PTT_SINCE"], g["GAP"]
flag, val, thr, events, SIDE, NAMES, ENTRY = g["flag"], g["val"], g["thr"], g["events"], g["SIDE"], g["NAMES"], g["ENTRY"]
print(f"儀表板資料重算完成（{time.time() - t0:.0f} 秒），交易日 {days[0]}–{days[-1]}，回測起點 {days[start]}")

t0 = time.time()
tv = twvix_series(days)
print(f"台指 VIX 近似值：{min(tv)}–{max(tv)}，{len(tv)} 天（{time.time() - t0:.0f} 秒）")
off = {r["date"]: float(r["twvix"]) for r in csv.DictReader(open(f"{OUT}/twvix_official.csv"))}
both = sorted(d for d in off if d in tv)
print(f"\n== 核對：近似值 vs 期交所公布的每日收盤（{both[0]}–{both[-1]}，{len(both)} 天）")
a, b = [tv[d] for d in both], [off[d] for d in both]
r_level = corr(a, b)
ch = [j for j in range(1, len(both))]
print(f"  水準相關係數 {r_level:.3f}｜平均差（近似 − 公布）{st.mean(x - y for x, y in zip(a, b)):+.2f}｜最大絕對差 {max(abs(x - y) for x, y in zip(a, b)):.2f}")
print(f"  每日變化相關係數 {corr([a[j] - a[j - 1] for j in ch], [b[j] - b[j - 1] for j in ch]):.3f}")
for d in both[::5]: print(f"    {d}  近似 {tv[d]:6.2f}  公布 {off[d]:6.2f}")
TWVIX_OK = r_level >= 0.95
print(f"  → {'過' if TWVIX_OK else '沒過'}核對門檻（相關係數 ≥ 0.95）")

rs = retail_series()
print(f"\n小台散戶多空比：{min(rs)}–{max(rs)}，{len(rs)} 天；範圍 {min(rs.values())*100:+.1f}% 到 {max(rs.values())*100:+.1f}%")

# ---------- 候選燈號：照網站的 pct_rule 亮燈、照網站的事件規則去重 ----------
CANDS = [("twvix_high", "台指 VIX 偏高", tv, False, "bottom"), ("twvix_low", "台指 VIX 偏低", tv, True, "top"),
         ("retail_short", "小台散戶多空比偏低（散戶很空）", rs, True, "bottom"), ("retail_long", "小台散戶多空比偏高（散戶很多）", rs, False, "warn")]
if not TWVIX_OK: CANDS = CANDS[2:]
def make_events(k, combo=False):
    ev, last, armed = [], -10**9, True
    for i in range(start, N):
        if flag[k][i]:
            if armed and i - last >= GAP: ev.append(i); last = i; armed = False
        elif k not in val or val[k][i] is not None: armed = True
    return [i for i in ev if i >= PTT_SINCE] if combo else ev
for k, name, series, low, side in CANDS:
    flag[k], val[k], thr[k] = [False] * N, [None] * N, [None] * N
    for i in range(N): g["pct_rule"](k, i, series.get(days[i].isoformat()), low)
    events[k] = make_events(k); SIDE[k] = side; NAMES[k] = name; ENTRY[k] = "close1"
    first = next((i for i in range(N) if thr[k][i] is not None), None)
    print(f"{name}：{days[first]} 起有門檻，回測期間亮燈 {sum(flag[k][start:])} 天，事件 {len(events[k])} 次")

def summ(k, ix, subset=None):
    keep = events[k]
    if subset is not None: events[k] = subset
    random.seed(42)
    try: return g["summarize"](k, ix)
    finally: events[k] = keep
fmt = lambda x, u="%": "—" if x is None else f"{x:+.2f}{u}"
def line(s):
    return (f"n={s['n']:>3}（20 日 {s.get('n20', 0):>3}）｜20 日 {fmt(s.get('ret20'))} 超額 {fmt(s.get('excess20'))} 贏 {s.get('beat20')}% p={s.get('p20')}"
            f"｜跌深配對 {fmt(s.get('excess_dd20'))}｜60 日超額 {fmt(s.get('excess60'))} p={s.get('p60')}")

print("\n== 現有燈號（同一套程式，對照用；加權）")
for k in ["vix_high", "pc_high", "vix_low", "pc_low", "fut_short", "combo3", "combo4"]:
    print(f"  {NAMES[k]:<26}{line(next(s for s in g['summary'] if s['signal'] == k and s['index'] == 'TAIEX'))}")

ctw = g["ctw"]
def near_high(i):                           # 加權收盤在 60 日高點（含當天往前 60 個交易日的最高收盤）5% 以內
    return ctw[i] >= 0.95 * max(ctw[max(0, i - 60):i + 1])
def judge(k, side):
    """判定標準 A–E：回傳加權、櫃買、前後兩半的 summarize、有 20 日報酬的事件與判定"""
    good = (lambda x: x is not None and x > 0) if side == "bottom" else (lambda x: x is not None and x < 0)
    tw, tp = summ(k, "TAIEX"), summ(k, "TPEx")
    ev20 = [i for i in events[k] if g["fwd"]("TAIEX", i, 20, "close1") is not None]
    h1, h2 = summ(k, "TAIEX", ev20[:len(ev20) // 2]), summ(k, "TAIEX", ev20[len(ev20) // 2:])
    p = tw.get("p20")
    checks = {"A 事件 ≥10": tw.get("n20", 0) >= 10,
              "B 超額方向對且 p<0.05": good(tw.get("excess20")) and p is not None and p < 0.05,
              "C 跌深配對方向對": good(tw.get("excess_dd20")),
              "D 櫃買方向對": good(tp.get("excess20")),
              "E 前後兩半方向都對": good(h1.get("excess20")) and good(h2.get("excess20"))}
    return tw, tp, h1, h2, ev20, checks

if TWVIX_OK:
    both_us = [i for i in range(start, N) if days[i].isoformat() in tv and g["usvix"][i] is not None]
    pairs = [(i, j) for i, j in zip(both_us, both_us[1:]) if j == i + 1]
    print(f"\n台指 VIX 近似值 vs 美國 VIX（{days[both_us[0]]} 起，{len(both_us)} 天）：水準相關 "
          f"{corr([tv[days[i].isoformat()] for i in both_us], [g['usvix'][i] for i in both_us]):.2f}，每日變化相關 "
          f"{corr([tv[days[j].isoformat()] - tv[days[i].isoformat()] for i, j in pairs], [g['usvix'][j] - g['usvix'][i] for i, j in pairs]):.2f}")

results = {}
print("\n== 候選燈號")
for k, name, series, low, side in CANDS:
    tw, tp, h1, h2, ev20, checks = judge(k, side)
    lamps = {"bottom": g["BOT"], "top": g["TOP"], "warn": g["WARN"]}[side]
    near = lambda i, s: any(flag[s][j] for j in range(max(0, i - 5), min(N, i + 6)))
    overlap = {s: sum(near(i, s) for i in events[k]) / len(events[k]) for s in lamps} if events[k] else {}
    any_overlap = sum(any(near(i, s) for s in lamps) for i in events[k]) / len(events[k]) if events[k] else None
    p = tw.get("p20")
    ok = all(checks.values())
    strength = "" if not ok else ("（明確，p<0.0125）" if p < 0.0125 else "（勉強，p 介於 0.0125 與 0.05）")
    results[k] = {"name": name, "side": side, "taiex": tw, "tpex": tp, "half1": h1, "half2": h2, "checks": checks, "pass": ok,
                  "overlap_any": any_overlap, "overlap": overlap, "events": [days[i].isoformat() for i in events[k]]}
    print(f"\n{name}（{ {'bottom': '落底', 'top': '過熱', 'warn': '偏空'}[side] }，{'≤ 第 5' if low else '≥ 第 95'} 百分位）")
    print(f"  加權 {line(tw)}\n  櫃買 {line(tp)}")
    print(f"  前半 {days[ev20[0]] if ev20 else ''}–：{line(h1)}\n  後半 {days[ev20[len(ev20) // 2]] if ev20 else ''}–：{line(h2)}")
    print("  判定：" + "　".join(f"{c} {'✓' if v else '✗'}" for c, v in checks.items()) + f" → {'通過' + strength if ok else '沒過'}")
    if events[k]:
        print(f"  在距 60 日高點 5% 以內亮燈：{sum(near_high(i) for i in events[k]) / len(events[k]) * 100:.0f}%")
    if overlap:
        print(f"  前後 5 個交易日內有現有{ {'bottom': '落底', 'top': '過熱', 'warn': '偏空'}[side] }燈號也亮：{any_overlap*100:.0f}%（"
              + "、".join(f"{NAMES[s]} {v*100:.0f}%" for s, v in sorted(overlap.items(), key=lambda x: -x[1])[:3]) + "）")
    print("  事件：" + " ".join(f"{days[i].strftime('%y/%m/%d')}({val[k][i]*(100 if k.startswith('retail') else 1):.1f})" for i in events[k]))

# ---------- 加進落底分數會怎樣（不當通過條件） ----------
print("\n== 加進落底分數（原本 7 個燈）")
base = {s["signal"]: s for s in g["summary"] if s["index"] == "TAIEX" and s["signal"] in ("combo3", "combo4")}
print(f"  現在 ≥3 {line(base['combo3'])}\n  現在 ≥4 {line(base['combo4'])}")
adds = [[k] for k, *_ , side in CANDS if side == "bottom"]
if len(adds) == 2: adds.append(adds[0] + adds[1])
for extra in adds:
    sc = g["score_of"](g["BOT"] + extra)
    for t in (3, 4):
        k = f"combo{t}_{'_'.join(extra)}"
        flag[k] = [s >= t for s in sc]; events[k] = make_events(k, combo=True)
        SIDE[k], NAMES[k], ENTRY[k] = "bottom", k, "close1"
        s = summ(k, "TAIEX")
        results[k] = {"taiex": s}
        print(f"  加 {'、'.join(NAMES[x] for x in extra)}，{len(g['BOT']) + len(extra)} 個燈 ≥{t} {line(s)}")
# ---------- 敏感度：門檻換成第 90／97.5 百分位（不當通過條件，只看結論是不是剛好卡在第 95 百分位） ----------
print("\n== 敏感度：門檻改成第 90、97.5 百分位（加權，不當通過條件）")
def pct_flags(series, q, low):
    hist, fl, vv = [], [False] * N, [None] * N
    for i in range(N):
        x = series.get(days[i].isoformat())
        if x is None: continue
        if len(hist) >= 250:
            t = g["pctile"](hist[-250:], 1 - q if low else q)
            fl[i] = x <= t if low else x >= t
        vv[i] = x; hist.append(x)
    return fl, vv
for k, name, series, low, side in CANDS:
    for q in (0.90, 0.95, 0.975):
        k2 = f"{k}_{q}"
        flag[k2], val[k2] = pct_flags(series, q, low)
        events[k2] = make_events(k2); SIDE[k2], NAMES[k2], ENTRY[k2] = side, f"{name} {q * 100:g}", "close1"
        s = summ(k2, "TAIEX")
        results[k2] = {"taiex": s}
        print(f"  {name:<20}第 {(1 - q) * 100 if low else q * 100:g} 百分位 {line(s)}")
# ---------- 方法頁「測過、沒有採用的指標」：較早測過的指標與現有落底燈號，用同樣五項再看一次（2026/12/8 補看，不是事先訂的） ----------
# OLDER 是 build_dashboard_data.py 的 EXTRA 裡一直有算、但沒放進分數的燈號（外資、違約的未正規化版本只是算法比較，略過）
OLDER = ["pc_oi_high", "pc_oi_low", "twd_dep", "twd_app", "fut_ratio_long", "fut_chg_long"]
print("\n== 較早測過的指標與現有落底燈號，用同樣五項再看一次（加權；p 值每次重抽，跟網站的 summary.json 差一點）")
for k in OLDER + g["BOT"]:
    tw, tp, h1, h2, ev20, checks = judge(k, SIDE[k])
    nh = sum(near_high(i) for i in events[k]) / len(events[k]) if events[k] else None
    results[k] = {"name": NAMES[k], "side": SIDE[k], "taiex": tw, "tpex": tp, "half1": h1, "half2": h2, "checks": checks,
                  "pass": all(checks.values()), "near_high": nh}
    print(f"  {NAMES[k]}（{ {'bottom': '落底', 'top': '過熱', 'warn': '偏空'}[SIDE[k]] }{'，現有' if k in g['BOT'] else ''}）\n    {line(tw)}"
          f"\n    櫃買超額 {fmt(tp.get('excess20'))}｜前後兩半 {fmt(h1.get('excess20'))}／{fmt(h2.get('excess20'))}"
          f"｜距 60 日高點 5% 以內 {'—' if nh is None else f'{nh * 100:.0f}%'}"
          f"\n    判定：過 {''.join(c[0] for c, v in checks.items() if v) or '—'}｜沒過 {''.join(c[0] for c, v in checks.items() if not v) or '—'}")
with open(f"{OUT}/results.json", "w", encoding="utf-8") as f:
    json.dump({"twvix_check": {"days": len(both), "corr": round(r_level, 4)}, "results": results}, f, ensure_ascii=False, indent=1, default=str)
print(f"\n結果另存 {os.path.relpath(OUT)}/results.json")
