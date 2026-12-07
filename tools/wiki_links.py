#!/usr/bin/env python3
"""更新每個 Wiki 頁面底部的「相關頁面」區塊（正向＋反向連結）。

用法：
  python3 tools/wiki_links.py          # 更新所有頁面
  python3 tools/wiki_links.py --check  # 只檢查，不改檔；有過期區塊或壞連結時結束碼 1
  python3 tools/wiki_links.py --export-obsidian 資料夾
                                       # 匯出 Obsidian 版：複製 wiki/ 到該資料夾並拿掉自動區塊，
                                       # 讓 Obsidian 自己算關係圖與反向連結；repo 裡的檔案不動
  python3 tools/wiki_links.py --export-html 資料夾
                                       # 匯出離線、唯讀的 HTML 版（一個 index.html）：檔案樹、關係圖、
                                       # 反向連結、局部關係圖、搜尋，操作比照 Obsidian；沒有 Obsidian 時用

規則見 AGENTS.md「頁面連結」。只用 Python 標準函式庫。
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WIKI = os.path.join(ROOT, "wiki")
# 目錄和紀錄頁連到所有頁面，不算反向連結，也不加區塊
SKIP = {"index.md", "log.md"}

START = "<!-- wiki-links:start 自動產生，請勿手改；更新方式：python3 tools/wiki_links.py -->"
END = "<!-- wiki-links:end -->"
BLOCK_RE = re.compile(r"\n*" + re.escape(START.split(" ")[0]) + r".*?" + re.escape(END) + r"\n*", re.S)
LINK_RE = re.compile(r"(?<!!)\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
FENCE_RE = re.compile(r"```.*?```", re.S)
CODE_RE = re.compile(r"`[^`\n]*`")


def pages():
    out = []
    for d, _, files in os.walk(WIKI):
        for f in files:
            if f.endswith(".md"):
                out.append(os.path.relpath(os.path.join(d, f), WIKI).replace(os.sep, "/"))
    return sorted(out)


def read(rel):
    with open(os.path.join(WIKI, rel), encoding="utf-8") as fh:
        return fh.read()


def body_of(text):
    return BLOCK_RE.sub("\n", text).rstrip() + "\n"


def title_of(text, rel):
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return rel


def links_in(rel, body):
    """回傳 (wiki 內部連結目標集合, 壞連結清單)。"""
    text = CODE_RE.sub("", FENCE_RE.sub("", body))
    here = os.path.dirname(rel)
    found, broken = set(), []
    for target in LINK_RE.findall(text):
        if re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I) or target.startswith("#"):
            continue
        path = target.split("#", 1)[0]
        if not path.endswith(".md"):
            continue
        resolved = os.path.normpath(os.path.join(here, path)).replace(os.sep, "/")
        if resolved.startswith("../"):
            continue  # 連到 wiki/ 以外（例如 AGENTS.md）
        if not os.path.isfile(os.path.join(WIKI, resolved)):
            broken.append(target)
        elif resolved != rel and resolved not in SKIP:
            found.add(resolved)
    return found, broken


def rel_link(src, dst):
    return os.path.relpath(dst, os.path.dirname(src) or ".").replace(os.sep, "/")


def render(rel, out_links, in_links, titles):
    """一張清單，每個頁面只出現一次，後面標方向。"""
    groups = [
        ("互相", out_links & in_links),
        ("連出", out_links - in_links),
        ("被引用", in_links - out_links),
    ]
    items = []
    for label, targets in groups:
        items += ["- [%s](%s)（%s）" % (titles[t], rel_link(rel, t), label) for t in sorted(targets)]
    lines = [START, "", "## 相關頁面（自動產生）", ""]
    lines += items or ["- （無）"]
    lines += ["", END]
    return "\n".join(lines) + "\n"


# 匯出時給 Obsidian 關係圖的預設分組顏色（只在副本沒有 graph.json 時寫入，不蓋掉使用者的設定）
GRAPH_GROUPS = [
    (r"path:/^(index|overview|log)\.md$/", 0x8E44AD),  # 入口頁：紫（只比對最外層這三頁）
    ("path:concepts", 0x2E86DE),  # 概念：藍
    ("path:entities", 0x27AE60),  # 實體：綠
    ("path:sources", 0xE67E22),  # 來源：橘
    ("path:analyses", 0xE74C3C),  # 分析：紅
]


def write_graph_colors(dest):
    import json
    path = os.path.join(dest, ".obsidian", "graph.json")
    if os.path.exists(path):
        return False
    os.makedirs(os.path.dirname(path), exist_ok=True)
    conf = {
        "collapse-color-groups": False,
        "colorGroups": [{"query": q, "color": {"a": 1, "rgb": c}} for q, c in GRAPH_GROUPS],
    }
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(conf, fh, ensure_ascii=False, indent=2)
    return True


def write_workspace(dest):
    """第一次匯出時預放右側欄的「反向連結」與「局部關係圖」，局部關係圖帶同一組顏色。

    Obsidian 的局部關係圖沒有全域預設，顏色存在每個窗格自己的設定（workspace.json）。
    預放一個帶顏色的窗格後，它會跟著目前打開的頁面切換，顏色一直保留。
    已有 workspace.json 就不動，保留使用者自己排的版面。
    """
    import json
    path = os.path.join(dest, ".obsidian", "workspace.json")
    if os.path.exists(path):
        return False
    os.makedirs(os.path.dirname(path), exist_ok=True)
    first = "overview.md"
    groups = [{"query": q, "color": {"a": 1, "rgb": c}} for q, c in GRAPH_GROUPS]

    def leaf(i, kind, state):
        return {"id": "wikilinks%07d" % i, "type": "leaf", "state": {"type": kind, "state": state}}

    conf = {
        "main": {"id": "wikilinks0000001", "type": "split", "direction": "vertical", "children": [
            {"id": "wikilinks0000002", "type": "tabs", "children": [
                leaf(3, "markdown", {"file": first, "mode": "preview"})]}]},
        "left": {"id": "wikilinks0000004", "type": "split", "direction": "horizontal", "width": 260, "children": [
            {"id": "wikilinks0000005", "type": "tabs", "children": [
                leaf(6, "file-explorer", {"sortOrder": "alphabetical"})]}]},
        "right": {"id": "wikilinks0000007", "type": "split", "direction": "horizontal", "width": 340, "children": [
            {"id": "wikilinks0000008", "type": "tabs", "children": [
                leaf(9, "backlink", {"file": first, "collapseAll": False, "extraContext": False})]},
            {"id": "wikilinks0000010", "type": "tabs", "children": [
                leaf(11, "localgraph", {"file": first, "options": {
                    "localJumps": 1, "localBacklinks": True, "localForelinks": True,
                    "collapse-color-groups": False, "colorGroups": groups, "close": True}})]}]},
        "active": "wikilinks0000003",
        "lastOpenFiles": [first],
    }
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(conf, fh, ensure_ascii=False, indent=2)
    return True


def export_obsidian(dest):
    """複製 wiki/ 到 dest，拿掉自動區塊。dest 不能在 repo 裡，已存在時必須是先前匯出的資料夾。"""
    import shutil
    dest = os.path.abspath(dest)
    if dest == ROOT or dest.startswith(ROOT + os.sep):
        print("匯出資料夾不能放在 repo 裡：%s" % dest)
        return 2
    marker = os.path.join(dest, ".wiki-links-export")
    if os.path.exists(dest) and os.listdir(dest) and not os.path.exists(marker):
        print("資料夾已存在且不是先前的匯出，為了安全不覆蓋：%s" % dest)
        return 2
    n = 0
    for p in pages():
        out = os.path.join(dest, p)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with open(out, "w", encoding="utf-8") as fh:
            fh.write(body_of(read(p)))
        n += 1
    for d, _, files in os.walk(WIKI):  # 非 .md 檔（圖片等）照原樣複製
        for f in files:
            if not f.endswith(".md"):
                src = os.path.join(d, f)
                out = os.path.join(dest, os.path.relpath(src, WIKI))
                os.makedirs(os.path.dirname(out), exist_ok=True)
                shutil.copy2(src, out)
    with open(marker, "w", encoding="utf-8") as fh:
        fh.write("由 tools/wiki_links.py --export-obsidian 產生；這是唯讀副本，要改請改 repo 再重新匯出。\n")
    colors = write_graph_colors(dest)
    layout = write_workspace(dest)
    print("已匯出 %d 頁到 %s（已拿掉自動區塊）" % (n, dest))
    print("關係圖分組顏色：%s" % ("已寫入預設（入口紫、概念藍、實體綠、來源橘、分析紅）" if colors else "已有 .obsidian/graph.json，保留原設定"))
    print("右側欄版面：%s" % ("已預放反向連結與帶顏色的局部關係圖" if layout else "已有 .obsidian/workspace.json，保留原版面"))
    return 0


def main(argv):
    if "--export-html" in argv:
        i = argv.index("--export-html")
        if i + 1 >= len(argv):
            print("用法：python3 tools/wiki_links.py --export-html 資料夾")
            return 2
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import wiki_html
        return wiki_html.export_html(argv[i + 1], pages(), read, body_of, title_of, GRAPH_GROUPS, ROOT)
    if "--export-obsidian" in argv:
        i = argv.index("--export-obsidian")
        if i + 1 >= len(argv):
            print("用法：python3 tools/wiki_links.py --export-obsidian 資料夾")
            return 2
        return export_obsidian(argv[i + 1])
    check = "--check" in argv
    all_pages = pages()
    bodies = {p: body_of(read(p)) for p in all_pages}
    titles = {p: title_of(bodies[p], p) for p in all_pages}
    outgoing, problems = {}, []
    for p in all_pages:
        found, broken = links_in(p, bodies[p])
        outgoing[p] = found
        problems += ["壞連結：wiki/%s → %s" % (p, b) for b in broken]
    incoming = {p: set() for p in all_pages}
    for src in all_pages:
        if src in SKIP:
            continue
        for dst in outgoing[src]:
            incoming[dst].add(src)

    stale = []
    for p in all_pages:
        if p in SKIP:
            continue
        new = bodies[p] + "\n" + render(p, outgoing[p], incoming[p], titles)
        if read(p) != new:
            stale.append(p)
            if not check:
                with open(os.path.join(WIKI, p), "w", encoding="utf-8") as fh:
                    fh.write(new)
        if not incoming[p] and p != "overview.md":
            problems.append("沒有頁面引用（孤兒頁，index 不算）：wiki/%s" % p)

    for line in problems:
        print(line)
    n_broken = sum(1 for x in problems if x.startswith("壞連結"))
    n_orphan = len(problems) - n_broken
    n_pages = len(all_pages) - len(SKIP)
    if check:
        for p in stale:
            print("區塊過期，需要執行 python3 tools/wiki_links.py：wiki/%s" % p)
        print("檢查 %d 頁：過期 %d、壞連結 %d、孤兒頁 %d" % (n_pages, len(stale), n_broken, n_orphan))
        return 1 if stale or n_broken else 0
    print("更新 %d 頁（共 %d 頁）；壞連結 %d、孤兒頁 %d" % (len(stale), n_pages, n_broken, n_orphan))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
