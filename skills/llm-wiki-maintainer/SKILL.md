---
name: llm-wiki-maintainer
description: 維護這個資料夾的 LLM Wiki：收錄新資料、回答問題、健檢、從舊 Wiki 搬家。凡是要新增或修改 wiki/ 底下的 Markdown 頁面、處理連結、匯出 HTML 時都用這份。
---

# LLM Wiki 維護

## 先讀
1. 專案根目錄的 `AGENTS.md`：規則以它為準。
2. `docs/設計理念.md`：每個設計為什麼這樣做。要改規則或程式前一定要讀。

## 核心原則
- **內文裡的連結是唯一事實來源。**每頁底部的「相關頁面」和 HTML 的反向連結、關係圖，都是程式從內文算出來的。
- **你寫內容，程式管連結。**不要改 `tools/`，也不要另寫一套轉換程式。
- 只用標準 Markdown 相對連結，不用 `[[ ]]`。
- 自動區塊（`<!-- wiki-links:start -->` 到 `<!-- wiki-links:end -->`）不要寫、不要改。

## 每次改完 wiki/ 都要做
```
python tools/wiki_links.py
python tools/wiki_links.py --check
```
結束碼 0、「過期 0、壞連結 0」才算完成。不是 0 就修內文（不是修程式）再跑。不能執行指令時，請使用者執行並貼回輸出。

## 工作流程
- **收錄**：寫 `sources/` 來源頁 → 更新或新增 concepts／entities 並用句子互相連結 → 更新 `index.md` → `log.md` 追加 → 跑兩個指令。範本見 `prompts/收錄.md`。
- **回答問題**：先讀 `index.md`，再讀相關頁面內文；引用內文，不引用清單。值得保留的寫成 `analyses/`。
- **健檢**：見 `prompts/健檢.md`。
- **搬家**：見 `prompts/搬家.md`；`[[ ]]` 用 `tools/convert_wikilinks.py` 轉。
- **看 HTML**：`python tools/wiki_links.py --export-html ../llm-wiki-html`，開 `../llm-wiki-html/index.html`。成品長相見 `範例成品/index.html`。

## 常見錯誤
| 錯誤 | 正確 |
|---|---|
| 寫 `[[頁名]]` | `[頁名](../concepts/xxx.md)` |
| 手動在頁尾加「相關頁面」或「被引用」 | 只寫內文，跑程式 |
| 寫「相關：A、B、C」 | 寫成一句話說明為什麼相關 |
| HTML 的連結不對就去改 HTML 或模仿 HTML 重寫 | 改 Markdown 內文，重新匯出 |
| 把清單裡的「A 連到 B」當成 A 同意 B | 回頭讀兩頁內文 |
| 匯出 HTML 到 `wiki/` 裡面 | 匯出到 Wiki 資料夾以外 |
