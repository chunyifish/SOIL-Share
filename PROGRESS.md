# PROGRESS.md — 專案進度紀錄

- **更新日期**：2026-12-26
- **目前狀態**：**SOIL Share** `v1.0.1` 已上線 GitHub；已完成圖解使用說明書 [docs/USER-GUIDE.md](docs/USER-GUIDE.md) 與 9 張去識別化實際軟體截圖（`docs/screenshots/`），並同步升級 `README.md`（待確認是否推送文件更新至 GitHub）。

## 已完成
- 盤點根目錄與 `ui/` 既有檔案：`app.py`、`r2_client.py`、`student_page.py`、`ui/index.html`、`test_classdrop.py`、`ClassDropR2.pyw`、`啟動課堂快傳.bat`、`README.md`。
- 執行 `python -m unittest test_classdrop.py -v` 查核現況：**7/7 測試通過**（耗時 0.549s）。
  - 涵蓋：R2 URI 編碼與 `Content-Disposition` 中文檔名處理、預簽章網址與公開網址格式、取件碼 token 雜湊一致性、學員端 HTML 與 `manifest.json` 產生、本機伺服器首頁／`/api/state`／拖放上傳 `/api/upload-dropped`／移除項目 `/api/staged/remove`。
- 檢查原始碼未發現未處理的 `TODO`/`FIXME`/`XXX`/`HACK` 標記。
- 補齊 Codex 專案追蹤文件：`AGENTS.md`、`TODO.md`、`PROGRESS.md`，並更新 `README.md` 補充 `test_classdrop.py`、命令列參數、本機資料路徑與專案管理文件說明。
- 將對外顯示名稱由 `ClassDrop R2` 更名為 **`SOIL Share`**：更新 `app.py`（說明、啟動訊息、暫存前綴、`User-Agent`）、`ui/index.html`（頁面標題、品牌標題、儲存桶範例）、`student_page.py`（頁面標題）、`test_classdrop.py` 與各份說明文件；重新執行 `python -m unittest test_classdrop.py -v` 確認 7/7 通過。
- 參照同系列專案（`SOIL Wall`、`SOIL Sign`、`SOIL Meet`、`SOIL Class`）完成品牌視覺延續：
  - 新增 [ui/soil-share-icon.svg](ui/soil-share-icon.svg) 與 [ui/soil-share-logo.svg](ui/soil-share-logo.svg)（沿用 SOIL 雙色葉芽標誌 `#0E6135` / `#7CB33B`，右側搭配上傳分享箭頭與底座圖形，字標延用 `SOIL` 襯線向量路徑與 `#4A3F35` `Share` 字樣）。
  - `app.py` 新增 `/soil-share-icon.svg` 與 `/soil-share-logo.svg` 靜態 SVG 路由。
  - `ui/index.html` 全面改為 SOIL 淺色森林綠系（`#f5f9f7`、`#0E6135`、`#7CB33B`、`#4A3F35`、`#e3f1ea`、`#d6e2db`、`#962d12`），更新 Favicon、頂部橫式 Logo 與深森林綠投影模式（含白底 Logo 牌、`#a6f4ba` 標題、`#b6f171` 取件碼）。
  - `student_page.py` 同步導入 SOIL 配色與內嵌 SVG 圖示／Favicon，維持單檔上傳 R2 即可獨立顯示。
  - `test_classdrop.py` 補上 SVG 靜態路由檢查（7/7 OK）。
- 透過瀏覽器於 Cloudflare 後台完成 R2 前置設定（**未動到既有其他專案儲存桶，也未將真實 Account ID 或金鑰寫入專案檔案**）：
  - 建立專用儲存桶 `soil-share-files`（預設位置 Automatic → APAC、Standard 儲存類型）。
  - 開啟 `R2.dev` 公開存取網址。
  - 建立並驗證 `Object Lifecycle Rules`：`soil-share-auto-expire`（前綴 `s/`、1 天後自動刪除，狀態 `Enabled`）。
  - 使用者已自行點擊建立完成專屬 R2 API Token（名稱 `SOIL Share`、權限 `Object Read & Write`、僅限 `soil-share-files`；未經 AI 讀取或記錄任何金鑰）。
