# 論文養成圖鑑 (Paperdex)

一個幫助研究生閱讀英文論文的網頁應用：上傳英文論文 PDF（或貼上純文字），逐段中英對照閱讀，並逐步累積成 Markdown 格式的個人知識圖鑑。

---

## 功能特色

- **雙欄 PDF 解析與段落編號**：使用 PyMuPDF 讀取 PDF，支援雙欄排版順序，自動略過頁首、頁尾與參考文獻，並為每段加上固定編號（`P1`、`P2`…）。也保留「貼上純文字」作為備援。
- **分節中英對照與快取**：左欄英文、右欄繁體中文，按章節翻譯並將結果快取到檔案，重啟後不需重翻；若 AI 回傳有缺漏段落會自動補翻對齊。
- **可編輯術語表**：自動整理論文專有名詞與簡短解釋，支援手動修改譯名，後續翻譯會沿用指定譯名。
- **LLM Wiki 圖鑑（開發中）**：將論文重點收進 `wiki/papers/`、建立並合併 `wiki/concepts/` 概念頁，並支援圖鑑瀏覽與出處問答。

---

## 介面截圖與示範影片

### 畫面截圖（預留位置）

> 之後可將截圖放到 `docs/` 資料夾並更新下方連結：

- **對照閱讀畫面**：`![對照閱讀畫面](docs/screenshot-reading.png)`
- **我的圖鑑畫面**：`![我的圖鑑畫面](docs/screenshot-wiki.png)`

### 示範影片（預留位置）

> 之後可貼上 YouTube / Loom 連結或 GIF 路徑：
>
> - 示範影片連結：（待補）

---

## 安裝方式

需要 **Python 3.10 以上版本**。

1. 下載或複製本專案：
   ```bash
   git clone <你的-GitHub-Repo-網址>
   cd "The Thesis Survival Guid"
   ```

2. 安裝相依套件：
   ```bash
   pip install -r requirements.txt
   ```

---

## 環境變數設定

本專案不會在程式碼中寫入任何 API 金鑰，請透過環境變數設定：

| 變數名稱 | 說明 | 預設值 |
| --- | --- | --- |
| `GROQ_API_KEY` | Groq API 金鑰（必填） | 無 |
| `GROQ_MODEL` | 使用的模型名稱 | `openai/gpt-oss-20b` |
| `WIKI_DIR` | Wiki 與快取儲存資料夾 | `./wiki` |

你可以參考 `.env.example`，或在 Windows PowerShell 直接設定：

```powershell
$env:GROQ_API_KEY="你的_GROQ_API_金鑰"
```

---

## 啟動方式

在專案根目錄執行：

```bash
python app.py
```

啟動後，終端機會顯示本機網址（預設為 `http://127.0.0.1:7860`），用瀏覽器開啟即可使用。
