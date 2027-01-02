# PROGRESS.md — 專案進度紀錄

- **更新日期**：2027-01-02
- **目前狀態**：**SOIL Share** 已新增**離線純 SVG QR Code** 功能（老師端分享中卡片＋全螢幕投影大字模式＋一鍵下載 `.svg`），維持零外部套件依賴；單元測試 **23/23 通過**；已重新打包 `outputs/SOIL-Share-Portable.exe`（12.7 MB）並同步至桌面 `AI Tools\SOIL Share\`。Cloudflare `soil-share` Worker 維持版本 `4297d03e`。尚待手機實機掃描 QR Code 與 v1.0.1 端對端驗收確認。

## 本輪完成：離線純 SVG QR Code 手機掃碼存取（2027-01-02）
- **零依賴 QR Code 產生模組（`qr_code.py`）**：
  - 純 Python 標準函式庫實作 ISO/IEC 18004（UTF-8 Byte 模式、ECC Level M 容錯、自動適配 Version 1–20 含超長預簽章網址自動降級 Level L、8-Mask 最佳評分、4-module 留白靜音區），輸出精簡單一路徑 `<svg>`。
- **本機 API 與前端整合（`app.py`、`ui/index.html`）**：
  - 新增 `GET /api/qr.svg?data=...`（未帶參數自動取目前分享中連結；`download=1` 觸發下載 `soil-share-qr.svg`）。
  - 老師端「分享中」卡片直接顯示 QR Code（點擊可放大進入投影模式）與「下載 QR 圖檔」按鈕。
  - 「投影大字」全螢幕模式加入大尺寸高對比 QR Code 白底圓角卡片，方便教室前後排手機／平板零打字掃碼。
- **測試與打包**：
  - `test_classdrop.py` 擴充 ISO/IEC 18004 反向解碼往返測試（含 Format BCH、Reed-Solomon 糾錯驗證、中文路徑與長網址）與 `/api/qr.svg` 端點測試，**23/23 通過**。
  - 重新打包 `outputs/SOIL-Share-Portable.exe`（12.7 MB）並同步複製至 `C:\Users\User\Desktop\AI Tools\SOIL Share\SOIL-Share-Portable.exe`；尚未實機以手機掃描驗證。

## 前次完成：SOIL 課堂百寶箱視覺素材與系列整理（2026-12-26）
- **Notion 網頁橫幅圖（含官方太極新芽 Logo）**：
  - `media/outputs/SOIL-Series-Notion-Cover-1500x600.png`（`1500 × 600` / `5:2`，Notion 專用）
  - `media/outputs/SOIL-Series-Notion-Cover-16x9.jpg`（`1344 × 756` / `16:9` 完整寬版原圖）
- **6 款官方 Logo 統一規格（`media/outputs/soil-series-logos/`）**：
  - 依順序 `01-SOIL-Class` → `02-SOIL-Meet` → `03-SOIL-Record` → `04-SOIL-Share` → `05-SOIL-Wall` → `06-SOIL-Sign` 打包正牌 **SVG＋透明 PNG**。
  - 畫布全部統一為 **`1600 × 480`**、主體高度 **`360px`** 置中對齊（含對齊預覽 `SOIL-Logos-Size-Check.jpg`）。
- **6 張 Notion Gallery 卡片封面（雙版本，依同順序重排）**：
  - **版本 B（使用者選定｜純粹官方 Logo 主視覺）**：`media/outputs/notion-cards-logo/01-SOIL-Class.jpg` ～ `06-SOIL-Sign.jpg` 與 `SOIL-Cards-Logo-Preview-3x2.jpg`（`1344 × 756`，已標記 `01 / 06`～`06 / 06`）。
  - **版本 A（保留備用｜3D 日光層板＋原廠 Logo 銘牌）**：`media/outputs/notion-cards/01-SOIL-Class.jpg` ～ `06-SOIL-Sign.jpg` 與 `SOIL-Cards-Preview-3x2.jpg`（其中 `SOIL Record` 機身指示燈與 Logo 已換成正牌紅點 `#B54C3E`）。