- 使用者實測 `SOIL Share` 回報「測試沒問題」（由截圖可見學員下載頁標題 `課堂教材下載 — SOIL Share` 與 R2 公開網址運作正常），但反映 TinyURL 短網址會出現含廣告與 8 秒倒數的 Preview 過渡畫面。
- 新增並部署輕量 Cloudflare Worker（[worker/index.js](worker/index.js)）至 `soil-share`（綁定 R2 `BUCKET` → `soil-share-files`），支援 `GET /<代碼>` 轉址至 `/<代碼>/` 直讀 `s/<代碼>/index.html`、大檔 `Range` 串流、`HEAD`、中文已結束 404 頁與 `/s/<代碼>/...` 相容路由；線上已驗證 `GET /` 回傳 `200`（`SOIL Share Worker is running.`）與不存在代碼回傳 `404` 中文提示頁。
- 更新 `app.py` 與 `ui/index.html`：當 `public_base_url` 非 `*.r2.dev` / `*.r2.cloudflarestorage.com` 時，直接產生 `<worker>/<session_id>` 並跳過 TinyURL / `is.gd`；同時修正右側「自動產生短網址」核取方塊「字）」單字換行瑕疵。
- 執行 `python -m unittest test_classdrop.py -v`：**13/13 通過**，`node --check worker/index.js` 語法檢查通過。
- 使用者切換第 5 欄為 `soil-share` Worker 網址後**實機複測成功**：截圖確認多檔上傳（`supabase.docx` + `SOIL-Class-Portable-0.6.1.exe`，共 96.8 MB）直接透過 Worker 零廣告短網址開啟 SOIL Share 學員下載頁，品牌圖示、色彩與「全部打包下載」按鈕顯示皆正常。
- 新增零依賴 [setup_code.py](setup_code.py) 與 `app.py` 端點 `/api/config/export-code`、`/api/config/import-code`：支援明碼設定碼 `SOILSHARE1.`、密碼加密設定碼 `SOILSHARE1E.`（PBKDF2-HMAC-SHA256 200,000 次 + HMAC-SHA256 CTR + Encrypt-then-MAC）與直接貼上 `config.json`，套用時自動存檔並測試 R2 連線；`ui/index.html` 同步加入快速匯入卡片與可折疊匯出區塊（並補充 24H 規則權限說明）。
- 更新 `app.py` 支援 PyInstaller 單檔執行（`sys._MEIPASS` 定位 `ui/`、`sys.stdout is None` 防護），產生多尺寸圖示 `assets/soil-share.ico`，並以 PyInstaller 6.22.3（僅作為建置期工具，程式執行期仍零外部依賴）打包 **`outputs/SOIL-Share-Portable.exe`（12.7 MB）**；煙霧測試驗證首頁、SVG 圖示、`/api/state` 與 `/api/config/export-code` 皆正常，且執行檔內不含任何個人金鑰。
- 執行 `python -m unittest test_classdrop.py -v`：**17/17 通過**（0.793s）。
- 透過 **Google Stitch** 建立專案 `SOIL Share｜課堂雲端快傳（極簡改版）`（設計系統 `SOIL Share Minimal Botanical`），下載並參考設計稿（`.stitch/designs/soil-share-main.html` / `.png`）完成**零外部 CDN** 極簡風改版：
  - `ui/index.html`：改為無巢狀外框的雙欄極簡配置、底線式表單、極細分隔線檔案清單、單線條 SVG 圖示（移除所有 Emoji）、單行顯示的 Worker 短網址與複製圖示按鈕、明亮極簡風投影模式，以及緊湊免捲動的設定彈窗（保留所有功能與 ID）。
  - `student_page.py`：同步改為相同極簡植栽風，維持單檔上傳 R2 即可獨立顯示。
  - 使用 Playwright 實際截圖檢查主畫面、設定彈窗、投影模式與學員端，並修正網址換行與設定彈窗高度裁切細節。
