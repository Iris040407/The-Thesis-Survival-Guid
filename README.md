# 論文養成圖鑑 (Paperdex)

純 HTML 單檔網頁應用：上傳英文論文 PDF 後，**左欄完整保留原論文 PDF 格式與排版**，**右欄同步顯示繁體中文翻譯**，並支援重點擷取、專有名詞術語表與 Obsidian Markdown Wiki 匯出。

- **專案介紹影片（YouTube 1 分 53 秒 Demo）**：https://youtu.be/rkOTs4f58CQ
- **線上網頁首頁**：https://iris040407.github.io/The-Thesis-Survival-Guid/

## 功能特色
- **原貌 PDF 左欄對照**：使用 `pdf.js` 直接渲染原論文 PDF 頁面（雙欄排版、圖表、公式、字體完全保留），並支援翻頁、縮放與文字選取。
- **右欄繁體中文翻譯**：依頁面對齊段落編號（`P1`、`P2`…），支援單頁翻譯與全文翻譯、斷線／流量限制自動重試與術語沿用。
- **我的圖鑑與 Wiki 匯出**：擷取研究問題、方法、資料集、結果與限制（附段落編號跳轉），可匯出成 Obsidian 相容的 `wiki/` Markdown 壓縮檔或 JSON 備份。
- **零後端、隱私安全**：直接用瀏覽器開啟 `index.html` 即可使用；Groq API 金鑰僅存於當前分頁 `sessionStorage`，關閉分頁即清除。

## 使用手冊與相關文件
- 完整操作教學與 Q&A 請見：[USER_GUIDE.md](USER_GUIDE.md)
- 生成式 AI 協作紀錄與技術理解報告：[AI_COLLABORATION.md](AI_COLLABORATION.md)

## 使用方式
1. 直接雙擊打開 `index.html`（或部署到 GitHub Pages）。
2. 在「首頁」選擇 AI 服務商（支援 **Groq**、**Google Gemini**、**OpenAI**、**OpenRouter** 或自訂 OpenAI 相容端點），並貼上一組或多組 API 金鑰（多組可於遇到流量限制時自動輪替；金鑰僅存於當前分頁 `sessionStorage`，關閉即清除）。
3. 拖曳上傳英文論文 `.pdf`（或貼上純文字），即可在「對照閱讀」開始閱讀與翻譯。