- **GitHub 與本機資料夾命名統一（跨專案）**：
  - `chunyifish/screen-recorder` → **`chunyifish/SOIL-Record`**（本機真正的 `SCREEN RECORDER` 更名為 `C:\Codex_Projects\SOIL Record` 並更新 remote；舊網頁原型還原為 `20261116scrren recorder`）。
  - `chunyifish/codex-online-classroom-guide` → **`chunyifish/SOIL-Meet`**（本機 `20261201online meeting` 更名為 `20261201 SOIL Meet` 並更新 remote）。
  - `20261206 SOILPoint` → **`20261206 SOIL Class`**（同步更新本專案 `media/film/model.py` 參照路徑並驗證可載入 `moderngl`）。
  - `chunyifish/SOIL-Sign`：更新 GitHub Homepage 與簡介為 Cloudflare Workers 正式網址 `https://soil-sign.ntputec.workers.dev`。
- **桌面 `AI Tools` 發行檔分類整理**：
  - 於 `C:\Users\User\Desktop\AI Tools\` 依工具分資料夾存放：`SOIL Class\SOIL-Class-Plus-Portable-0.7.4.exe`、`SOIL Record\SOIL-Screen-Recorder-Portable-0.2.1-x64.zip`、`SOIL Record\SOIL-Screen-Recorder-Setup-0.2.1-x64.exe`、`SOIL Share\SOIL-Share-Portable.exe`（保留原有 `MinInterpreter\` 與 `SOIL Class\` 內容未動）。

## 本輪完成：Python 3D 亮點宣傳影片（2026-12-26）
- **風格對齊**：延續同系列 `SOIL Sign`（Python + ModernGL 3D 日光植栽教室、超採樣渲染、原創配樂、臺灣華語旁白與圓角深綠字幕膠囊），並保留 `SOIL Meet` / `SOIL Wall` 的痛點開場與片尾 GitHub QR Code 結構。
- **3D 建模與管線（`media/film/`）**：
  - `prep_assets.py`：透過 Playwright + Chrome 將 `ui/soil-share-logo.svg`、`ui/soil-share-icon.svg` 轉成高解析透明 PNG（`media/assets/`）。
  - `model.py`、`light.glsl`、`lens.glsl`、`studio.py`：純 Python 公尺制 3D 建模（日光窗光教室、雙筆電、手機、木紋與 4096px PCF 陰影、光學景深），並為 SOIL Share 客製雕塑 **3D 雲端中繼節點（雙發光軌道環＋立體上傳箭頭）與弧線飛翔檔案封包**。
  - `score.py`：NumPy + SciPy 合成原創 120 BPM 立體聲配樂與 UI 音效（拖檔、分享、雲端分發泛音、取件碼輸入、解鎖、ZIP 下載完成、停止清除）。
  - `voice/record.py`、`voice/mix.py`：Microsoft Edge TTS（`zh-TW-HsiaoChenNeural`）8 句臺灣華語旁白、配樂自動閃避混音與動態計算寬度的 `voice.ass` 圓角字幕膠囊（`edge-tts` 安裝於隔離的 `media/film/vendor/`，不影響主程式零依賴）。
- **成品交付物（`media/outputs/`）**：
  - `SOIL-Share-TW.mp4`（29.2 MB，1920×1080 / 24 fps / 40.00s / H.264 BT.709 + AAC 48kHz stereo，含旁白與字幕）
  - `SOIL-Share-Film.mp4`（30.1 MB，純配樂版，無旁白無字幕）
  - `SOIL-Share-cover.jpg`（254 KB，1920×1080 宣傳片封面圖，含可掃描 GitHub QR Code）
  - `SOIL-Share-TW.srt`（外掛 SRT 字幕檔）
- **驗證狀態**：已完成 `ffprobe` 規格檢查、9 宮格試拍圖檢查與成片 8 格抽格總覽（`media/film/frames/final_verify.jpg`），字幕寬度、字體清晰度、3D 雲端箭頭防穿模、畫面裁切皆已確認；音訊試聽與手機實機掃描片尾 QR Code 留待使用者人工最終確認。

## 前次完成事項與成果位置
- **品牌更名與視覺系統**：更名為 **SOIL Share**，延續同系列雙色葉芽標誌（`#0E6135` / `#7CB33B` / `#4A3F35`）；新增 `ui/soil-share-icon.svg`、`ui/soil-share-logo.svg`、`assets/soil-share.ico`、`assets/soil-share-icon-256.png`。
- **Cloudflare R2 與零廣告 Worker**：
  - 建立專用儲存桶 `soil-share-files`、24H 自動清除規則 `soil-share-auto-expire`（`s/` 前綴 1 天）與最小權限 `Object Read & Write` API Token（未寫入任何真實 Account ID 或金鑰至專案檔案）。
  - 新增並部署輕量 Worker `worker/index.js`（版本 `4297d03e`，綁定 `BUCKET`）：支援固定入口 `/` 即時 `302`（`no-store`）跳轉至 `s/latest.json` 目前場次、`/<代碼>` 短網址、大檔 `Range` 串流、`/health` 健康檢查與極簡中文狀態頁（已線上驗證 `/health` 與 `/` 閒置頁）。
