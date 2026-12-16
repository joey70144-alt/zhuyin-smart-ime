"""Read-only display of the last 20 personal vocabulary counters."""
import os
from pathlib import Path
import sqlite3

if __name__=='__main__':
    try:
        base=os.environ.get('LOCALAPPDATA')
        if not base:raise RuntimeError('找不到 Windows 使用者資料夾。')
        file=Path(base)/'ZhuyinSmartIME'/'learning.sqlite3'
        if not file.is_file():
            print('尚未找到個人選詞紀錄，請先完成一次選詞。')
        else:
            con=sqlite3.connect(file.resolve().as_uri()+'?mode=ro',uri=True)
            try:
                rows=con.execute('SELECT word,count FROM selections ORDER BY last_used DESC,count DESC,word LIMIT 20').fetchall()
            finally:con.close()
            print('最近 20 筆個人選詞紀錄（唯讀，開啟本工具不增加次數）')
            for word,count in rows:print(str(word)+'：'+str(count)+' 次')
            if not rows:print('尚無已確認的選詞紀錄。')
    except Exception as error:
        print('讀取未完成：'+str(error))
        raise SystemExit(1)
