"""國安基金進場／退場偵測。負責抓 PTT 的電腦每輪執行（scripts/collect_ptt.sh），結果存進 repo；
GitHub 看到新事件就開 issue 通知維護者（.github/workflows/nsf-notify.yml、scripts/nsf_notify.py）。

1. 財政部：讀「國家金融安定基金訊息 > 新聞稿」列表（約 80 KB，只有國安基金的新聞稿）。標題含「啟動安定市場任務」
   算進場、「停止執行安定市場任務」算退場（2020、2022、2025、2026 四次進場的新聞稿標題一字不差）。
2. PTT：data/ptt_latest.json 裡標題含「國安」的 [新聞]、[情報] 原文（不含 Re:／Fw:），用 Groq 讀內文，判斷是否把
   「國安基金已決議進場或正在護盤」（entry）或「已決議退場」（exit）當成事實報導。每篇只判斷一次，存在 data/nsf_labels.json。
   data/nsf_overlap.json 是驗證用的歷史對照樣本：沒有新文章要判斷時才判斷，用 scripts/nsf_eval.py 看準確度。
3. 事件（data/nsf_watch.json 的 events）：
   - 財政部列表出現新的進場／退場新聞稿 → 記一筆，附上同時段 AI 判斷相同的 PTT 文章
   - PTT 文章 24 小時內有 2 篇以上判斷為進場（護盤期間則看退場），6 小時後財政部仍沒有對應的新聞稿 → 記一筆「未經財政部確認」
   - 財政部列表讀得到卻解析不出任何一筆，或 Groq 拒絕金鑰 → 記一筆「檢查失效」（恢復後只更新狀態，不另外通知）
   通知只是提醒：確認後再到 build_dashboard_data.py 的 NSF 加一列，網站不會自動加。
第一次執行時：財政部列表上已有的新聞稿只記下、不通知；PTT 只看第一次執行之後發的文章。

用法: python3 -I scripts/nsf_watch.py data [--max N] [--no-ai]
  --max N      這一輪最多判斷幾篇（預設 6；對照樣本一輪最多 3 篇）
  --no-ai      不呼叫 Groq（沒有金鑰時），只看財政部
  --now "YYYY-MM-DD HH:MM"、--mof-file PATH   測試用：指定現在時間、改讀存好的財政部列表
"""
import sys, os, re, json, time, html, argparse, datetime as dt, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ptt_content import fetch
from groq_client import key, pick_model, chat_json, RateLimited, AuthError

TZ = dt.timezone(dt.timedelta(hours=8))
MOF_LIST = "https://www.mof.gov.tw/multiplehtml/383"
ENTRY_T = re.compile(r"啟動安定市場任務|決定進場|決議進場")
EXIT_T = re.compile(r"停止執行安定市場任務|決定退場|決議退場")
CAT = re.compile(r"\s*\[(新聞|情報)\]")        # 只看這兩類原文；Re:／Fw: 的標題開頭不是 [，自然排除
PROMPT_VERSION = "nsf-v1"
MAX_CHARS = 1200
GROUP_N, GROUP_H, WAIT_H = 2, 24, 6            # PTT 24 小時內 ≥2 篇、等財政部 6 小時
OVERLAP_PER_ROUND = 3

SYSTEM = """你是資料標註員，判斷 PTT 股票版轉貼的新聞或情報，是否在報導「國安基金（國家金融安定基金）已經決議進場或已經在護盤」。只根據提供的標題與內文判斷，不要依你記得的歷史日期推斷。
標籤三選一：
- "entry"：文章把下列其中一件當成已經發生的事實報導：國安基金管理委員會已決議／授權進場護盤；或國安基金已經進場、正在執行護盤（安定市場）任務。決議當天的快訊、進場期間「國安基金持續護盤／已進場買了什麼」的後續消息都算。
- "exit"：報導國安基金已決議停止護盤、退場，或已出清持股。
- "other"：其他全部，例如預測或猜測（將、可能、最快、待命、備戰、不排除開會、明天開會討論）、有人呼籲國安基金進場、決議暫不進場或否認護盤、只談過去歷次進場的績效或選股而沒有說現在已進場、進場條件說明、「國安」指國家安全、其他無關內容。
以發文當下為準。內文寫「今天開臨時會決議授權進場」就是 entry，即使標題是問句。PTT 標題可能被截斷，以內文的完整標題與內容為準。
只輸出一個 JSON 物件：{"label": "entry" 或 "exit" 或 "other", "confidence": 0 到 1 的數字, "reason": "30 字內的理由"}"""

