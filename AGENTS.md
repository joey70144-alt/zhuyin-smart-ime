# 維護規則

使用繁體中文說明。這是 PIME 2.0.0-beta6 Python 外掛；Windows 安裝由 installer/setup.iss 管理，版本為 0.9.3。不得修改 PIME DLL 註冊、移除其他輸入法，或把個人詞庫包進安裝檔。

保留 Ctrl+/ 與 Ctrl+Shift+/ 傳回原應用程式；Ctrl+單引號輸出頓號。保留分段選字剩餘注音、分段整詞學習、空白一聲與開頭注音候選。個人資料在 LOCALAPPDATA，移除時保留。

每次變更執行 tests。測試環境指定 SMARTZH_LEXICON=smartzhuyin/lexicon.sqlite3 與 PIME_TEXTSERVICE=官方 beta6 python/textService.py。用 SQLite 參數化查詢與交易儲存明確確認的選字，不記錄全域按鍵、未確認草稿或密碼，不在每次打字時呼叫雲端 API。未真機驗證前不得宣稱原生安裝或候選視窗已通過驗證。
