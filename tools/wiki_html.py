"""把 wiki/ 轉成一個離線、唯讀的 HTML 檔，操作方式比照 Obsidian（檔案樹、關係圖、反向連結、局部關係圖、搜尋）。

由 `python3 tools/wiki_links.py --export-html 資料夾` 呼叫。只用 Python 標準函式庫；
畫面與互動在 tools/wiki_html_template.html，這個檔只負責把 Markdown 轉成 HTML、算連結，再把資料塞進範本。
"""
import html
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "wiki_html_template.html")

INLINE_LINK = re.compile(r"(?<!!)\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
IMAGE = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)\)")
URL = re.compile(r"(?<![\"'=(])\bhttps?://[^\s<>()（）、，。；]+")
LIST_ITEM = re.compile(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$")


def resolve(rel, target, exists):
    """回傳 ('internal', 頁面路徑, 錨點) / ('external', 網址, '') / ('outside', 原字串, '')。"""
    if re.match(r"^[a-z][a-z0-9+.-]*:", target, re.I):
        return "external", target, ""
    if target.startswith("#"):
        return "internal", rel, target[1:]
    path, _, frag = target.partition("#")
    resolved = os.path.normpath(os.path.join(os.path.dirname(rel), path)).replace(os.sep, "/")
    if resolved.startswith("../") or not exists(resolved):
        return "outside", target, ""
    return "internal", resolved, frag


def inline(text, rel, exists, hits=None, _keep=None):
    """行內語法：程式碼、連結、粗體、斜體、網址。hits 不是 None 時記下連到哪些頁面。"""
    keep = [] if _keep is None else _keep

    def stash(s):
        keep.append(s)
        return "\x00%d\x00" % (len(keep) - 1)

    text = re.sub(r"`([^`\n]+)`", lambda m: stash("<code>%s</code>" % html.escape(m.group(1))), text)

    def link(m):
        label, target = m.group(1), m.group(2)
        kind, dest, frag = resolve(rel, target, exists)
        inner = inline(label, rel, exists, None, keep)
        if kind == "internal":
            if hits is not None:
                hits.add(dest)
            return stash('<a class="internal-link" href="#/%s" data-href="%s"%s>%s</a>' % (
                html.escape(dest), html.escape(dest),
                ' data-anchor="%s"' % html.escape(frag) if frag else "", inner))
        if kind == "external":
            return stash('<a class="external-link" href="%s" target="_blank" rel="noopener noreferrer">%s</a>' % (
                html.escape(dest), inner))
        return stash('<span class="outside-link" title="連到 wiki/ 以外：%s">%s</span>' % (html.escape(dest), inner))

    text = IMAGE.sub(lambda m: stash('<span class="outside-link">[圖片：%s]</span>' % html.escape(m.group(1))), text)
    text = INLINE_LINK.sub(link, text)
    text = re.sub(r"<(https?://[^>\s]+)>", lambda m: stash(
        '<a class="external-link" href="%s" target="_blank" rel="noopener noreferrer">%s</a>' % (
            html.escape(m.group(1)), html.escape(m.group(1)))), text)
    text = URL.sub(lambda m: stash(
        '<a class="external-link" href="%s" target="_blank" rel="noopener noreferrer">%s</a>' % (
            html.escape(m.group(0)), html.escape(m.group(0)))), text)
    text = html.escape(text, quote=False)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", text)
    text = re.sub(r"~~(.+?)~~", r"<del>\1</del>", text)
    if _keep is not None:
        return text  # 外層統一還原
    while "\x00" in text:
        text = re.sub(r"\x00(\d+)\x00", lambda m: keep[int(m.group(1))], text)
    return text


def slug(text, used):
    base = re.sub(r"[^\w一-鿿-]+", "-", text.strip().lower()).strip("-") or "h"
    s, i = base, 1
    while s in used:
        i += 1
        s = "%s-%d" % (base, i)
    used.add(s)
    return s


def render(body, rel, exists):
    """區塊語法：標題、段落、清單（可巢狀）、表格、引言、程式碼區塊、分隔線。回傳 (html, 標題清單)。"""
    lines = body.split("\n")
    out, headings, used = [], [], set()
    para = []
    i = 0

    def flush():
        if para:
            out.append("<p>%s</p>" % "<br>".join(inline(x, rel, exists) for x in para))
            del para[:]

    while i < len(lines):
        line = lines[i]
        s = line.strip()
        if s.startswith("```"):
            flush()
            j = i + 1
            while j < len(lines) and not lines[j].strip().startswith("```"):
                j += 1
            out.append("<pre><code>%s</code></pre>" % html.escape("\n".join(lines[i + 1:j])))
            i = j + 1
            continue
        if not s:
            flush()
            i += 1
            continue
        m = re.match(r"^(#{1,6})\s+(.*?)\s*#*$", s)
        if m:
            flush()
            n, text = len(m.group(1)), m.group(2)
            hid = slug(re.sub(r"[`*_\[\]]|\(.*?\)", "", text), used)
            headings.append({"level": n, "text": re.sub(r"<[^>]+>", "", inline(text, rel, exists)), "id": hid})
            out.append('<h%d id="%s">%s</h%d>' % (n, hid, inline(text, rel, exists), n))
            i += 1
            continue
        if re.match(r"^(-{3,}|\*{3,}|_{3,})$", s):
            flush()
            out.append("<hr>")
            i += 1
            continue
        if s.startswith("|") and i + 1 < len(lines) and re.match(r"^\|?\s*:?-{2,}", lines[i + 1].strip()):
            flush()

            def cells(row):
                row = row.strip()
                if row.startswith("|"):
                    row = row[1:]
                if row.endswith("|"):
                    row = row[:-1]
                return [c.strip() for c in re.split(r"(?<!\\)\|", row)]
            head = cells(line)
            j = i + 2
            rows = []
            while j < len(lines) and lines[j].strip().startswith("|"):
                rows.append(cells(lines[j]))
                j += 1
            t = ["<table><thead><tr>"] + ["<th>%s</th>" % inline(c, rel, exists) for c in head] + ["</tr></thead><tbody>"]
            for r in rows:
                t.append("<tr>%s</tr>" % "".join("<td>%s</td>" % inline(c, rel, exists) for c in r))
            t.append("</tbody></table>")
            out.append('<div class="table-wrap">%s</div>' % "".join(t))
            i = j
            continue
        if s.startswith(">"):
            flush()
            j = i
            quote = []
            while j < len(lines) and lines[j].strip().startswith(">"):
                quote.append(re.sub(r"^\s*>\s?", "", lines[j]))
                j += 1
            inner, _ = render("\n".join(quote), rel, exists)
            out.append("<blockquote>%s</blockquote>" % inner)
            i = j
            continue
        if LIST_ITEM.match(line):
            flush()
            j = i
            items = []
            while j < len(lines):
                lm = LIST_ITEM.match(lines[j])
                if lm:
                    items.append([len(lm.group(1).expandtabs(4)), lm.group(2)[0].isdigit(), lm.group(3)])
                elif lines[j].strip() and lines[j].startswith((" ", "\t")) and items:
                    items[-1][2] += " " + lines[j].strip()
                else:
                    break
                j += 1
            stack = []  # (縮排, 標籤)
            html_parts = []
            for indent, ordered, text in items:
                tag = "ol" if ordered else "ul"
                while stack and indent < stack[-1][0]:
                    html_parts.append("</li></%s>" % stack.pop()[1])
                if not stack or indent > stack[-1][0]:
                    html_parts.append("<%s>" % tag)
                    stack.append((indent, tag))
                else:
                    html_parts.append("</li>")
                task = re.match(r"^\[([ xX])\]\s+(.*)$", text)
                if task:
                    box = '<input type="checkbox" disabled%s> ' % (" checked" if task.group(1) != " " else "")
                    html_parts.append('<li class="task">%s%s' % (box, inline(task.group(2), rel, exists)))
                else:
                    html_parts.append("<li>%s" % inline(text, rel, exists))
            while stack:
                html_parts.append("</li></%s>" % stack.pop()[1])
            out.append("".join(html_parts))
            i = j
            continue
        para.append(s)
        i += 1
    flush()
    return "\n".join(out), headings


def plain(body):
    text = INLINE_LINK.sub(r"\1", body)
    text = re.sub(r"[`*>#|]", " ", text)
    return re.sub(r"[ \t]+", " ", text)


ENTRY = {"index.md", "log.md", "overview.md"}


def themes_from_overview(pages, read, body_of, exists, links):
    """主題來自 overview.md「目前的主題」：每行 `- **主題名**：[頁](…)…`，先列到的主題優先。
    沒列到的頁面（多半是來源頁）歸給它連到、或連到它的頁面裡最多的那個主題；同票或沒有就不歸類。"""
    names, theme = [], {}
    if "overview.md" not in pages:
        return names, theme
    sec = re.search(r"^##\s*目前的主題\s*$(.*?)(?=^##\s|\Z)", body_of(read("overview.md")), re.S | re.M)
    for line in (sec.group(1) if sec else "").split("\n"):
        m = re.match(r"^\s*[-*]\s+\*\*(.+?)\*\*", line)
        if not m:
            continue
        names.append(m.group(1))
        hits = set()
        inline(line, "overview.md", exists, hits)
        for h in sorted(hits):
            if h not in ENTRY:
                theme.setdefault(h, m.group(1))
    for p in ENTRY:
        theme.pop(p, None)
    near = {p: set() for p in pages}
    for a in pages:
        for b in links[a]:
            if a not in ENTRY and b not in ENTRY:
                near[a].add(b)
                near[b].add(a)
    for _ in range(3):  # 來源頁可能只連到來源頁，多傳幾輪
        add = {}
        for p in pages:
            if p in theme or p in ENTRY:
                continue
            votes = {}
            for q in near[p]:
                if q in theme:
                    votes[theme[q]] = votes.get(theme[q], 0) + 1
            if votes:
                best = sorted(votes.items(), key=lambda kv: -kv[1])
                if len(best) == 1 or best[0][1] > best[1][1]:
                    add[p] = best[0][0]
        if not add:
            break
        theme.update(add)
    return names, theme


def build_info(root):
    """建置時間（台北時間）、來源分支、commit；工作目錄的 wiki/ 有未提交修改時註明。"""
    import datetime
    import subprocess

    def git(*args):
        try:
            return subprocess.run(["git", "-C", root] + list(args), capture_output=True,
                                  text=True, timeout=10).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            return ""
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8)))
    return {"time": now.strftime("%Y-%m-%d %H:%M"), "short": now.strftime("%m-%d %H:%M"),
            "branch": git("rev-parse", "--abbrev-ref", "HEAD"),
            "commit": git("rev-parse", "--short", "HEAD"),
            "dirty": bool(git("status", "--porcelain", "--", "wiki"))}