fmt = lambda t: t.strftime("%Y-%m-%d %H:%M")
at = lambda ts: dt.datetime.fromtimestamp(ts, TZ)
ptt_url = lambda pid: f"https://www.ptt.cc/bbs/Stock/{pid}.html"


def load(path, default):
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else default


def save(path, obj, **kw):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, **kw); f.write("\n")
    os.replace(tmp, path)   # 寫到一半中斷也不會弄壞舊檔


# ---------- 財政部 ----------
def mof_releases(page):
    """國安基金新聞稿列表 → [{id, date, title, url, kind}]；kind 是 entry、exit 或 None（其他新聞稿）"""
    out = []
    for row in page.split("<tr")[1:]:
        a = re.search(r'href="(/singlehtml/383\?cntId=(\w+))"[^>]*?title=([\'"])(.*?)\3', row, re.S)
        d = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", row)   # 發布日期
        if not (a and d): continue
        t = html.unescape(a.group(4)).strip()
        kind = "entry" if ENTRY_T.search(t) else "exit" if EXIT_T.search(t) else None
        out.append({"id": a.group(2), "date": d.group(1), "title": t, "url": "https://www.mof.gov.tw" + a.group(1), "kind": kind})
    return out


def read_mof(a):
    if a.mof_file: return open(a.mof_file, encoding="utf-8").read()
    req = urllib.request.Request(MOF_LIST, headers={"User-Agent": "Mozilla/5.0"})
    return urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")


# ---------- PTT ＋ Groq ----------
def user_msg(p, text):
    t = text if len(text) <= MAX_CHARS else text[:MAX_CHARS] + "…（以下省略）"
    return (f"發文時間：{fmt(at(p['ts']))}\n"
            f"PTT 標題（可能被截斷，以內文的完整標題為準）：{p['title']}\n"
            f"內文：\n\"\"\"\n{t}\n\"\"\"")


def judge(k, model, p, text):
    out, tokens = chat_json(k, model, SYSTEM, user_msg(p, text))
    try: conf = round(float(out.get("confidence") or 0), 2)
    except (TypeError, ValueError): conf = 0.0
    return {"label": out.get("label") if out.get("label") in ("entry", "exit", "other") else "other",
            "confidence": conf, "reason": str(out.get("reason") or "")[:60], "tokens": tokens}


