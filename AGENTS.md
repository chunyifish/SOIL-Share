# AGENTS.md — 專案工作規範

本文件記錄本專案目前已知的技術架構、文件維護方式與驗證原則。未經使用者確認的事項不寫為強制規定。

## 語言與文件
- 專案文件、介面文字與交付說明預設使用**臺灣繁體中文**（除非使用者另有指定）。
- 開工前先檢視 `README.md`、`AGENTS.md`、`PROGRESS.md`、`TODO.md`；收工時同步更新 `PROGRESS.md` 與 `TODO.md`。

## 專案技術基準
- **專案名稱／目錄**：產品名稱與目錄皆為 `SOIL Share`（目錄 `20261226 SOIL Share`）；本機資料目錄為 `%LOCALAPPDATA%\SOILShare\`（自動單次遷移舊路徑 `ClassDropR2\`）。啟動檔 `ClassDropR2.pyw`、`啟動課堂快傳.bat`、測試檔 `test_classdrop.py` 與 R2/PIN 內部識別字串暫維持原名以維持相容。
- **零外部套件依賴**：維持僅使用 Python 3 標準函式庫（免 `pip install`）。除非使用者明確要求，勿引入第三方相依套件。
- **執行環境**：以 Windows 桌面使用為主，透過 Edge / Chrome App 模式開啟本機 `127.0.0.1` 介面；啟動入口為 `啟動課堂快傳.bat`、`ClassDropR2.pyw` 或 `python app.py`。
- **資料與憑證安全**：
  - Cloudflare R2 金鑰與未清除的分享紀錄僅存放於 `%LOCALAPPDATA%\SOILShare\`（備援為 `.data\`），勿將真實金鑰、Account ID 或 Token 寫入程式碼、測試檔或文件中。
  - 儲存庫已配置 `.gitignore`（排除 `__pycache__/`、`.data/`、`debug.log`、`.stitch/`、`outputs/*.exe` 等本機檔案與打包二進位檔）。

## 目錄與檔案維護
- `ui/`：老師端操作介面前端頁面與 SVG 品牌資源。
- `assets/`：應用程式圖示素材（`soil-share.ico`、`soil-share-icon-256.png`）。
- `outputs/`：打包交付物（`SOIL-Share-Portable.exe`，不得內嵌真實金鑰或設定檔）。
- `worker/`：Cloudflare Worker 程式（`worker/index.js`）。
- 暫未建立 `materials/`；待實際有來源參考資料時再新增。

## 測試與交付要求
- 修改 `app.py`、`r2_client.py`、`student_page.py` 或 `ui/index.html` 後，應執行現有自動化測試確認未破壞核心功能：
  ```powershell
  python -m unittest test_classdrop.py -v
  ```
- 涉及真實 Cloudflare R2 連線、上傳、預簽章下載、短網址、24H 自動過期規則或刪除清理的變更，若環境無法連網或尚未設定金鑰，必須在回覆與 `PROGRESS.md` 中明確標註「尚未實機驗證」。
- 遠端儲存庫為 `https://github.com/chunyifish/SOIL-Share`（Public）；免安裝單檔 `outputs/SOIL-Share-Portable.exe` 透過 GitHub Releases 發布，不納入 Git 追蹤。
