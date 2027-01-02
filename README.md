# SOIL Share — 課堂雲端快傳

<p align="center">
  <img src="ui/soil-share-logo.svg" alt="SOIL Share Logo" width="300" />
</p>

> **下載與說明**：[GitHub Releases 下載免安裝版 (v1.0.2)](https://github.com/chunyifish/SOIL-Share/releases/latest) ｜ [完整真實截圖使用說明書](docs/USER-GUIDE.md)

專為教學現場設計的 Windows 桌面檔案分享工具，延續 SOIL 系列極簡視覺風格，解決傳統 HFS 必須「同一個區網」才能分享的限制。  
檔案只需由老師電腦上傳 **1 次** 至 Cloudflare R2，即可讓 **100 位以上學員**（不論連教室 Wi-Fi、手機熱點還是遠端網路）直接透過瀏覽器高速下載，下課按停止分享即自動清除雲端檔案。

## 畫面預覽（實際軟體截圖）

| 老師端分享中（固定入口短網址） | 投影大字模式 | 學員端下載頁 |
| --- | --- | --- |
| ![老師端分享中畫面](docs/screenshots/02-teacher-active.png) | ![投影大字模式](docs/screenshots/03-teacher-projector.png) | ![學員端下載頁](docs/screenshots/08-student-download.png) |

> 更多設定流程（3 分頁設定視窗、取件碼輸入頁、Worker 閒置狀態頁）請見 [完整圖解使用說明書](docs/USER-GUIDE.md)。

## 系統架構

![SOIL Share 課堂雲端快傳系統架構](docs/architecture.png)

## 特色功能
- **零外部套件依賴**：僅使用 Python 3 標準函式庫，免 `pip install`，雙擊即可開啟獨立桌面視窗。
- **專為電腦學員設計**：
  - 支援單檔下載與**一鍵全部打包下載 (ZIP)**（零 CPU 負擔打包）。
  - **一鍵複製連結**、**自動產生短網址**、**離線純 SVG QR Code（支援下載圖檔）**、**全螢幕投影大字與 QR Code 模式**（方便電腦與手機／平板學員快速存取）。
  - 支援選填 **4 位數課堂取件碼** 保護。
- **安全與防呆**：
  - 按「停止分享並清除」會立即刪除 R2 上的所有本次教材檔案，連結立刻失效。
  - 內建「**啟用 24H 自動過期防呆**」按鈕，就算電腦突然斷電或忘記按停止，隔天也會自動清除殘留檔案。
  - 下次啟動時若偵測到上次未清除的分享，會主動提示一鍵清理。

---

## 快速啟動
1. 直接雙擊資料夾內的 **`啟動課堂快傳.bat`**（或在終端機執行 `python app.py`）。
   - 支援命令列參數：`--port <埠號>`（預設 `18765`）、`--no-browser`（僅啟動本機伺服器，不自動開啟視窗）。
   - 設定檔與未清除分享紀錄會儲存在 `%LOCALAPPDATA%\SOILShare\`（內含 `config.json`、`sessions.json`；啟動時若偵測到舊路徑 `%LOCALAPPDATA%\ClassDropR2\` 且新路徑尚無設定檔，會自動複製遷移過去）；若無法使用則退回專案下的 `.data\`。
2. 第一次使用時，點右上角 **「⚙ R2 設定」** 填入 Cloudflare R2 金鑰並按「儲存設定」。

---

## 第一次設定 Cloudflare R2（約 3 分鐘，永久免費額度內 \$0）

1. **登入 Cloudflare**：前往 [dash.cloudflare.com](https://dash.cloudflare.com) 登入後，左側選單點 **R2 Object Storage**（首次啟用需綁定信用卡或 PayPal 驗證，每月 10 GB 空間與下載流量免費）。
2. **建立儲存桶（Bucket）**：
   - 點 **Create bucket**，名稱例如輸入 `soil-share-files`，點建立。
3. **開啟公開存取網址（強烈建議）**：
   - 進入剛建立的 Bucket → **Settings** → **Public Access** → 點 **Allow Access** 啟用 `R2.dev subdomain`。
   - 複製產生的網址（格式類似 `https://pub-xxxxxxxxxxxxxxxx.r2.dev`）。
4. **建立 API 金鑰**：
   - 回到 **R2 Object Storage** 主頁 → 右側記下您的 **Account ID**。
   - 點 **Manage R2 API Tokens** → **Create API token**：
     - 權限（Permissions）選 **Object Read & Write**（或 Admin Read & Write，若要一鍵套用 24H 自動過期規則建議選 Admin Read & Write）。
     - 範圍（Specify bucket）選剛建立的 `soil-share-files`。
   - 建立後複製 **Access Key ID** 與 **Secret Access Key**。
5. **貼回 SOIL Share**：
   - 開啟軟體右上角 **「⚙ R2 設定」**，貼上 5 個欄位（若已部署 `worker/index.js`，第 5 欄「短網址 Worker / 公開存取網址」填入您的 `https://soil-share.<您的子網域>.workers.dev`，即可直接產生零廣告短網址並繞過 `r2.dev` 速率限制）→ 按 **「測試連線」** 確認成功 → 確認 24H 自動過期規則已啟用 → 按 **「儲存設定」**，完成！

---

- **快速一鍵設定碼（換電腦／給少量進階夥伴）**：
  - 在已設定好的電腦打開 **「⚙ R2 設定」** → 展開下方 **「📤 產生設定碼」** → 填入**保護密碼**（建議填寫）→ 按 **「產生並複製設定碼」**，取得 `SOILSHARE1E...`。
  - 到新電腦開啟 **`SOIL-Share-Portable.exe`** → **「⚙ R2 設定」** → 在最上方 **「⚡ 快速匯入」** 貼上設定碼與保護密碼 → 按 **「套用並測試連線」** 即可自動填妥 5 個欄位並儲存！
  - 亦支援未加密個人用 `SOILSHARE1...` 或直接貼上 `config.json` 內容。
  - **免安裝單檔版**：可直接複製 [outputs/SOIL-Share-Portable.exe](outputs/SOIL-Share-Portable.exe)（12.7 MB，不含任何金鑰，免裝 Python）。

## 專案檔案說明
- `app.py`：主程式（本機桌面伺服器、檔案打包、上傳進度管理與 Edge App 視窗啟動器；支援 PyInstaller 單檔執行）
- `r2_client.py`：零依賴 Cloudflare R2（AWS SigV4）客戶端，支援串流上傳進度、批次刪除、預簽章網址與生命週期規則
- `setup_code.py`：零依賴設定碼編解碼器（支援 `SOILSHARE1.`、`SOILSHARE1E.` PBKDF2-HMAC-SHA256 加密設定碼與 JSON 匯入）
- `student_page.py`：動態產生學員端下載網頁 `index.html` 與 `manifest.json`（含取件碼雜湊路徑保護）
- `ui/`：老師端介面與品牌資源資料夾，內含 `ui/index.html`（操作介面與投影大字模式）、`ui/soil-share-logo.svg`、`ui/soil-share-icon.svg`（延續 SOIL 系列 `#0E6135` / `#7CB33B` / `#4A3F35` 視覺識別）
- `docs/`：圖解使用說明書（`docs/USER-GUIDE.md`）與去識別化實際軟體截圖（`docs/screenshots/`）
- `assets/`：應用程式圖示資源（`soil-share.ico`、`soil-share-icon-256.png`）
- `outputs/`：打包交付物（`SOIL-Share-Portable.exe`，不含任何個人金鑰或設定檔）
- `worker/`：輕量 Cloudflare Worker（`worker/index.js`），直接綁定 R2 儲存桶 `BUCKET` 提供固定入口自動跳轉（`/` → `s/latest.json` 目前場次）、零廣告短網址（`/<代碼>`）、大檔 `Range` 串流、健康檢查 `/health` 與極簡中文狀態頁
- `test_classdrop.py`：自動化單元測試（SigV4 網址與編碼、學員端頁面、設定碼加密／驗證、短網址優先／備援與 Worker 直連短網址、本機伺服器 API）
- `啟動課堂快傳.bat` / `ClassDropR2.pyw`：Windows 無黑框快速啟動捷徑
- `AGENTS.md` / `TODO.md` / `PROGRESS.md`：專案工作規範、待辦事項與進度紀錄

## 資料夾說明與測試
- 既有前端目錄為 `ui/`，圖示素材目錄為 `assets/`，單檔打包交付目錄為 `outputs/`；目前尚無外部來源參考文件，暫未建立 `materials/`。
- 執行測試：
  ```powershell
  python -m unittest test_classdrop.py -v
  ```
