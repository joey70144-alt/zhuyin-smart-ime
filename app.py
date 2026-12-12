"""Zhuyin learning prototype. Python standard library only; not a Windows IME."""
import json
import os
from pathlib import Path
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

ROOT = Path(__file__).resolve().parent
DB = ROOT / 'data' / 'learning.sqlite3'
WORDS = [
    ('你好','ㄋㄧˇㄏㄠˇ'), ('您好','ㄋㄧㄣˊㄏㄠˇ'),
    ('世界','ㄕˋㄐㄧㄝˋ'), ('視界','ㄕˋㄐㄧㄝˋ'),
    ('故事','ㄍㄨˋㄕˋ'), ('角色','ㄐㄩㄝˊㄙㄜˋ'),
    ('筆記','ㄅㄧˇㄐㄧˋ'), ('整理','ㄓㄥˇㄌㄧˇ'),
    ('輸入法','ㄕㄨㄖㄨˋㄈㄚˇ'), ('注音','ㄓㄨˋㄧㄣ'),
    ('學習','ㄒㄩㄝˊㄒㄧˊ'), ('學生','ㄒㄩㄝˊㄕㄥ'),
    ('程式','ㄔㄥˊㄕˋ'), ('城市','ㄔㄥˊㄕˋ'),
    ('測試','ㄘㄜˋㄕˋ'), ('保存','ㄅㄠˇㄘㄨㄣˊ'),
    ('電腦','ㄉㄧㄢˋㄋㄠˇ'), ('電路','ㄉㄧㄢˋㄌㄨˋ'),
    ('謝謝','ㄒㄧㄝˋㄒㄧㄝˋ'), ('明天','ㄇㄧㄥˊㄊㄧㄢ'),
    ('今天','ㄐㄧㄣㄊㄧㄢ'), ('喜歡','ㄒㄧˇㄏㄨㄢ'),
    ('寫作','ㄒㄧㄝˇㄗㄨㄛˋ'), ('小說','ㄒㄧㄠˇㄕㄨㄛ'),
]
KEYS = dict(zip('1qaz2wsxedcrfv5tgbyhnujm8ik,9ol.0p;/-6347',
                    'ㄅㄆㄇㄈㄉㄊㄋㄌㄍㄎㄏㄐㄑㄒㄓㄔㄕㄖㄗㄘㄙㄧㄨㄩㄚㄛㄜㄝㄞㄟㄠㄡㄢㄣㄤㄥㄦˊˇˋ˙'))

def normalize(value):
    value = value.lower().strip()
    # The prototype accepts either Zhuyin or standard Zhuyin keyboard keys.
    if value and all(c in KEYS or c.isspace() for c in value):
        value = ''.join(KEYS.get(c, '') for c in value)
    return ''.join(c for c in value if 'ㄅ' <= c <= 'ㄩ')

def distance(a, b):
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        nxt = [i]
        for j, y in enumerate(b, 1):
            nxt.append(min(nxt[-1] + 1, row[j] + 1, row[j-1] + (x != y)))
        row = nxt
    return row[-1]

