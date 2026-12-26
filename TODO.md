# TODO.md — 待辦事項

依優先順序排列；已完成項目僅記錄經檔案或測試查核確認的狀態。

## 已完成
- [x] 完成零外部依賴主程式與本機桌面伺服器（`app.py`、`ClassDropR2.pyw`、`啟動課堂快傳.bat`）
- [x] 完成 Cloudflare R2 SigV4 客戶端實作（`r2_client.py`：串流上傳、批次刪除、預簽章網址、生命週期規則）
- [x] 完成學員端下載頁與 `manifest.json` 產生器（`student_page.py`，含選填取件碼雜湊路徑保護）
- [x] 完成老師端操作介面與投影大字模式（`ui/index.html`）
- [x] 建立基礎自動化測試 `test_classdrop.py`，並已驗證通過（21/21 OK，含設定碼加密、舊目錄遷移、視窗關閉心跳機制、短網址、Worker 直連與 `latest.json` 指標測試）
- [x] **新增 Worker 固定入口自動跳轉**：更新並重新部署 `soil-share` Worker（版本 `4297d03e`），訪問根路徑 `/` 即時 `302`（`no-store`）跳轉至目前進行中場次，停止後顯示極簡中文「目前沒有進行中的課堂分享」頁
- [x] 完成 Codex 專案初始化文件（`AGENTS.md`、`TODO.md`、`PROGRESS.md`）與 `README.md` 索引補齊
- [x] 完成產品顯示名稱更名為 **SOIL Share**（更新 `app.py`、`ui/index.html`、`student_page.py`、`test_classdrop.py` 與專案文件；保留內部識別與設定目錄以維持相容）
- [x] 延續 **SOIL** 系列品牌視覺識別（新增 `ui/soil-share-icon.svg` 與 `ui/soil-share-logo.svg`，統一老師端與學員端為 `#0E6135` / `#7CB33B` / `#4A3F35` / `#f5f9f7` 森林綠草葉風格，並更新投影模式與 Favicon）

## 待辦（高優先）
- [ ] **確認本次專案後續目標與範圍**：確認除更名為 `SOIL Share` 外，是否還需調整介面視覺、檔名／資料目錄或新增特定功能
- [x] 建立 Cloudflare R2 專用儲存桶、開啟 `R2.dev` 公開網址並啟用 `s/` 前綴 1 天自動清除規則（未寫入真實 Account ID / 金鑰至專案檔案）
- [x] 使用者已於 Cloudflare 後台完成建立專屬 R2 API Token（僅限 `soil-share-files`、`Object Read & Write`）
- [x] **完成 R2 實機基本連線與分享測試**：使用者已確認設定後實測通過（學員端頁面標題顯示 `SOIL Share` 正常）
- [x] **部署零廣告 Cloudflare Worker 短網址與 R2 串流代理**：新增 `worker/index.js`，部署為 `soil-share` Worker 並綁定 `soil-share-files`（`BUCKET`）；`app.py` 與 `ui/index.html` 已支援直連 `/<代碼>` 短網址（免呼叫 TinyURL / `is.gd`）並修正核取方塊「字）」換行瑕疵
- [x] **實機複測 Worker 短網址上傳／下載／清除流程**：已確認切換至 `soil-share` Worker 網址後直接開啟零廣告學員下載頁（多檔 2 檔案共 96.8 MB、全部打包 ZIP 按鈕與品牌視覺皆正常顯示）
- [x] **實機確認桌面視窗與拖放體驗**：已透過截圖確認 Windows App 視窗、SOIL Share 品牌標題／配色、單檔與多檔清單顯示正常

## 待辦（中優先）
- [x] 初始化 Git、補齊 `.gitignore` 並推送至 GitHub Public 儲存庫 `chunyifish/SOIL-Share`（`outputs/SOIL-Share-Portable.exe` 改由 GitHub Release `v1.0.0` 發布）
- [ ] 評估是否補齊更多單元測試（例如：R2 XML 解析、批次刪除邊界、ZIP 打包與中文檔名、取件碼驗證失敗情境、殘留分享清理流程）
- [x] 修正短網址服務（`tinyurl.com` 出現 8 秒廣告預覽過渡頁）→ 改以 `is.gd` 優先並保留 `tinyurl.com` 備援（與 `SOIL Class` 一致）

## 待辦（低優先／視需求）
- [x] **實作一鍵設定碼／加密授權碼**：新增零依賴 `setup_code.py`（支援 `SOILSHARE1.`、`SOILSHARE1E.` PBKDF2-HMAC-SHA256 加密與 JSON 匯入），於 `app.py` 與 `ui/index.html` 加上「套用並測試連線」與「產生並複製設定碼」功能
- [x] **打包免安裝單檔 `.exe`**：產生 `assets/soil-share.ico` 並以 PyInstaller 打包 `outputs/SOIL-Share-Portable.exe`（12.7 MB，不含任何金鑰），已完成本機 HTTP / SVG / API 煙霧測試通過
- [x] **將本機設定目錄統一為 `%LOCALAPPDATA%\SOILShare\`**：更新 `app.py` 支援單次自動複製遷移舊路徑 `ClassDropR2\`（不覆蓋既有新檔），並優化設定碼密碼提示為選填
- [x] **使用 Google Stitch 重新設計極簡風 UI**：建立 Stitch 設計系統 `SOIL Share Minimal Botanical`（`#0E6135` / `#7CB33B` / `#4A3F35` / `#f6f8f7`），改寫老師端（`ui/index.html`、投影模式、設定彈窗）與學員端（`student_page.py`）為零 CDN、極細分隔線、單線條 SVG 圖示的極簡風格並重打包 `.exe`
- [x] **修復關閉視窗後背景程序殘留問題**：新增前端 `heartbeat` + `pagehide sendBeacon` 與後端 `_LifecycleMonitor` watchdog（關閉視窗約 3 秒自動結束，F5 重整不會誤關），並清除先前殘留的 6 個背景程序
- [x] **優化主版面閒置／進行中視覺對稱**：改為頂部對齊、雙欄像素切齊、右側極簡白底卡片、0 檔時柔和停用「開始分享」並隱藏冗餘文字，預設視窗調為 `1020×660`
- [x] 撰寫真實截圖圖解使用說明書 `docs/USER-GUIDE.md` 與 `docs/screenshots/`（9 張去識別化實際畫面），並升級 `README.md` 首頁預覽圖與下載入口