def export_html(dest, pages, read, body_of, title_of, groups, root):
    dest = os.path.abspath(dest)
    if dest == root or dest.startswith(root + os.sep):
        print("匯出資料夾不能放在 repo 裡：%s" % dest)
        return 2
    marker = os.path.join(dest, ".wiki-links-export")
    if os.path.exists(dest) and os.listdir(dest) and not os.path.exists(marker):
        print("資料夾已存在且不是先前的匯出，為了安全不覆蓋：%s" % dest)
        return 2
    names = set(pages)
    exists = names.__contains__
    build = build_info(root)
    data = {"pages": {}, "groups": [{"query": q, "color": "#%06x" % c} for q, c in groups], "build": build}
    links = {}
    for p in pages:
        body = body_of(read(p))
        hits = set()
        # 先用 inline 算出所有連結（和 Obsidian 一樣：index、log 也算，自動區塊已拿掉）
        for line in body.split("\n"):
            inline(line, p, exists, hits)
        hits.discard(p)
        links[p] = sorted(hits)
        content, headings = render(body, p, exists)
        title = title_of(body, p)
        data["pages"][p] = {"title": title, "html": content, "headings": headings,
                            "links": links[p], "text": plain(body)}
    names, theme = themes_from_overview(pages, read, body_of, exists, links)
    data["themes"] = names
    for p in pages:
        data["pages"][p]["theme"] = "入口" if p in ENTRY else theme.get(p, "")
    # 反向連結：每個來源頁中提到目標頁的那幾行，當作上下文
    back = {p: [] for p in pages}
    for src in pages:
        body = body_of(read(src))
        for line in body.split("\n"):
            hits = set()
            frag = inline(line.strip(), src, exists, hits)
            for dst in hits:
                if dst == src:
                    continue
                ctx = re.sub(r"^(?:[-*+]|\d+[.)])\s+", "", line.strip())
                back[dst].append([src, inline(ctx, src, exists)])
    for p in pages:
        data["pages"][p]["backlinks"] = back[p]
    with open(TEMPLATE, encoding="utf-8") as fh:
        tpl = fh.read()
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    out_html = tpl.replace("/*__WIKI_DATA__*/null", blob)
    os.makedirs(dest, exist_ok=True)
    out = os.path.join(dest, "index.html")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(out_html)
    with open(marker, "w", encoding="utf-8") as fh:
        fh.write("由 tools/wiki_links.py 匯出產生；這是唯讀副本，要改請改 repo 再重新匯出。\n")
    n_links = sum(len(v) for v in links.values())
    print("已匯出 HTML 版到 %s（%d 頁、%d 條連結；雙擊即可離線開啟）" % (out, len(pages), n_links))
    print("版本：%s 建置｜%s @ %s%s" % (build["time"], build["branch"] or "?", build["commit"] or "?",
                                    "（wiki/ 有未提交修改）" if build["dirty"] else ""))
    counts = ["%s %d 頁" % (n, sum(1 for p in pages if theme.get(p) == n)) for n in names]
    left = sum(1 for p in pages if p not in ENTRY and p not in theme)
    print("主題（來自 overview「目前的主題」）：%s；未歸類 %d 頁" % ("、".join(counts) or "無", left))
    return 0