class Engine:
    def __init__(self, path=DB):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as con:
            con.execute('CREATE TABLE IF NOT EXISTS selections '
                        '(word TEXT PRIMARY KEY, count INTEGER NOT NULL, last_used TEXT NOT NULL)')

    def connect(self):
        return sqlite3.connect(self.path, timeout=10)

    def records(self):
        with self.connect() as con:
            return [dict(word=w, count=c, last_used=t) for w,c,t in con.execute(
                'SELECT word,count,last_used FROM selections ORDER BY count DESC,word')]

    def candidates(self, query):
        q = normalize(query)
        if not q:
            return []
        counts = {r['word']: r['count'] for r in self.records()}
        found = []
        for index, (word, reading) in enumerate(WORDS):
            r = normalize(reading)
            d = distance(q, r)
            prefix = len(q) >= 2 and r.startswith(q)
            if d > max(1, min(2, len(q)//3)) and not prefix:
                continue
            tier = 0 if q == r else 1 if prefix else 2
            found.append((tier, d if not prefix else 0, -counts.get(word,0), index,
                          dict(word=word, reading=reading, count=counts.get(word,0))))
        return [v[-1] for v in sorted(found)[:12]]

    def confirm(self, query, word):
        if word not in {c['word'] for c in self.candidates(query)}:
            raise ValueError('此詞不在目前候選清單內，請重新搜尋。')
        with self.connect() as con:
            con.execute("INSERT INTO selections VALUES (?,1,strftime('%Y-%m-%dT%H:%M:%SZ','now')) "
                        "ON CONFLICT(word) DO UPDATE SET count=count+1,last_used=excluded.last_used", (word,))

PAGE = '''<!doctype html><html lang="zh-Hant"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>注音個人詞庫測試版</title><style>
body{font:17px system-ui;max-width:850px;margin:35px auto;padding:0 20px;background:#f5f6fa;color:#202535}
input,textarea,button{font:inherit;padding:12px;border:1px solid #b8c1d2;border-radius:8px}
input,textarea{box-sizing:border-box;width:100%}button{cursor:pointer;background:white;margin:5px}
button:disabled{opacity:.5}small{color:#596176}#candidates{min-height:80px;margin:12px 0}
#status{min-height:28px;color:#244e91}li{margin:8px 0}textarea{min-height:130px}
</style><h1>注音個人詞庫測試版</h1>
<p>支援少打、打錯的簡易搜尋，以及確認選詞後立即儲存次數。</p>
<p><small>這是 24 詞示範，還不是 Windows 輸入法。聲調暫不參與比對。
詞庫保存在目前 Codespaces；刪除 Codespace 會失去未備份紀錄。</small></p>
<label for="query">注音或標準注音鍵位</label>
<input id="query" autocomplete="off" placeholder="試試：ㄕㄐㄧㄝ、ㄕㄐㄧ、ㄕㄐㄧㄛ，或 g4ru,4">
<div id="candidates"></div><p id="status" role="status"></p>
<label for="draft">選詞結果（此欄內容不保存）</label><textarea id="draft"></textarea>
<h2>已保存的個人選詞</h2><button id="refresh">重新讀取</button>
<a href="/api/export" download="zhuyin-learning-backup.json">下載詞庫備份 JSON</a>
<ul id="records"></ul>
<script>
const $=s=>document.querySelector(s);let generation=0,busy=false,timer;
async function api(url, options){const r=await fetch(url,options);const v=await r.json();if(!r.ok)throw Error(v.error||'請求失敗');return v;}
function status(s){$('#status').textContent=s;}
async function records(){const v=await api('/api/records');$('#records').replaceChildren();
for(const r of v){const li=document.createElement('li');li.textContent=`${r.word}：${r.count} 次（${r.last_used}）`;$('#records').append(li);}}
async function search(){const id=++generation,q=$('#query').value;$('#candidates').replaceChildren();
try{const v=await api('/api/search?q='+encodeURIComponent(q));if(id!==generation)return;
for(const c of v){const b=document.createElement('button');b.textContent=`${c.word} · ${c.count} 次`;b.title=c.reading;
b.onclick=async()=>{if(busy)return;busy=true;b.disabled=true;
try{await api('/api/confirm',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({query:q,word:c.word})});
$('#draft').value+=c.word;status('已保存：'+c.word);await records();await search();}
catch(e){status(e.message);}finally{busy=false;b.disabled=false;}};$('#candidates').append(b);}
if(q&&!v.length)status('示範詞庫中沒有相近詞，請試試上述範例。');}
catch(e){if(id===generation)status(e.message);}}
$('#query').oninput=()=>{++generation;$('#candidates').replaceChildren();clearTimeout(timer);timer=setTimeout(search,120);};
$('#refresh').onclick=()=>records().catch(e=>status(e.message));records().catch(e=>status(e.message));
</script></html>'''

def handler(engine):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass  # Do not write phonetic queries into request logs.

        def reply(self, data, code=200, html=False, download=False):
            raw = data.encode('utf-8') if html else json.dumps(data, ensure_ascii=False).encode('utf-8')
            self.send_response(code)
            self.send_header('Content-Type', 'text/html; charset=utf-8' if html else 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(raw)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            if download:
                self.send_header('Content-Disposition', 'attachment; filename="zhuyin-learning-backup.json"')
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            url = urlparse(self.path)
            if url.path == '/':
                return self.reply(PAGE, html=True)
            if url.path == '/api/search':
                q = parse_qs(url.query).get('q', [''])[0]
                if len(q) > 120:
                    return self.reply({'error':'輸入上限為 120 個字元。'}, 400)
                return self.reply(engine.candidates(q))
            if url.path == '/api/records':
                return self.reply(engine.records())
            if url.path == '/api/export':
                return self.reply({'version':1, 'selections':engine.records()}, download=True)
            self.reply({'error':'找不到頁面。'}, 404)

        def do_POST(self):
            if self.path != '/api/confirm':
                return self.reply({'error':'找不到功能。'}, 404)
            if self.headers.get('Content-Type','').split(';')[0] != 'application/json' or self.headers.get('Sec-Fetch-Site') == 'cross-site':
                return self.reply({'error':'不接受此請求。'}, 403)
            try:
                length = int(self.headers.get('Content-Length','0'))
                if not 0 < length <= 4096:
                    raise ValueError('請求大小錯誤。')
                data = json.loads(self.rfile.read(length))
                if not isinstance(data, dict) or not all(isinstance(data.get(k),str) for k in ('query','word')):
                    raise ValueError('資料格式錯誤。')
                if len(data['query']) > 120 or len(data['word']) > 40:
                    raise ValueError('輸入過長。')
                engine.confirm(data['query'], data['word'])
                self.reply({'saved':True})
            except (ValueError, UnicodeError) as e:
                self.reply({'error':str(e)}, 400)
            except sqlite3.Error:
                self.reply({'error':'儲存失敗，請重試；此次選詞尚未確認保存。'}, 500)
    return Handler

if __name__ == '__main__':
    engine = Engine()
    port = int(os.environ.get('PORT', '8000'))
    print(f'已啟動：http://localhost:{port}，請在 Ports 開啟瀏覽器。', flush=True)
    print(f'詞庫位置：{DB}；請將轉發連接埠維持 Private。', flush=True)
    ThreadingHTTPServer(('0.0.0.0', port), handler(engine)).serve_forever()
