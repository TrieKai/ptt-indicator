"""把 data/nsf_watch.json 裡還沒開過 issue 的國安基金事件開成 GitHub issue，指派給 repo 擁有者（GitHub 會寄通知）。
由 .github/workflows/nsf-notify.yml 在 nsf_watch.json 有變動時執行。每個 issue 最後一行是「事件代碼：…」，
用它判斷開過沒有，重跑不會重複開。
用法: python3 -I scripts/nsf_notify.py data/nsf_watch.json [--dry-run]
需要 gh（GitHub Actions 的 runner 內建）與 GH_TOKEN、GH_REPO 環境變數；--dry-run 只印出要開的 issue。
"""
import sys, os, json, argparse, subprocess

KIND = {"entry": "決議進場", "exit": "決議停止護盤（退場）"}
MOF_LIST = "https://www.mof.gov.tw/multiplehtml/383"


def gh(*args, stdin=None):
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True, input=stdin).stdout


def title(e):
    if e["kind"] == "health": return f"國安基金偵測失效：{e['title']}"
    if e["source"] == "mof": return f"國安基金{KIND[e['kind']]}（財政部 {e['date']} 新聞稿）"
    return f"國安基金可能已{KIND[e['kind']]}（PTT {e['date']}，財政部尚未公告）"


def body(e):
    L = []
    if e["kind"] == "health":
        L += [f"{e['date']} 起：{e.get('message', '')}", ""]
        if e["source"] == "mof":
            L += ["財政部的國安基金新聞稿列表讀得到，卻解析不出任何一筆，網頁格式可能改了：要更新 `scripts/nsf_watch.py` 的 `mof_releases()`。",
                  f"列表網址：{MOF_LIST}"]
        else:
            L += ["Groq 拒絕金鑰，PTT 國安文章無法用 AI 判斷（財政部新聞稿的檢查不受影響）。",
                  "請在負責抓 PTT 的電腦更新 `~/.config/ptt-indicator/groq.env`；畢業文判斷用同一把金鑰，也會一起停。"]
        L += ["", "修好後偵測會自動恢復，不會再開新的 issue；確認後把這個 issue 關掉即可。"]
    else:
        if e["source"] == "mof":
            L += [f"財政部國安基金新聞稿列表出現：[{e['title']}]({e['url']})（{e['date']}）。", ""]
        else:
            L += [f"PTT 有 {len(e['ptt'])} 篇文章經 AI 判斷為國安基金{KIND[e['kind']]}，但 6 小時後財政部的國安基金新聞稿列表仍沒有對應的公告。",
                  "請自行查證，也可能是媒體誤傳或財政部網頁改版（見下方列表網址）。", ""]
        if e.get("ptt"):
            L += ["PTT 相關文章（AI 判斷，僅供參考）：", ""]
            L += [f"- {p['time']} [{p['title']}]({p['url']})：{p['reason']}" for p in e["ptt"]]
            L += [""]
        if e["kind"] == "entry":
            L += ["以財政部新聞稿確認後：在 `scripts/build_dashboard_data.py` 的 `NSF` 加一列（決議日、第幾次、說明），出處寫在註解；",
                  "推上 main 後網站走勢圖會標出菱形。網站不會自動加。"]
        else:
            L += ["網站只標進場的決議日，退場不需要改網站；可在 `NSF` 上方的註解補上停止日。"]
        L += ["", f"財政部國安基金新聞稿列表：{MOF_LIST}"]
    L += ["", f"事件代碼：{e['key']}"]
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path"); ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    events = json.load(open(a.path, encoding="utf-8")).get("events", []) if os.path.exists(a.path) else []
    if not events:
        print("沒有事件"); return
    opened = "" if a.dry_run else gh("issue", "list", "--state", "all", "--limit", "1000", "--json", "body", "--jq", ".[].body")
    owner = os.environ.get("GITHUB_REPOSITORY_OWNER", "")
    for e in events:
        if f"事件代碼：{e['key']}" in opened:
            continue
        t, b = title(e), body(e)
        if a.dry_run:
            print("=" * 60, f"\n標題：{t}\n\n{b}\n"); continue
        args = ["issue", "create", "--title", t, "--body-file", "-"]
        try:
            url = gh(*args, *(["--assignee", owner] if owner else []), stdin=b)
        except subprocess.CalledProcessError:   # 指派失敗（例如組織擁有的 repo）就不指派
            url = gh(*args, stdin=b)
        print("已開 issue：", url.strip())


if __name__ == "__main__":
    main()
