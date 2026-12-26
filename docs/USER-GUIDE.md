# SOIL Share 圖解使用說明書

<p align="center">
  <img src="../ui/soil-share-logo.svg" alt="SOIL Share Logo" width="260" />
</p>

> 適用版本：**SOIL Share v1.0.1**（Windows 免安裝單檔版）  
> 本說明書所有圖片皆為實際軟體操作畫面，並以示範資料呈現（範例網址 `soil-share.example.workers.dev` 與示範金鑰均非真實帳號資訊）。

---

## 目錄

1. [快速認識 SOIL Share](#1-快速認識-soil-share)
2. [下載與啟動](#2-下載與啟動)
3. [第一次設定 Cloudflare R2（約 3 分鐘）](#3-第一次設定-cloudflare-r2約-3-分鐘)
4. [老師端操作：加入教材與開始分享](#4-老師端操作加入教材與開始分享)
5. [投影大字模式與固定入口網址](#5-投影大字模式與固定入口網址)
6. [學員端下載畫面（免裝軟體）](#6-學員端下載畫面免裝軟體)
7. [換電腦與分享給其他老師（一鍵設定碼）](#7-換電腦與分享給其他老師一鍵設定碼)
8. [下課清除、24H 自動防呆與常見問題](#8-下課清除24h-自動防呆與常見問題)

---

## 1. 快速認識 SOIL Share

**SOIL Share** 是專為教學現場設計的課堂雲端檔案快傳工具，延續 SOIL 品牌極簡設計語言，解決傳統區網分享（如 HFS）必須「連同一個 Wi-Fi」的限制：

- **上傳 1 次、百人高速下載**：教材上傳至自己的 Cloudflare R2，不論學員連教室 Wi-Fi、手機熱點或遠端網路都能直接下載。
- **固定入口網址免記亂碼**：搭配 `worker/index.js` 後，學員只需書籤或輸入您的 Worker 根網址，即自動跳轉至當前進行中的課堂分享。
- **零廣告、零第三方短網址**：不經過 TinyURL 預覽倒數廣告頁，支援大檔 `Range` 串流下載與多檔一鍵打包 ZIP。
- **免安裝單檔＋零執行期依賴**：Windows 免安裝執行檔 `SOIL-Share-Portable.exe`（12.7 MB）雙擊即用，不含任何金鑰。
- **下課即清＋24H 防呆**：按下「停止並清除」立即刪除雲端檔案，並內建 24 小時自動清除規則。

---

## 2. 下載與啟動

1. 前往 [GitHub Releases](https://github.com/chunyifish/SOIL-Share/releases) 下載最新 **`SOIL-Share-Portable.exe`**（或直接於專案目錄執行 `啟動課堂快傳.bat` / `python app.py`）。
2. 雙擊啟動後，會以獨立桌面視窗開啟主畫面（若 Windows SmartScreen 跳出提示，點選 **「其他資訊」→「仍要執行」**）。
3. 關閉視窗（右上角 `×`）約 **3 秒後**，後台服務會透過心跳機制自動乾淨結束，不殘留背景程序（按 `F5` 重整不會誤關）。

![SOIL Share 老師端待機主畫面（左為教材拖曳區，右為分享設定卡片）](screenshots/01-teacher-idle.png)

> 首次開啟尚未設定 Cloudflare R2 時，右上角狀態膠囊會顯示黃點 **「尚未設定」**，點選右側 **「設定」** 即可完成連線。

---

## 3. 第一次設定 Cloudflare R2（約 3 分鐘）

> **安全提醒**：請務必使用**自己的 Cloudflare R2 帳號與專屬儲存桶**，不要與其他專案共用同一個儲存桶，避免 24 小時自動清除規則影響其他資料。

### Step 1：建立專屬儲存桶與 24H 自動清除規則

1. 登入 [Cloudflare Dashboard](https://dash.cloudflare.com) → 左側選 **R2 Object Storage** → **Create bucket**，建立例如 `soil-share-files`。
2. 進入該儲存桶 → **Settings** → **Object Lifecycle Rules** → **Add rule**：
   - **Rule name**：`soil-share-auto-expire`
   - **Prefix**：`s/`
   - **Action**：Delete uploaded objects after **1 day(s)**

### Step 2：建立最小權限 API Token

1. 回到 **R2 Object Storage** 主頁，右側記下您的 **Account ID**（32 碼英數字）。
2. 點 **Manage R2 API Tokens** → **Create Account API token**：
   - **Permissions**：建議選 **Object Read & Write**（因為已在 Step 1 設好自動清除規則，採最小權限最安全）。
   - **Specify bucket(s)**：選 **Apply to specific buckets only** → 勾選 `soil-share-files`。
3. 建立後立刻複製 **Access Key ID** 與 **Secret Access Key**（Secret 只會顯示一次）。

### Step 3：（強烈建議）部署 Cloudflare Worker 取得零廣告固定短網址

1. 在 Cloudflare → **Compute (Workers & Pages)** → **Create Worker**，命名例如 `soil-share`。
2. 進入 Worker → **Settings** → **Bindings** → 新增 **R2 bucket** 綁定：
   - **Variable name**：`BUCKET`
   - **R2 bucket**：`soil-share-files`
3. 開啟 **Edit code**，完整貼入本專案 [worker/index.js](../worker/index.js) 的程式碼並按 **Deploy**，記下您的 Worker 網址（例如 `https://soil-share.your-name.workers.dev`）。

> 不部署 Worker 也可以：可在 R2 儲存桶 Settings 開啟 `R2.dev subdomain` 填入第 5 欄（此時會退回使用 `is.gd` / `tinyurl.com` 短網址）；或第 5 欄留空，改用 24 小時單檔預簽章直連。

### Step 4：填入 SOIL Share「手動設定」分頁

點主畫面右上角 **「設定」** → 切換至 **「手動設定」** 分頁，依序填入 5 個欄位：

![SOIL Share 設定視窗：手動設定分頁（示範資料）](screenshots/05-settings-manual.png)

1. 按 **「測試連線」**，確認顯示成功。
2. 按 **「儲存設定」**（僅儲存於本機 `%LOCALAPPDATA%\SOILShare\config.json`）。
3. 回到主畫面後，右上角狀態膠囊會轉為綠點 **「已就緒」**。

---

## 4. 老師端操作：加入教材與開始分享

1. **加入檔案**：直接將檔案拖曳到左側虛線框，或按 **「選擇檔案」／「選擇資料夾」**。
   - 加入多於 1 個檔案時，系統會自動產生 **「全部下載 (ZIP)」** 打包檔供學員一鍵下載。
   - 未加入檔案時，右側「開始分享」會維持柔和停用狀態，引導操作順序。
2. **填寫分享資訊**（右側卡片）：
   - **頁面標題**：顯示在學員下載頁頂部（例如 `Day 1 Python 講義與範例`）。
   - **取件碼（選填）**：留空表示免密碼；填入數字或文字（如 `4821`）即啟用取件碼保護。
   - **自動短網址**：若使用 Worker 固定網址則直接生效；若使用 `r2.dev` 會自動嘗試縮短連結。
3. 按下 **「開始分享」**，上傳完成後即顯示綠點 **「分享中」** 與可複製網址。

![SOIL Share 分享中狀態：左側已加入 3 個教材檔案，右側顯示固定入口短網址與取件碼](screenshots/02-teacher-active.png)

- 若課堂途中臨時要補檔或換標題，增減左側清單後按 **「更新分享」** 即可（舊場次會自動清理，且固定入口網址不變）。
- **複製連結**／右側圖示可一鍵複製網址；**預覽頁面**可直接開啟瀏覽器確認學員看到的畫面。

---

## 5. 投影大字模式與固定入口網址

按下 **「投影大字」** 即可切換至全螢幕明亮投影模式，字體大、對比清晰，在開燈教室也容易閱讀：

![SOIL Share 投影大字模式（顯示固定入口網址與選填取件碼）](screenshots/03-teacher-projector.png)

- 若已部署 `worker/index.js`，學員只要記住或書籤**固定入口網址**（例如 `https://soil-share.example.workers.dev`），**不必輸入後面的 6 碼代碼**，每次開課都會即時自動 `302` 跳轉到您最新分享的場次（採 `no-store` 不快取）。
- 若需要同時分享兩場不同課程，舊場次仍可透過老師端卡片底部小字顯示的 **直連代碼網址**（如 `.../k7m9p2`）個別存取。
- 按右上角 **「關閉投影」** 或鍵盤 **`Esc`** 即可返回主畫面。

---

## 6. 學員端下載畫面（免裝軟體）

學員不需要安裝任何軟體或登入帳號，用任何瀏覽器打開連結即可使用：

### 6.1 啟用取件碼保護時

若老師有設定取件碼，學員進入後會先看到輸入畫面（以雜湊路徑保護教材清單）：

![學員端輸入課堂取件碼畫面](screenshots/07-student-pin.png)

### 6.2 教材清單與下載

解鎖或免密碼進入後，學員可以**單檔下載**，或點擊右上角綠色按鈕**全部打包下載 (ZIP)**：

![學員端教材清單與一鍵全部下載畫面](screenshots/08-student-download.png)

### 6.3 尚未開課或已停止分享時

老師尚未按「開始分享」或已按「停止並清除」後，訪問固定入口網址會看到極簡狀態提示：

![Worker 固定入口在無進行中分享時的提示頁面](screenshots/09-worker-idle.png)

---

## 7. 換電腦與分享給其他老師（一鍵設定碼）

本機設定只儲存在 **`%LOCALAPPDATA%\SOILShare\config.json`**（不會包進 `.exe`）。到別台電腦免重填 5 個欄位：

### 7.1 在已設定好的電腦「產生設定碼」

點右上角 **「設定」** → **「產生設定碼」** 分頁：

![SOIL Share 設定視窗：產生設定碼分頁](screenshots/06-settings-export.png)

- **自己換電腦用**：密碼欄直接**留空**按 **「產生並複製」**，取得免密碼設定碼 `SOILSHARE1....`（請妥善保管，勿傳到公開群組）。
- **需透過 LINE／Email 傳送**：**務必填寫保護密碼**再按 **「產生並複製」**，會產生加密設定碼 **`SOILSHARE1E....`**（採 PBKDF2-HMAC-SHA256 200,000 次 + HMAC-SHA256 認證加密），並將密碼分開告知。

### 7.2 在另一台電腦「快速匯入」

在新電腦打開 `SOIL-Share-Portable.exe` → **「設定」**（尚未設定的電腦會**自動停在「快速匯入」分頁**）：

![SOIL Share 設定視窗：快速匯入分頁](screenshots/04-settings-import.png)

貼上設定碼（有加密再填保護密碼）→ 按 **「套用並連線」**，系統會一次自動填妥 5 個欄位、存檔並完成連線測試。

---

## 8. 下課清除、24H 自動防呆與常見問題

### 下課記得按「停止並清除」
- 按下後會立即刪除 Cloudflare R2 上本次分享的所有教材與 `s/latest.json` 入口指標，連結立刻失效。
- 萬一電腦突然斷電或忘記按停止：
  1. 雲端 `soil-share-auto-expire` 規則會在 **24 小時後自動刪除**殘留檔案。
  2. 下次啟動 `SOIL Share` 時，畫面頂部也會主動跳出提示列，讓您一鍵清除上次殘留的分享。

### 常見問題（FAQ）

| 問題 | 解決方式 |
| --- | --- |
| 為什麼學員開網址會看到 TinyURL 8 秒廣告頁？ | 請改部署 [worker/index.js](../worker/index.js) 並將第 5 欄設為 Worker 網址，即可徹底免除第三方短網址與廣告過渡頁。 |
| 老師端關掉視窗後，下載連結還能用嗎？ | 可以。檔案已上傳至 Cloudflare R2，關閉老師端程式不會中斷學員下載；正式結束請按「停止並清除」。 |
| 可以在別台沒有裝 Python 的電腦使用嗎？ | 可以。直接下載免安裝單檔 `SOIL-Share-Portable.exe` 即可執行，並搭配「設定碼」1 秒完成設定。 |
| 之前用舊版 `ClassDropR2` 的設定會不見嗎？ | 不會。首次啟動新版會自動從 `%LOCALAPPDATA%\ClassDropR2\` 複製遷移 `config.json` 與 `sessions.json` 至 `%LOCALAPPDATA%\SOILShare\`（不會覆蓋已存在的新檔）。 |
| 給其他老師使用會共用我的 R2 額度嗎？ | 建議每位老師各自申請免費 Cloudflare R2 並部署自己的 Worker（每月 10 GB 免費），資料與額度完全獨立。 |
