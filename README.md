# llm-wiki-tools

LLM Wiki 的工具與範本：用 VS Code 編輯 Markdown，AI 照規則寫知識頁，Python 程式產生每頁的正向／反向連結，並匯出離線、唯讀的 HTML（檔案樹、關係圖、反向連結、搜尋）。只用 Python 標準函式庫，不連網。

> **這個 repo 只放工具和通用範本，不放任何人的知識內容。**
> 拿去用時，請把它**下載或複製成你自己的資料夾／私人 repo**，你的 Wiki 內容只放在那裡。**不要把自己的 Wiki 內容提交或推送回這個公開 repo。**

授權：MIT（見 `LICENSE`）。

## 開始使用

- 不用 Git：在 GitHub 頁面按 **Code → Download ZIP**，解壓縮後用 VS Code 開啟資料夾。
- 用 Git：clone 之後，把 `origin` 改成你自己的私人 repo，或直接刪掉 `.git` 重新建立，避免誤推回這裡。

---


用 VS Code 編輯 Markdown，AI（例如 DeepSeek）照 `AGENTS.md` 寫頁面，Python 程式負責「相關頁面」連結和離線 HTML。程式只用 Python 標準函式庫，不用安裝套件、不連網。

## 裡面有什麼

| 檔案 | 用途 |
|---|---|
| `AGENTS.md` | 給 AI 的規則（作用等同 skill）。AI 開工先讀這份 |
| `給DeepSeek的開場說明.md` | DeepSeek 不會自己讀 AGENTS.md 時（例如網頁聊天），開新對話貼這段 |
| `tools/wiki_links.py` | 更新每頁底部的「相關頁面」（互相／連出／被引用），檢查壞連結；匯出 HTML |
| `tools/wiki_html.py`、`tools/wiki_html_template.html` | HTML 匯出用（檔案樹、關係圖、反向連結、局部關係圖、搜尋） |
| `tools/convert_wikilinks.py` | 搬家用：把舊 Wiki 的 `[[ ]]` 換成標準連結 |
| `.vscode/tasks.json` | VS Code 一鍵執行上面的指令 |
| `docs/設計理念.md` | 每個設計為什麼這樣做（含「為什麼轉 HTML 時要先濾掉相關頁面清單」）。改規則或程式前先讀 |
| `skills/llm-wiki-maintainer/SKILL.md` | 給支援 skill 的 AI 工具用；不支援的話，它的內容和 AGENTS.md 一致 |
| `prompts/` | 收錄、健檢、搬家三個常用 prompt 範本 |
| `範例成品/index.html` | 用範例頁面匯出的 HTML，雙擊看成品長相（給人看，不是給 AI 模仿的） |
| `wiki/` | 範例頁面（可刪），示範格式 |
| `raw/` | 放原始資料 |

## 需要

- Python 3.8 以上（已在 3.11、3.13 測過）（Windows 指令用 `python`，Mac／Linux 用 `python3`）。確認：`python --version`
- VS Code。Markdown 預覽：`Ctrl+Shift+V`（頁面裡的連結可以直接點）。
- Git 不是必要的；有 Git 時 HTML 頁腳會顯示分支和 commit，沒有時顯示「? @ ?」。

## 日常用法

1. 用 VS Code 開這個資料夾（檔案 → 開啟資料夾）。
2. AI 寫完或你改完 `wiki/` 之後，執行更新與檢查：
   - VS Code：`Ctrl+Shift+B`（預設工作「Wiki：更新連結並檢查」）
   - 或在終端機：
     ```
     python tools/wiki_links.py
     python tools/wiki_links.py --check
     ```
   - 第二行最後一行顯示「過期 0、壞連結 0」才算完成。
3. 要看 HTML 版：VS Code「終端機 → 執行工作 → Wiki：匯出 HTML」，或
   ```
   python tools/wiki_links.py --export-html ../llm-wiki-html
   ```
   再雙擊 `../llm-wiki-html/index.html`。匯出資料夾不能放在 Wiki 資料夾裡面；同一個匯出資料夾可以重複覆蓋。

## 從 DeepSeek 現有的 Wiki 搬過來

1. 先備份舊 Wiki 整個資料夾。
2. 把舊頁面放進 `wiki/` 對應的子資料夾（概念 `concepts/`、人物工具產品 `entities/`、原始資料的摘要 `sources/`、結論 `analyses/`），檔名改成小寫英文加連字號，每頁第一行是 `# 標題`。
3. 舊頁面用 `[[ ]]` 連結的話：
   ```
   python tools/convert_wikilinks.py          # 先試算，看會改哪些、哪些找不到
   python tools/convert_wikilinks.py --apply  # 確認後才改檔
   ```
   找不到或對到多頁的會列出來，請 AI 或你手動改。
4. 寫好 `wiki/index.md`（目錄）和 `wiki/overview.md` 的「## 目前的主題」。
5. 執行更新與檢查，直到「壞連結 0」。

## 給 DeepSeek

- 能讀寫檔案的工具（VS Code 擴充套件、OpenCode 等）：讓它開這個資料夾，說「先讀 AGENTS.md 再開始」。
- 網頁聊天：開新對話先貼 `給DeepSeek的開場說明.md`，再貼要整理的資料；它寫好的頁面由你存進 `wiki/`，再執行更新與檢查。

## 注意

- `tools/` 的程式不要讓 AI 改寫；有問題記下錯誤訊息再處理。
- 每頁底部的「相關頁面（自動產生）」不要手改，改內文再重跑程式。