- 執行 `python -m unittest test_classdrop.py -v`：**18/18 通過**（0.813s）。
- 精簡緊湊化設定彈窗（`ui/index.html`）：寬度調至 `600px`、`Account ID` 與「儲存桶名稱」改為並排，縮短提示文案並收斂間距；Playwright 實測 `1080×720` 下「▸ 產生設定碼」**收合（560px）與展開（663px）皆免捲動**。
- 將本機資料目錄由 `%LOCALAPPDATA%\ClassDropR2\` 改為 **`%LOCALAPPDATA%\SOILShare\`**（[app.py](app.py)），並內建單次自動遷移機制（`_migrate_legacy_data`：若新目錄尚無 `config.json` / `sessions.json` 會自動從舊目錄複製，絕不覆蓋新檔）；同步優化設定碼密碼欄提示為選填，更新 `README.md`、`AGENTS.md` 與單元測試。
- 排查發現 6 個殘留背景程序（4 個舊版 `ClassDropR2.pyw` 的 `pythonw.exe` + 2 個 `SOIL-Share-Portable.exe`），原因為關閉 Edge/Chrome App 視窗時不會自動終止本機 HTTP 伺服器；已全數清除。
- 新增視窗生命週期自動收尾機制（`app.py` 的 `_LifecycleMonitor` watchdog + `/api/heartbeat` + `/api/window-close`，搭配 `ui/index.html` 的心跳與 `pagehide sendBeacon`；關視窗約 3 秒自動結束，F5 重整不會誤關，`--no-browser` 模式不受影響）。
- 同步完成主版面閒置／進行中對稱優化（`1020×660` 預設視窗、頂部對齊、雙欄像素切齊、右側 `.panel-card`、巢狀 `#f6f8f7` 分享中區塊、0 檔時柔和停用「開始分享」）。
- 執行 `python -m unittest test_classdrop.py -v`：**20/20 通過**（1.327s）；重打包 **`outputs/SOIL-Share-Portable.exe`（12.7 MB）** 並通過煙霧測試。
- 實作 **Worker 固定入口自動跳轉**（[worker/index.js](worker/index.js)、[app.py](app.py)、[ui/index.html](ui/index.html)）：開始／更新分享時寫入 `s/latest.json`，停止並清除時一併刪除；訪問根路徑 `/` 即時 `302`（`no-store`）跳轉至目前場次，無進行中分享時顯示極簡中文狀態頁；老師端與投影大字模式改以固定入口為主顯示（底下小字保留 `/<代碼>` 直連連結）。已重新部署至 Cloudflare（版本 `4297d03e`），驗證 `/health` 與 `/` 狀態頁正常，**`test_classdrop.py` 21/21 通過**（1.296s），並重打包驗證最新 **`outputs/SOIL-Share-Portable.exe`**。
- 參照 `SOIL Class` / `SOIL Meet` 說明書格式，以 Playwright 實際渲染並擷取 **9 張去識別化真實截圖**（`docs/screenshots/`：`01-teacher-idle.png` ～ `09-worker-idle.png`，全數使用示範資料 `soil-share.example.workers.dev` 與假金鑰），撰寫完整圖解使用說明書 [docs/USER-GUIDE.md](docs/USER-GUIDE.md)，並升級 [README.md](README.md) 加入置中 Logo、Release 下載連結與三格畫面預覽。

## 進行中
- 無進行中的程式碼修改任務。

## 重要決策
- 保留既有 `README.md` 完整內容與專案結構，僅做索引與啟動細節增補。
- 因目前尚無外部來源文件、設計素材或打包交付物，暫不建立空的 `materials/`、`assets/`、`outputs/` 資料夾，待有實際用途時再新增；既有 `ui/` 目錄已於 `README.md` 與 `AGENTS.md` 說明用途。
- 已完成 Google Stitch 極簡改版、Worker 短網址、設定碼與 `SOIL-Share-Portable.exe`；後續可視需求評估補齊更多單元測試與老師端圖文說明。
- 更名為 `SOIL Share` 時，為避免影響既有設定檔、桌面捷徑、R2 生命週期規則與進行中的取件碼連結，刻意保留 `%LOCALAPPDATA%\ClassDropR2\`、`ClassDropR2.pyw`、`啟動課堂快傳.bat`、`test_classdrop.py`、`classdrop-auto-expire` 規則 ID 與 `classdrop:` 取件碼雜湊前綴。

## 未完成或阻礙／待確認
- **`SOIL-Share-Portable.exe` 尚未在無 Python 的另一台電腦實測**：本機已通過啟動與 API 煙霧測試，建議之後雙擊確認 GUI 視窗與工作列圖示，並拿至另一台電腦實測設定碼匯入。
- **品牌 Logo 與畫面尚未經實機瀏覽器目視確認**：`ui/soil-share-logo.svg` 中的 `Share` 文字與投影模式／學員頁視覺配置建議實際雙擊啟動檢視微調（如字距與邊界留白）。
- 已建立 `.gitignore` 並初始化 Git（`main`），排除 `__pycache__/`、`.data/`、`debug.log`、`.stitch/` 與 `outputs/*.exe`（免安裝單檔改由 GitHub Release `v1.0.0` 發布），推送至 `chunyifish/SOIL-Share`（Public）。

## 下一步建議
**雙擊實測 `outputs/SOIL-Share-Portable.exe` 與一鍵設定碼匯出／匯入流程。**
- 具體做法：開啟現有設定 →「📤 產生設定碼」（建議加保護密碼），再用 `SOIL-Share-Portable.exe` 確認無黑框啟動與「⚡ 快速匯入」運作順暢。
- 選做：確認無誤後可關閉 Cloudflare `r2.dev` 公開存取，或將單檔 `.exe` 給少量進階夥伴並各自搭配其設定碼／R2 帳號。
