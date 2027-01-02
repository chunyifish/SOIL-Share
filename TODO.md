# TODO.md — 待辦事項

依優先順序排列；已完成項目僅記錄經檔案、測試或實機查核確認的狀態。

## 已完成
- [x] 完成零外部依賴主程式與本機桌面伺服器（`app.py`、`ClassDropR2.pyw`、`啟動課堂快傳.bat`）
- [x] 完成 Cloudflare R2 SigV4 客戶端實作（`r2_client.py`：串流上傳、批次刪除、預簽章網址、生命週期規則）
- [x] 完成學員端下載頁與 `manifest.json` 產生器（`student_page.py`，含選填取件碼雜湊路徑保護）
- [x] 完成 Codex 專案初始化文件（`AGENTS.md`、`TODO.md`、`PROGRESS.md`）與 `README.md` 索引補齊
- [x] 完成產品顯示名稱更名為 **SOIL Share** 並延續 SOIL 系列品牌視覺（`ui/soil-share-icon.svg`、`ui/soil-share-logo.svg`、`assets/soil-share.ico`）
- [x] 建立 Cloudflare R2 專用儲存桶 `soil-share-files`、24H 自動清除規則（`s/` 前綴 1 天）與最小權限 API Token（`Object Read & Write`）
- [x] 部署零廣告 Cloudflare Worker（`worker/index.js`，版本 `4297d03e`），綁定 `BUCKET` 提供固定入口 `/` 自動跳轉（`s/latest.json`）、`/<代碼>` 直連短網址、大檔 `Range` 串流、`/health` 與極簡中文狀態頁
- [x] 修正短網址過渡廣告頁問題（Worker 優先；`r2.dev` 備援採 `is.gd` 優先、`tinyurl.com` 備援）
- [x] 實作零依賴一鍵設定碼（`setup_code.py`：免密碼 `SOILSHARE1.`、PBKDF2-HMAC-SHA256 加密 `SOILSHARE1E.` 與 JSON 匯入），並完成 3 分頁零捲軸設定彈窗（`快速匯入`／`手動設定`／`產生設定碼`）
- [x] 將本機設定目錄統一為 `%LOCALAPPDATA%\SOILShare\`，支援單次自動複製遷移舊路徑 `ClassDropR2\`（不覆蓋既有新檔）
- [x] 使用 Google Stitch 完成極簡風 UI 改版（`ui/index.html`、`student_page.py`、投影大字模式），並精修閒置／進行中雙欄像素切齊對稱（預設視窗 `1020×660`）
- [x] 修復關閉視窗後背景程序殘留問題（心跳＋`pagehide sendBeacon` 約 3 秒自動結束，`F5` 重整不會誤關），並清除先前殘留的 6 個背景程序
- [x] 打包免安裝單檔 `outputs/SOIL-Share-Portable.exe`（12.7 MB，不含任何個人金鑰），並通過煙霧測試
- [x] 建立完整自動化測試 `test_classdrop.py`（**21/21 通過**）
- [x] 初始化 Git、補齊 `.gitignore`（排除本機設定、`.stitch/`、`debug.log`、`outputs/*.exe`），推送至 Public 儲存庫 `chunyifish/SOIL-Share`，並發布 GitHub Releases `v1.0.0`、`v1.0.1`
- [x] 撰寫真實截圖圖解使用說明書 `docs/USER-GUIDE.md` 與 `docs/screenshots/`（9 張去識別化實際畫面），並升級 `README.md` 首頁預覽與下載入口
- [x] 完成 Python + ModernGL 3D 亮點宣傳影片（`media/film/` 原始腳本與 `media/outputs/SOIL-Share-TW.mp4`、`SOIL-Share-Film.mp4`、`SOIL-Share-cover.jpg`、`SOIL-Share-TW.srt`，40 秒 / 1080p / 24 fps，含 3D 雲端分發節點動畫、原創配樂、臺灣華語旁白與圓角字幕）
- [x] 完成 **SOIL 課堂百寶箱** Notion 視覺素材組（官方太極橫幅 `1500×600`、6 張版本 B Logo 主視覺卡片與版本 A 備用卡片，依 `Class → Meet → Record → Share → Wall → Sign` 排序；6 款正牌 SVG/PNG Logo 統一為 `1600×480` 畫布與 `360px` 視覺高度）
- [x] 統一 6 款 SOIL 核心工具 GitHub 命名與本機資料夾（`SOIL-Record`、`SOIL-Meet`、`SOIL Class`、`SOIL-Sign` Cloudflare 正式網址），並於 `C:\Users\User\Desktop\AI Tools\` 分類存放最新免安裝／安裝檔
- [x] 加入零依賴離線純 SVG QR Code（`qr_code.py`、`/api/qr.svg`、老師端分享卡片預覽與下載 `.svg`、投影大字模式大尺寸 QR Code），單元測試 23/23 通過並重新打包 `SOIL-Share-Portable.exe` 同步桌面

## 待辦（高優先｜必要實機確認）
- [ ] **實機端對端驗證固定入口 `/` 自動跳轉**：開啟 `SOIL-Share-Portable.exe` → 上傳測試檔按「開始分享」→ 打開 Worker 根網址確認自動 `302` 進入下載頁 → 按「停止並清除」後確認根網址回到「目前沒有進行中的課堂分享」
- [ ] **實機驗證關閉視窗自動結束**：雙擊 `SOIL-Share-Portable.exe` 後按右上角 `×` 關閉視窗，確認約 3 秒後工作管理員無殘留 `SOIL-Share-Portable.exe` 程序
- [ ] **跨電腦實測免安裝單檔與設定碼**：在未安裝 Python 的另一台電腦實測 `SOIL-Share-Portable.exe` 雙擊啟動與貼上 `SOILSHARE1.`／`SOILSHARE1E.` 設定碼一鍵就緒

## 待辦（中優先｜安全與品質）
- [ ] 確認固定入口 Worker 完全穩定後，評估關閉 Cloudflare R2 儲存桶原本的 `R2.dev` 公開存取（統一由 Worker 對外）
- [ ] 實測一次「取件碼模式」端對端下載流程（含輸入錯誤提示與解鎖後 ZIP 下載）
- [ ] 評估是否補齊更多單元測試（R2 XML 解析、批次刪除邊界、ZIP 打包與中文檔名、殘留分享清理流程）
- [ ] 視安全考量決定是否輪替先前對話截圖曾短暫露出的 R2 API Token（建立新 Token 後重新產生設定碼即可）

## 待辦（低優先｜選做功能）
- [ ] 評估將 `media/film/vendor/`、`media/film/silent.mp4`、`media/film/*.wav` 與大型 `.mp4` 成品檔納入 `.gitignore`（或將宣傳影片改放 GitHub Releases）
- [ ] （跨專案）評估更新 `SOIL Meet`、`SOIL Record`、`SOIL Sign` 各自 `README.md` 與腳本中仍殘留的舊 Repo 名稱／舊路徑／舊 `chatgpt.site` 網址
- [ ] 評估將 `ui/soil-share-logo.svg` 中的 `Share` 文字轉為固定向量外框，避免跨平台字型差異
- [ ] 評估是否統一啟動檔名與測試檔名（`ClassDropR2.pyw`、`test_classdrop.py`）
- [ ] 若未來有自訂短網域，將 `soil-share` Worker 掛上 Custom Domain（例如 `s.your-domain/`）
