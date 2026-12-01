"""用 Groq 判斷畢業文候選的內文：是不是作者本人做多賠錢、有沒有依據（截圖或具體虧損金額）。
結果存在 data/loss_labels.json（每篇文章只判斷一次）。第一階段只存結果、不影響分數。
歷史文章由人工參考標記（data/loss_labels_ref.json，裡面記著 cutoff）負責；有這個檔時，
Groq 只判斷 cutoff 之後的新文章，以及 data/loss_overlap.json 列的對照樣本（用來量 Groq 跟參考標記的一致率）。

用法: python3 -I scripts/analyze_loss_groq.py data [--max N] [--dry-run] [--ids id1,id2]
  --max N     這一輪最多判斷幾篇（預設 20；免費額度有每日 token 上限，舊文章會分好幾天補完）
  --dry-run   不呼叫 Groq，只印出要送的內容（測試用）
  --overlap-only  只判斷對照樣本（換模型試跑用，搭配 --out 另存，見 scripts/try_model.sh）
  --out PATH  結果存到別的檔案（預設 data/loss_labels.json，網站算分用的就是這個檔）
金鑰與模型：見 groq_client.py（模型記在每筆結果裡）。
新文章優先；遇到 429（額度用完）就停，下一輪再繼續。PTT 會擋雲端主機，要在一般網路的電腦上跑。
"""
import sys, os, json, time, argparse, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ptt_content import load_posts, candidates, fetch, hints
from groq_client import key, pick_model, chat_json, RateLimited, LIMITS

PROMPT_VERSION = "loss-v4"   # v2：寫進邊界規則；v3：回文不再把原文標題的金額當線索，標題明確標示是原文的；v4：推測或暗示的虧損不算
MAX_CHARS = 1800
TZ = dt.timezone(dt.timedelta(hours=8))

SYSTEM = """你是資料標註員，幫忙判斷 PTT 股票版的文章。只根據提供的內容判斷，不要猜測，不確定就降低 confidence。
「畢業文」在這裡的定義：作者本人做多（買進股票、ETF、期貨多單、權證或選擇權買方等）之後認賠出場，或帳戶出現重大虧損（例如斷頭、追繳、歸零、賠光、大幅虧損）。
不算的情況：討論或提問、新聞或轉述別人的虧損、假設語氣（如果賠了…）、差點出事但沒有發生、純心得檢討但沒說自己賠多少、放空賠錢（方向相反）。
另外這些也不算：
- 已經賺回來，或作者說整體（加上其他交易、整年）仍然賺或打平，即使某一筆賠很多
- 買進賣權（put）或任何看空的部位賠錢：視為放空（side 填 short）
- 多年前的舊事順口一提（例如「我以前…賠過」），不是這次的虧損
- 只是小額帳面虧損、還沒出場（例如負幾千元）
- 回文只看回文者自己寫的內容；原文標題或引用裡的金額不能當作回文者的依據
- 推測或暗示的虧損：作者要自己明確寫出賠了（例如認賠、停損、砍倉、斷頭、追繳、賠了多少、虧損幾 %）。只說套牢、還沒賣、獲利回吐、少賺，或要從語氣推測「應該有賠」的，own_loss 填 false
- 你看不到圖片內容：不能因為附了截圖就推定有虧損，截圖只能當作文字已寫出的虧損的依據
- 標題寫畢業但內文說的是獲利回吐、整體還有賺或只是套牢，以內文為準
依據：內文附圖片連結（多半是對帳單或庫存截圖，視為 screenshot），或寫出具體的虧損金額或比例（視為 amount）。
只輸出一個 JSON 物件，欄位如下：
{"own_loss": true 或 false, "side": "long" 或 "short" 或 "unknown", "evidence": "screenshot" 或 "amount" 或 "both" 或 "none", "amount": "虧損金額或比例的原文，沒有就空字串", "confidence": 0 到 1 的數字, "reason": "30 字內的理由"}"""

def user_msg(post, kind, own, h):
    t = own if len(own) <= MAX_CHARS else own[:MAX_CHARS] + "…（以下省略）"
    head = (f"標題：{post['title']}\n類型：原文\n" if kind == "orig" else
            f"原文標題（回文者沒有寫這個標題，標題裡的金額或敘述不是回文者的）：{post['title']}\n類型：回文（只看回文者自己寫的部分，引用原文已去掉）\n")
    return (head +
            f"內文中的連結網域：{', '.join(h['hosts']) or '無'}\n"
            f"程式找到的金額片段（僅供參考，可能有誤）：{'、'.join(h['nums']) or '無'}\n"
            f"作者自己寫的內文：\n\"\"\"\n{t}\n\"\"\"")

