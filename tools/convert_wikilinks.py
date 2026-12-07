#!/usr/bin/env python3
"""把舊 Wiki 的 [[ ]] 連結換成標準 Markdown 相對連結（搬家時用一次）。

用法：
  python tools/convert_wikilinks.py           # 只列出會怎麼改，不改檔
  python tools/convert_wikilinks.py --apply   # 實際改檔

支援 [[頁名]]、[[頁名|顯示文字]]、[[頁名#標題]]。頁名可以是檔名（不含 .md，不分大小寫）
或頁面第一行的 # 標題。找不到或對到不只一頁的，保留原樣並列出來，請人工處理。
程式碼區塊（``` 和 `）裡的不動。只用 Python 標準函式庫。
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WIKI = os.path.join(ROOT, "wiki")
WIKILINK_RE = re.compile(r"(?<!!)\[\[([^\[\]|#]+)(?:#([^\[\]|]+))?(?:\|([^\[\]]+))?\]\]")
CODE_RE = re.compile(r"```.*?```|`[^`\n]*`", re.S)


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


def build_index(all_pages):
    index = {}
    for rel in all_pages:
        keys = {os.path.splitext(os.path.basename(rel))[0].lower(), rel[:-3].lower()}
        for line in read(rel).splitlines():
            if line.startswith("# "):
                keys.add(line[2:].strip().lower())
                break
        for k in keys:
            index.setdefault(k, set()).add(rel)
    return index


def convert(rel, text, index, problems, done):
    here = os.path.dirname(rel)

    def fix(m):
        name, heading, alias = m.group(1).strip(), m.group(2), m.group(3)
        hits = index.get(name.lower(), set())
        if len(hits) != 1:
            problems.append((rel, m.group(0), "找不到" if not hits else "對到多頁：" + "、".join(sorted(hits))))
            return m.group(0)
        target = os.path.relpath(next(iter(hits)), here or ".").replace(os.sep, "/")
        if heading:
            target += "#" + heading.strip().lower().replace(" ", "-")
        done.append(rel)
        return "[%s](%s)" % ((alias or name).strip(), target)

    out, last = [], 0
    for code in CODE_RE.finditer(text):
        out.append(WIKILINK_RE.sub(fix, text[last:code.start()]))
        out.append(code.group(0))
        last = code.end()
    out.append(WIKILINK_RE.sub(fix, text[last:]))
    return "".join(out)


def main(argv):
    apply = "--apply" in argv
    if not os.path.isdir(WIKI):
        print("找不到 wiki/ 資料夾：%s" % WIKI)
        return 2
    all_pages = pages()
    index = build_index(all_pages)
    problems, changed = [], 0
    for rel in all_pages:
        text = read(rel)
        done = []
        new = convert(rel, text, index, problems, done)
        if new != text:
            changed += 1
            print("%s：轉換 %d 個連結" % (rel, len(done)))
            if apply:
                with open(os.path.join(WIKI, rel), "w", encoding="utf-8") as fh:
                    fh.write(new)
    for rel, link, why in problems:
        print("未轉換 %s %s（%s）" % (rel, link, why))
    print("%s：%d 頁有改動，%d 個連結需要人工處理" % ("已改檔" if apply else "試算（加 --apply 才會改檔）", changed, len(problems)))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
