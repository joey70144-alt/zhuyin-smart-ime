# 智慧注音 0.9.3：Windows 安裝程式建置原始碼

這是 PIME 外掛安裝程式，不是獨立 TSF 引擎。支援 Windows 11；先安裝官方 PIME 2.0.0-beta6 的 Python／新酷音元件。你目前已能使用新酷音的電腦通常已具備前置條件。安裝程式僅支援 PIME 預設安裝路徑。

## 使用 Codespaces 建置

1. 把本壓縮檔上傳到既有 Codespaces 專案根目錄。
2. 在終端機執行 `unzip -o smartzhuyin-installer-source.zip`。壓縮檔內的檔案會直接展開至專案根目錄。
3. 執行 `git add smartzhuyin installer tests .github README.md AGENTS.md check-input.cmd check-initials.cmd reload-input.cmd show-learning.cmd test-popup.cmd`。
4. 執行 `git commit -m "Add Smart Zhuyin Windows installer"`，再執行 `git push`。
5. 回 GitHub 倉庫，進入 Actions（動作）→ Build Windows installer → Run workflow（執行工作流程）。
6. 綠色勾勾完成後，打開該次執行結果，在 Artifacts（成品）下載 SmartZhuyin-Windows-Installer，解壓縮取得 exe。

如果 GitHub 顯示 Actions 額度或帳務限制，先檢查帳戶內含用量；本專案不設定付費或自動重複建置。若未看到工作流程，確認已推送到預設分支。

## 安裝與更新

先切換到微軟注音並儲存正在編輯的內容，再正常雙擊 setup.exe，於 UAC 提示時同意安裝。不要預先對安裝檔按「以系統管理員身分執行」，以便最後一步用原登入帳戶啟用。選取 Enable Smart Zhuyin for current user，看到成功後登出 Windows 再登入。

若跳過啟用步驟，開始選單 → Smart Zhuyin → Enable for current user（一般權限）。若電腦有多個帳戶，每個帳戶各執行一次。更新後必須登出再登入，以重新載入模組。可從開始選單開啟 Diagnostics 檢查。

## 保留的行為

- 單字分段選字後保留剩餘注音；完整分段詞也會累計選字次數。
- 空白鍵代表一聲；下方向鍵或 Tab 展開候選，方向鍵移動，Enter／F1～F9 選字。
- 學習後可使用各字開頭注音，例如夜羽 → ㄧㄩ。
- 漢字預覽不自行插入額外音節。
- Ctrl+/ 與 Ctrl+Shift+/ 傳回原應用程式，不輸出符號；Ctrl+' 輸出「、」。
- Ctrl+, → ，；Ctrl+. → 。；Ctrl+; → ；；Ctrl+Shift+; → ：。

## 個人資料與移除

個人選字資料保存在 `%LOCALAPPDATA%\ZhuyinSmartIME\learning.sqlite3`，安裝包不含個人資料。備份時切換到其他輸入法、登出再登入後，複製整個 ZhuyinSmartIME 資料夾到自己的備份位置。還原前也應先登出避免資料庫使用中。

Windows 設定 → 應用程式 → 已安裝的應用程式 → Smart Zhuyin → 解除安裝。移除只刪除智慧注音的設定檔與本次安裝的檔案，不移除 PIME／新酷音，也不刪除個人學習資料。移除後登出再登入。

## 驗證範圍

打包前執行 Python 核心／輸入轉接層測試。GitHub Actions 會再跑測試、編譯 Inno Setup 並產生安裝檔；這不等同 Windows 真機操作驗證。第一次請先在你自己的電腦驗證安裝、升級、候選清單、分段選字、重登入後記錄保留與移除流程。此原始碼包沒有預先編譯或數位簽章的 exe。

詞庫源自 McBopomofo，授權與來源資訊位於 smartzhuyin/McBopomofo-LICENSE.txt、lexicon-source.json。沒有重新散佈 PIME 執行檔，使用者另外安裝官方版本。

官方參考：
- https://github.com/EasyIME/PIME/releases/tag/v2.0.0-beta6
- https://jrsoftware.org/inno-setup/documentation/topic_runsection.htm
- https://github.com/actions/runner-images/blob/main/images/windows/Windows2022-Readme.md