def run_ai(a, labels, new, overlap, health, now):
    """判斷還沒判斷過的文章：新文章優先，沒有新文章時才判斷對照樣本。回傳這一輪判斷的篇數。"""
    todo = [p for p in new if p["id"] not in labels]
    left_ov = [p for p in overlap if p["id"] not in labels]
    batch = (todo or left_ov[:OVERLAP_PER_ROUND])[:a.max]
    print(f"PTT 國安文章：新文章待判斷 {len(todo)} 篇，對照樣本還有 {len(left_ov)} 篇，"
          + ("沒有 Groq 金鑰，這一輪不判斷" if a.no_ai else f"這一輪判斷 {len(batch)} 篇"), flush=True)
    if not batch or a.no_ai: return 0
    try:
        k = key(); model = pick_model(k)
    except AuthError as e:
        set_health(health, "ai", False, str(e)[:160], now); return 0
    except (Exception, SystemExit) as e:
        print("Groq 這一輪無法使用：", str(e)[:160], flush=True); return 0
    done = 0
    for p in batch:
        status, text = fetch(p["id"]); time.sleep(1)
        lab = {"id": p["id"], "ts": p["ts"], "title": p["title"], "status": status, "model": model, "prompt_version": PROMPT_VERSION,
               "labeled_at": fmt(now)}
        if status == "ok":
            res = None
            for attempt in range(4):
                try:
                    res = judge(k, model, p, text); break
                except RateLimited as e:
                    if e.wait > 90 or attempt == 3:   # 每日額度用完：下一輪再補
                        print(f"Groq 額度用完（要等 {e.wait:.0f} 秒以上），下一輪再繼續", flush=True); return done
                    print(f"每分鐘額度到了，等 {e.wait:.0f} 秒", flush=True); time.sleep(e.wait + 1)
                except AuthError as e:
                    set_health(health, "ai", False, str(e)[:160], now); return done
                except Exception as e:
                    print("判斷失敗，下一輪再試：", p["id"], type(e).__name__, str(e)[:160], flush=True); break
            if res is None: continue
            lab.update(res)
            set_health(health, "ai", True, "", now)
        elif status.startswith(("http", "error")):
            print("讀不到文章，下一輪再試：", p["id"], status, flush=True); continue
        labels[p["id"]] = lab; done += 1
        save(a.labels_path, labels, indent=0, sort_keys=True)
        print(f"  {p['title'][:34]} → {lab.get('label', lab['status'])}（{lab.get('reason', '')}）", flush=True)
    return done


# ---------- 狀態與事件 ----------
WENT_BAD = []   # 這一輪從正常變成失效的檢查，存檔前各記一筆事件


def set_health(health, part, ok, msg, now):
    """只在狀態改變時更新（避免每輪都改檔）。"""
    if health.get(part, {"ok": True}).get("ok") == ok: return
    health[part] = {"ok": ok, "since": fmt(now), "message": msg}
    print(f"{'恢復' if ok else '失效'}：{part} {msg}", flush=True)
    if not ok: WENT_BAD.append(part)


def add_event(state, ev):
    if any(e["key"] == ev["key"] for e in state["events"]): return False
    state["events"].append(ev)
    print("新事件：", ev["key"], ev.get("title", ""), flush=True)
    return True