def judge(k, model, post, kind, own, h):
    out, tokens = chat_json(k, model, SYSTEM, user_msg(post, kind, own, h))
    ev = out.get("evidence") if out.get("evidence") in ("screenshot", "amount", "both", "none") else "none"
    side = out.get("side") if out.get("side") in ("long", "short", "unknown") else "unknown"
    return {"own_loss": bool(out.get("own_loss")), "side": side, "evidence": ev, "amount": str(out.get("amount") or "")[:40],
            "confidence": round(float(out.get("confidence") or 0), 2), "reason": str(out.get("reason") or "")[:60],
            "tokens": tokens}

def counts(lab):
    """算進畢業文的條件：作者本人、不是放空、有依據。"""
    return lab.get("status") == "ok" and lab.get("own_loss") and lab.get("side") != "short" and lab.get("evidence") != "none"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data"); ap.add_argument("--max", type=int, default=20); ap.add_argument("--dry-run", action="store_true"); ap.add_argument("--ids", default="")
    ap.add_argument("--overlap-only", action="store_true"); ap.add_argument("--out", default="")
    a = ap.parse_args()
    out_path = a.out or os.path.join(a.data, "loss_labels.json")
    labels = json.load(open(out_path, encoding="utf-8")) if os.path.exists(out_path) else {}
    cands = candidates(load_posts(a.data))
    ref_path, ov_path = os.path.join(a.data, "loss_labels_ref.json"), os.path.join(a.data, "loss_overlap.json")
    if os.path.exists(ref_path):   # 歷史交給參考標記：只判斷新文章與對照樣本
        cutoff = json.load(open(ref_path, encoding="utf-8")).get("cutoff") or 0
        overlap = set(json.load(open(ov_path, encoding="utf-8"))) if os.path.exists(ov_path) else set()
        cands = [c for c in cands if (c[0]["ts"] >= cutoff and not a.overlap_only) or c[0]["id"] in overlap]
    if a.ids: cands = [c for c in cands if c[0]["id"] in set(a.ids.split(","))]
    todo = [(p, kind) for p, kind in cands if p["id"] not in labels or labels[p["id"]].get("prompt_version") != PROMPT_VERSION]
    print(f"候選 {len(cands)} 篇，已判斷 {len(cands) - len(todo)} 篇，這一輪最多判斷 {min(a.max, len(todo))} 篇", flush=True)
    k = None if a.dry_run else key()
    model = "dry-run" if a.dry_run else pick_model(k)
    done = 0
    shown = False
    for p, kind in todo[:a.max]:
        status, own = fetch(p["id"]); time.sleep(1)
        lab = {"id": p["id"], "ts": p["ts"], "title": p["title"], "kind": kind, "status": status, "model": model, "prompt_version": PROMPT_VERSION,
               "labeled_at": dt.datetime.now(TZ).strftime("%Y-%m-%d %H:%M")}
        if status == "ok":
            h = hints(own, p["title"] if kind == "orig" else ""); lab["hints"] = h   # 回文不掃標題的金額
            if a.dry_run:
                print("—" * 20, "\n", user_msg(p, kind, own, h)[:600]); continue
            res, stop = None, False
            for attempt in range(4):
                try:
                    res = judge(k, model, p, kind, own, h); break
                except RateLimited as e:
                    if e.wait > 90 or attempt == 3:   # 每日額度用完（要等很久）：這一輪先停，下一輪再補
                        print(f"Groq 額度用完（要等 {e.wait:.0f} 秒以上），下一輪再繼續", flush=True); stop = True; break
                    print(f"每分鐘額度到了，等 {e.wait:.0f} 秒", flush=True); time.sleep(e.wait + 1)
                except Exception as e:
                    print("判斷失敗，下一輪再試：", p["id"], type(e).__name__, str(e)[:160], flush=True); break
            if stop: break
            if res is None: continue
            lab.update(res)
            if not shown and LIMITS:
                shown = True
                print(f"Groq 額度（{model}）：每天 {LIMITS.get('x-ratelimit-limit-requests', '?')} 次請求（今天還剩 {LIMITS.get('x-ratelimit-remaining-requests', '?')}）、"
                      f"每分鐘 {LIMITS.get('x-ratelimit-limit-tokens', '?')} tokens", flush=True)
            lab["counts"] = bool(counts(lab))
        elif status.startswith(("http", "error")):
            print("讀不到文章，下一輪再試：", p["id"], status, flush=True); continue
        labels[p["id"]] = lab; done += 1
        tmp = out_path + ".tmp"; json.dump(labels, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=0, sort_keys=True); os.replace(tmp, out_path)
        print(f"{done}. {p['title'][:30]} → {'算' if lab.get('counts') else '不算'}（{lab.get('evidence', lab['status'])}，{lab.get('reason', '')}）", flush=True)
    left = len(todo) - done
    print(f"這一輪判斷 {done} 篇，還有 {left} 篇", flush=True)

if __name__ == "__main__":
    main()