- **一鍵設定碼與本機路徑遷移**：
  - 新增零依賴 `setup_code.py` 與 `/api/config/export-code`、`/api/config/import-code`，支援免密碼 `SOILSHARE1.`、PBKDF2-HMAC-SHA256 加密 `SOILSHARE1E.` 與 JSON 匯入。
  - 本機資料目錄改為 `%LOCALAPPDATA%\SOILShare\`，並內建單次自動複製遷移舊路徑 `ClassDropR2\`（`_migrate_legacy_data`）。
- **Google Stitch 極簡改版與體驗修正**：
  - 以 Google Stitch 設計系統 `SOIL Share Minimal Botanical` 完成零外部 CDN 極簡改版（`ui/index.html`、`student_page.py`、明亮投影大字模式、3 分頁免捲軸設定彈窗）。
  - 精修主版面閒置／進行中對稱（預設視窗 `1020×660`、雙欄像素切齊、0 檔柔和停用「開始分享」）。
  - 修復關閉視窗後背景程序殘留問題（`_LifecycleMonitor` watchdog + `/api/heartbeat` + `/api/window-close` + `pagehide sendBeacon`），並清除先前殘留的 6 個背景程序。
- **單檔打包與自動化測試**：
  - 打包 **`outputs/SOIL-Share-Portable.exe`（12.7 MB）**（PyInstaller 6.22.3 僅作建置工具，執行期維持零外部依賴），通過本機 HTTP／SVG／API／`root_url` 煙霧測試。
  - `python -m unittest test_classdrop.py -v`：**21/21 通過**（1.296s）；`node --check worker/index.js` 語法檢查通過。
- **GitHub 發布與圖解說明書**：
  - 建立 `.gitignore`（排除 `__pycache__/`、`.data/`、`debug.log`、`.stitch/`、`build_tmp/`、`outputs/*.exe`），建立並推送 Public 儲存庫 `https://github.com/chunyifish/SOIL-Share`。
  - 發布 Releases：`v1.0.0`、`v1.0.1`（附上 `SOIL-Share-Portable.exe`）。
  - 新增 `docs/USER-GUIDE.md` 與 9 張去識別化實際軟體截圖（`docs/screenshots/`），升級 `README.md` 置中 Logo、Release 下載連結與畫面預覽（已推送 commit `6268560`）。

## 重要決策與理由
- **採 Cloudflare Worker 取代第三方短網址**：TinyURL 會插播 8 秒廣告過渡頁，`is.gd` 對 `.r2.dev` 易逾時或失敗；自建 Worker 綁定 R2 `BUCKET` 同時解決廣告、速率限制與固定入口 `/` 自動跳轉問題（`r2.dev` 退為備援）。
- **採 `s/latest.json` 指標而非 KV**：沿用既有 R2 綁定即可零新增資源，且自動受 `s/` 前綴 24H 生命週期規則保護。
- **設定碼保留「方法 1」（免密碼選填）**：個人自用可直接留空產生 `SOILSHARE1.`，對外傳送則填入保護密碼產生 `SOILSHARE1E.`；不內嵌任何真實金鑰進 `.exe` 或 Repo。
- **保留相容識別與檔名**：`ClassDropR2.pyw`、`啟動課堂快傳.bat`、`test_classdrop.py`、`classdrop-auto-expire` 與 `classdrop:` 取件碼雜湊前綴暫維持原名，避免破壞既有規則、捷徑或進行中連結。
- **維持 Git 儲存庫輕量**：`outputs/*.exe` 不入 Git，改由 GitHub Releases 發布；`.stitch/`、`debug.log` 與 `.data/` 列入 `.gitignore`。

## 已驗證 vs. 待人工／實機確認
- **已驗證**：
  - 單元測試 21/21 通過、`worker/index.js` 語法檢查通過、`SOIL-Share-Portable.exe` 煙霧測試通過。
  - Cloudflare `soil-share` Worker（`4297d03e`）`/health` 與 `/` 閒置中文狀態頁線上回應正常。
  - 使用者已實測多檔（96.8 MB）經 Worker 上傳與學員下載成功、免密碼 `SOILSHARE1.` 套用連線成功。
  - `README.md` 與 `docs/USER-GUIDE.md` 共 12 處圖片連結皆有效且無真實機密資訊。
- **待人工／實機確認（未完成）**：
  - 宣傳影片播放試聽（旁白與配樂混音平衡）及手機實機掃描片尾 GitHub QR Code。
  - 固定入口 `/` 在「開始分享 → 瀏覽器訪問根網址自動跳轉 → 停止並清除」的完整端對端實測。
  - 按 `×` 關閉新版 `SOIL-Share-Portable.exe` 視窗後，約 3 秒是否自動結束背景程序（工作管理員確認）。
  - 在未安裝 Python 的另一台電腦實測 `SOIL-Share-Portable.exe` 與設定碼匯入。
  - 取件碼模式端對端下載實測。
  - 視需求決定是否輪替曾在對話截圖中短暫露出的 R2 API Token，以及是否關閉 R2 原本的 `R2.dev` 公開存取。
  - **跨專案舊連結提醒（尚未修改其他專案追蹤檔案）**：`20261201 SOIL Meet\README.md` 與 `outputs\meet-forest-v02\film.py`、`SOIL Record\README.md`、`20261225 SOIL Sign\README.md` 內仍含舊 Repo 網址／舊路徑或舊 `chatgpt.site` 連結，待決定是否一併更新推送。

## 下次開工建議
**第一個具體動作**：執行一輪 2 分鐘的 `v1.0.1` 收尾實機驗收（並順手試聽 `SOIL-Share-TW.mp4`）。
- 做法：雙擊 `outputs/SOIL-Share-Portable.exe`（或 `C:\Users\User\Desktop\AI Tools\SOIL Share\SOIL-Share-Portable.exe`）→ 上傳 1 個小檔並開啟取件碼 → 開始分享 → 瀏覽器開 Worker 根網址確認自動 `302` 跳轉與解鎖下載 → 按「停止並清除」確認根網址回到閒置頁 → 關視窗等 3 秒確認背景無殘留程序。
- 驗收方式：以上步驟皆正常後勾選 `TODO.md` 高優先項目（若有修改再評估是否補發 `v1.0.2`）。
- 順手提醒：若之後要推送本專案至 GitHub，建議先更新 `.gitignore` 排除 `media/film/vendor/`、`media/film/silent.mp4`、`media/film/*.wav` 與大型 `.mp4` 成品檔（本次收工依規範未執行 Git 提交或推送）。