def brief(lab):
    return {"id": lab["id"], "time": fmt(at(lab["ts"])), "title": lab["title"], "reason": lab.get("reason", ""), "url": ptt_url(lab["id"])}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data"); ap.add_argument("--max", type=int, default=6); ap.add_argument("--no-ai", action="store_true")
    ap.add_argument("--now", default=""); ap.add_argument("--mof-file", default="")
    a = ap.parse_args()
    D = a.data
    now = dt.datetime.strptime(a.now, "%Y-%m-%d %H:%M").replace(tzinfo=TZ) if a.now else dt.datetime.now(TZ)
    a.labels_path, state_path = os.path.join(D, "nsf_labels.json"), os.path.join(D, "nsf_watch.json")
    labels = load(a.labels_path, {})
    state = load(state_path, None)
    before = json.dumps(state, ensure_ascii=False, sort_keys=True)
    if state is None:   # 第一次：從現在開始看；財政部列表第一次讀到時，上面已有的新聞稿只記下、不通知
        state = {"since": fmt(now), "active": False, "baseline": False, "mof": [], "events": [], "health": {}}
    health = state["health"]

    # 1. 財政部
    fresh = []
    try:
        rels = mof_releases(read_mof(a))
    except Exception as e:
        rels = None
        print("財政部列表這一輪讀不到（下一輪再試）：", type(e).__name__, str(e)[:120], flush=True)
    if rels is not None:
        print(f"財政部國安基金新聞稿：列表 {len(rels)} 筆，其中進場／退場 {sum(1 for r in rels if r['kind'])} 筆", flush=True)
        set_health(health, "mof", bool(rels), "" if rels else "財政部列表讀得到，但解析不出任何新聞稿（網頁格式可能改了）", now)
        seen = {r["id"] for r in state["mof"]}
        unseen = sorted((r for r in rels if r["kind"] and r["id"] not in seen), key=lambda r: r["date"])
        if rels and not state["baseline"]:
            state["mof"] += unseen; state["baseline"] = True
            if state["mof"]: state["active"] = max(state["mof"], key=lambda r: r["date"])["kind"] == "entry"
            print(f"第一次讀到財政部列表：記下 {len(unseen)} 筆進場／退場新聞稿，{'目前護盤中' if state['active'] else '目前沒有護盤'}；之後的才通知", flush=True)
        else:
            fresh = unseen

    # 2. PTT ＋ AI
    latest = load(os.path.join(D, "ptt_latest.json"), [])
    new = sorted((p for p in latest if CAT.match(p["title"]) and "國安" in p["title"]), key=lambda p: -p["ts"])
    ids = {p["id"] for p in new}
    overlap = [p for p in load(os.path.join(D, "nsf_overlap.json"), []) if p["id"] not in ids]
    run_ai(a, labels, new, overlap, health, now)

    for part in WENT_BAD:   # 檢查從正常變成失效的那一輪記一筆
        h = health[part]
        add_event(state, {"key": f"health-{part}-{h['since'].replace(' ', '-').replace(':', '')}", "kind": "health", "source": part, "date": h["since"][:10],
                          "title": {"mof": "財政部國安基金新聞稿列表讀不出內容", "ai": "Groq 拒絕金鑰，PTT 國安文章無法判斷"}[part],
                          "message": h.get("message", ""), "found_at": fmt(now)})

    since = dt.datetime.strptime(state["since"], "%Y-%m-%d %H:%M").replace(tzinfo=TZ)
    ov_ids = {p["id"] for p in overlap}
    judged = [l for l in labels.values() if l.get("status") == "ok" and l["id"] not in ov_ids and at(l["ts"]) >= since]

    # 3a. 財政部新的進場／退場新聞稿
    for r in fresh:
        state["mof"].append(r)
        d = dt.date.fromisoformat(r["date"])
        sup = [brief(l) for l in sorted(judged, key=lambda l: l["ts"]) if l.get("label") == r["kind"] and at(l["ts"]).date() >= d - dt.timedelta(days=1)]
        add_event(state, {"key": f"mof-{r['id']}", "kind": r["kind"], "source": "mof", "date": r["date"], "title": r["title"], "url": r["url"],
                          "ptt": sup, "found_at": fmt(now)})
        state["active"] = r["kind"] == "entry"

    # 3b. 只有 PTT：24 小時內 ≥2 篇、6 小時後財政部仍沒有對應的新聞稿
    kind = "exit" if state["active"] else "entry"
    flagged = sorted((l for l in judged if l.get("label") == kind), key=lambda l: l["ts"])
    for p in flagged:
        group = [q for q in flagged if p["ts"] <= q["ts"] <= p["ts"] + GROUP_H * 3600]
        if len(group) < GROUP_N: continue
        if now < at(p["ts"]) + dt.timedelta(hours=WAIT_H): break
        d0 = at(p["ts"]).date()
        near = lambda s, days: abs((dt.date.fromisoformat(s) - d0).days) <= days
        if any(r["kind"] == kind and near(r["date"], 1) for r in state["mof"]): continue
        if any(e["kind"] == kind and near(e["date"], 3) for e in state["events"]): continue
        add_event(state, {"key": f"ptt-{d0.isoformat()}-{kind}", "kind": kind, "source": "ptt", "date": d0.isoformat(),
                          "title": f"PTT 文章判斷國安基金{'已決議進場' if kind == 'entry' else '已決議退場'}，財政部尚未公告",
                          "ptt": [brief(q) for q in group], "found_at": fmt(now)})
        break

    if json.dumps(state, ensure_ascii=False, sort_keys=True) != before:
        save(state_path, state, indent=1)
    print(f"國安基金：{'護盤中' if state['active'] else '沒有護盤'}；事件共 {len(state['events'])} 筆", flush=True)


if __name__ == "__main__":
    main()
