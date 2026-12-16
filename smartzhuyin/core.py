"""Indexed local Zhuyin learning core. Python standard library only."""
import json
import unicodedata
from datetime import datetime
import os
from pathlib import Path
import sqlite3
import math
from contextlib import closing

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


def reading_initials(reading):
    """First Zhuyin symbol per annotated syllable, not Latin initials."""
    result=[];first=None
    for c in reading:
        if 'ㄅ'<=c<='ㄩ':
            if first is None:first=c
        elif c.isspace() or c in 'ˉˊˇˋ˙':
            if first is not None:result.append(first);first=None
    if first is not None:result.append(first)
    return ''.join(result)


def initial_key(word,reading):
    key=reading_initials(reading)
    hanzi=all('\u3400'<=c<='\u9fff' or '\U00020000'<=c<='\U000323af' or c=='〇' for c in word)
    # Old compact readings may omit first-tone boundaries. Do not guess them.
    if hanzi and len(key)!=len(word):return None
    return key if 1<=len(key)<=40 else None

LEXICON_PATH = ROOT / 'lexicon.sqlite3'
MAX_CANDIDATES = 60

class Lexicon:
    """Read-only indexed base dictionary; user learning stays in another DB."""
    def __init__(self, path=LEXICON_PATH):
        self.path = Path(path).resolve()
        if not self.path.is_file():
            raise FileNotFoundError('缺少 lexicon.sqlite3，請完整複製詞庫更新檔。')
        self.uri = self.path.as_uri() + '?mode=ro&immutable=1'
        with closing(self.connect()) as con:
            self.size = con.execute('SELECT count(*) FROM entries').fetchone()[0]
            columns={row[1] for row in con.execute('PRAGMA table_info(entries)')}
            index=con.execute("SELECT 1 FROM sqlite_master WHERE type='index' AND name='initials_index'").fetchone()
            self.has_initials=('initials' in columns and bool(index))

    def connect(self):
        return sqlite3.connect(self.uri, uri=True)

    def matches(self, q, include_fuzzy=True, include_initials=True):
        with closing(self.connect()) as con:
            # Indexed equality and prefix range; never scan the full lexicon.
            exact = [(w,r,f,0,0) for w,r,f in con.execute(
                'SELECT word,reading,freq FROM entries WHERE phonetic=?',(q,))]
            result = list(exact)
            if len(q)>=2:
                result.extend((w,r,f,1,0) for w,r,f in con.execute(
                    'SELECT word,reading,freq FROM entries WHERE phonetic>? AND phonetic<?',(q,q+'\uffff')))
            if include_fuzzy and len({w for w,r,f,t,d in exact})<MAX_CANDIDATES:
                edits = one_edit_keys(q)
                keys = sorted(edits)
                for start in range(0,len(keys),400):
                    batch=keys[start:start+400]
                    query='SELECT word,reading,freq,phonetic FROM entries WHERE phonetic IN ('+','.join('?' for _ in batch)+')'
                    result.extend((w,r,f,2,edits[k]) for w,r,f,k in con.execute(query,batch))
            if include_initials and self.has_initials and 1<=len(q)<=40:
                result.extend((w,r,f,0.5,0) for w,r,f in con.execute(
                    'SELECT word,reading,freq FROM entries WHERE initials=?',(q,)))
        return result

    def compose(self, q, query):
        # Exact phonetic segmentation only: do not insert, omit or complete sounds.
        if not 2<=len(q)<=48:
            return []
        segments={q[i:j] for i in range(len(q)) for j in range(i+1,min(len(q),i+24)+1)}
        lookup={}
        keys=sorted(segments)
        requested=tone_signature(query)
        with closing(self.connect()) as con:
            for start in range(0,len(keys),400):
                batch=keys[start:start+400]
                sql='SELECT word,reading,freq,phonetic FROM entries WHERE phonetic IN ('+','.join('?' for _ in batch)+')'
                for word,reading,freq,key in con.execute(sql,batch):
                    if any('ㄅ'<=c<='ㄩ' for c in word):
                        continue
                    lookup.setdefault(key,[]).append((word,reading,freq))
        paths=[[] for _ in range(len(q)+1)]
        paths[0]=[(0,0,0.0,'',(),10**12)]
        for end in range(1,len(q)+1):
            options=[]
            for start in range(max(0,end-24),end):
                if not paths[start]:continue
                entries=lookup.get(q[start:end],[])
                local={offset-start:tone for offset,tone in requested.items() if start<offset<=end}
                ordered=[]
                for word,reading,freq in entries:
                    tones=tone_signature(reading,default_first=True)
                    penalty=sum(tones.get(offset,'')!=tone for offset,tone in local.items())
                    ordered.append((penalty,-freq,word,reading,freq))
                for penalty,_,word,reading,freq in sorted(ordered)[:8]:
                    for cost,parts,score,text,readings,minfreq in paths[start]:
                        if len(text+word)>40:continue
                        options.append((cost+penalty,parts+1,score-math.log1p(freq),text+word,readings+(reading,),min(minfreq,freq)))
            unique={}
            for value in sorted(options):
                if value[3] not in unique:unique[value[3]]=value
                if len(unique)==8:break
            paths[end]=list(unique.values())
        return [(text,' '.join(readings),int(math.exp(-score/parts)),0,parts-1) for cost,parts,score,text,readings,freq in paths[-1] if parts>1]

    def known_words(self, words):
        words=sorted(set(words));known=set()
        with closing(self.connect()) as con:
            for start in range(0,len(words),400):
                batch=words[start:start+400]
                if batch:
                    known.update(w for w, in con.execute('SELECT DISTINCT word FROM entries WHERE word IN ('+','.join('?' for _ in batch)+')',batch))
        return known


def one_edit_keys(q):
    """One symbol insertion/deletion/replacement, plus adjacent transposition."""
    alphabet=''.join(chr(i) for i in range(ord('ㄅ'),ord('ㄩ')+1))
    edits={}
    for i in range(len(q)+1):
        left,right=q[:i],q[i:]
        if right:
            edits[left+right[1:]]=1
            for c in alphabet:
                if c!=right[0]:edits[left+c+right[1:]]=1
        for c in alphabet:edits[left+c+right]=1
    if len(q)>=6:
        for i in range(len(q)-1):
            if q[i]!=q[i+1]:
                k=q[:i]+q[i+1]+q[i]+q[i+2:]
                edits[k]=min(edits.get(k,2),2)
    edits.pop(q,None)
    edits.pop('',None)
    return edits


def tone_signature(value, default_first=False):
    value=value.lower()  # Keep trailing first-tone spaces in keyboard input.
    if value and all(c in KEYS or c.isspace() for c in value):
        value=''.join(KEYS.get(c,'ˉ' if c.isspace() else c) for c in value)
    count=0;start=0;tones={};neutral=False
    for c in value:
        if 'ㄅ'<=c<='ㄩ':
            count+=1
        elif c in 'ˉˊˇˋ˙':
            if c=='˙' and count==start:
                neutral=True
            elif count>start:
                tones[count]=c;start=count;neutral=False
        elif c.isspace():
            if count>start:
                tones[count]='˙' if neutral else 'ˉ'
            start=count;neutral=False
    if count>start and (default_first or neutral):
        tones[count]='˙' if neutral else 'ˉ'
    return tones


def first_complete_prefix(query):
    """The first tone-delimited prefix, including its tone/space separator."""
    keyboard=all(c.lower() in KEYS or c.isspace() for c in query)
    sound=False
    for index,c in enumerate(query):
        glyph=KEYS.get(c.lower(),c) if keyboard else c
        if 'ㄅ'<=glyph<='ㄩ':
            sound=True
        elif sound and (glyph in 'ˉˊˇˋ˙' or c.isspace()):
            cut=index+1
            while cut<len(query) and query[cut].isspace():cut+=1
            if normalize(query[cut:]):return cut
            return None
    return None


class Engine:
    def __init__(self, path=DB, lexicon_path=LEXICON_PATH):
        self.lexicon = Lexicon(lexicon_path)
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as con:
            con.execute('CREATE TABLE IF NOT EXISTS selections '
                        '(word TEXT PRIMARY KEY, count INTEGER NOT NULL, last_used TEXT NOT NULL)')
            con.execute('CREATE TABLE IF NOT EXISTS custom_words '
                        '(word TEXT NOT NULL, reading TEXT NOT NULL, PRIMARY KEY(word,reading))')

    def connect(self):
        return sqlite3.connect(self.path, timeout=10)

    def records(self):
        with self.connect() as con:
            return [dict(word=w, count=c, last_used=t) for w,c,t in con.execute(
                'SELECT word,count,last_used FROM selections ORDER BY count DESC,word')]

    def candidates(self, query):
        q = normalize(query)
        if not q or len(q)>120:
            return []
        counts = {r['word']: r['count'] for r in self.records()}
        allow_initials=not tone_signature(query)
        entries = self.lexicon.matches(q,include_initials=allow_initials)
        composed=set()
        if not any(tier==0 for word,reading,freq,tier,d in entries):
            derived=self.lexicon.compose(q,query)
            composed={(word,reading) for word,reading,freq,tier,d in derived}
            entries.extend(derived)
        # Custom words remain supported without altering the base dictionary.
        custom_abbreviations=set()
        for row in self.custom_words():
            word,reading = row['word'],row['reading']
            r=normalize(reading);d=distance(q,r)
            prefix=len(q)>=2 and r.startswith(q)
            if d<=max(1,min(2,len(q)//3)) or prefix:
                tier=0 if q==r else 1 if prefix else 2
                entries.append((word,reading,0,tier,0 if prefix else d))
            if allow_initials and 1<=len(q)<=40 and initial_key(word,reading)==q:
                entries.append((word,reading,0,0.5,0))
                custom_abbreviations.add((word,reading))
        requested_tones=tone_signature(query)
        best={}
        for word,reading,freq,tier,d in entries:
            source_tones=tone_signature(reading,default_first=True) if requested_tones and tier==0 else {}
            tone_cost=sum(source_tones.get(offset,'')!=tone for offset,tone in requested_tones.items()) if tier==0 else 0
            rank=(tier,tone_cost,d,-counts.get(word,0),-int(tier==0.5 and (word,reading) in custom_abbreviations),-freq,len(word),word,reading)
            if word not in best or rank<best[word][0]:
                best[word]=(rank,dict(word=word,reading=reading,count=counts.get(word,0),preview_safe=(tier==0 and normalize(reading)==q and tone_cost==0),abbreviated=(tier==0.5),composed=((word,reading) in composed)))
        ordered=sorted(best.values(),key=lambda value:value[0])
        abbreviated=[value for value in ordered if value[1]['abbreviated']]
        if not abbreviated:
            return [value[1] for value in ordered[:MAX_CANDIDATES]]
        exact=[value for value in ordered if value[0][0]==0]
        other=[value for value in ordered if value[0][0] not in (0,0.5)]
        mixed=[]
        for block in range(max((len(exact)+2)//3,(len(abbreviated)+5)//6)):
            mixed.extend(exact[block*3:block*3+3]+abbreviated[block*6:block*6+6])
        mixed.extend(other)
        return [value[1] for value in mixed[:MAX_CANDIDATES]]

    def selection_candidates(self, query):
        whole=[dict(row,lookup_query=query,consumed=len(query),partial=False)
               for row in self.candidates(query)]
        cut=first_complete_prefix(query)
        if cut is None:
            return whole
        head=query[:cut]
        prefix=[dict(row,lookup_query=head,consumed=cut,partial=True)
                for row in self.candidates(head) if row.get('preview_safe') or
                (len(row['word'])==1 and distance(normalize(head),normalize(row['reading']))<=1)]
        if not prefix:return whole
        prefix_words={row['word'] for row in prefix}
        # A shorter exact prefix must not also occur as a whole-input fuzzy
        # candidate that would consume and discard the remaining phonetics.
        whole=[row for row in whole if row['word'] not in prefix_words or row.get('preview_safe')]
        result=[];seen=set()
        # Keep phrase suggestions while exposing single-syllable choices on page 1.
        rounds=max((len(whole)+2)//3,(len(prefix)+5)//6)
        for block in range(rounds):
            for row in whole[block*3:block*3+3]+prefix[block*6:block*6+6]:
                key=(row['word'],row['consumed'])
                if key not in seen:
                    result.append(row);seen.add(key)
        return result[:MAX_CANDIDATES*2]

    def confirm_selection(self, query, row, prior_parts=()):
        selected=next((candidate for candidate in self.selection_candidates(query)
            if candidate['word']==row.get('word') and candidate['consumed']==row.get('consumed')
            and candidate['lookup_query']==row.get('lookup_query')),None)
        if selected is None:
            raise ValueError('選字已改變，請重新開啟清單。')
        remaining=query[selected['consumed']:]
        self._save_choice(selected,prior_parts if not remaining else ())
        return remaining

    def confirm(self, query, word):
        selected=next((row for row in self.candidates(query) if row['word']==word),None)
        if selected is None:
            raise ValueError('此詞不在目前候選清單內，請重新搜尋。')
        self._save_choice(selected)

    def _save_choice(self, selected, prior_parts=()):
        word=selected['word']
        learned=[]
        if selected.get('composed'):
            learned.append((word,selected['reading']))
        phrase_word=None
        if isinstance(prior_parts,(list,tuple)) and len(prior_parts)>120:
            prior_parts=()
        if prior_parts:
            if not isinstance(prior_parts,(list,tuple)):
                raise ValueError('分段選詞狀態錯誤。')
            pieces=[];readings=[]
            for part in prior_parts:
                if not isinstance(part,dict):raise ValueError('分段選詞狀態錯誤。')
                pieces.append(valid_word(part.get('word')))
                readings.append(valid_reading(part.get('reading')))
            pieces.append(word);readings.append(selected['reading'])
            combined=''.join(pieces);reading=' '.join(readings)
            # Long sentences are still committed, but not learned as a single term.
            if 1<len(combined)<=40 and len(reading)<=120:
                phrase_word=valid_word(combined);reading=valid_reading(reading)
                with closing(self.lexicon.connect()) as base:
                    exists=base.execute('SELECT 1 FROM entries WHERE word=? AND reading=?',(phrase_word,reading)).fetchone()
                if not exists:learned.append((phrase_word,reading))
        with self.connect() as con:
            con.execute('BEGIN IMMEDIATE')
            missing=[]
            for entry in set(learned):
                if not con.execute('SELECT 1 FROM custom_words WHERE word=? AND reading=?',entry).fetchone():
                    missing.append(entry)
            if missing and con.execute('SELECT count(*) FROM custom_words').fetchone()[0]+len(missing)>5000:
                raise ValueError('個人詞庫已達 5000 筆，本次完整詞尚未保存。')
            con.executemany('INSERT INTO custom_words VALUES (?,?)',missing)
            con.execute("INSERT INTO selections VALUES (?,1,strftime('%Y-%m-%dT%H:%M:%SZ','now')) "
                        "ON CONFLICT(word) DO UPDATE SET count=count+1,last_used=excluded.last_used",(word,))
            if phrase_word and phrase_word!=word:
                con.execute("INSERT INTO selections VALUES (?,1,strftime('%Y-%m-%dT%H:%M:%SZ','now')) "
                            "ON CONFLICT(word) DO UPDATE SET count=count+1,last_used=excluded.last_used",(phrase_word,))

    def custom_words(self):
        with self.connect() as con:
            return [dict(word=w, reading=r) for w,r in con.execute(
                'SELECT word,reading FROM custom_words ORDER BY word,reading')]

    def add_word(self, word, reading):
        word, reading = valid_word(word), valid_reading(reading)
        with self.connect() as con:
            con.execute('BEGIN IMMEDIATE')
            exists = con.execute('SELECT 1 FROM custom_words WHERE word=? AND reading=?', (word,reading)).fetchone()
            if (word,reading) in WORDS or exists:
                return False
            if con.execute('SELECT count(*) FROM custom_words').fetchone()[0] >= 5000:
                raise ValueError('本版自訂詞上限為 5000 筆。')
            con.execute('INSERT INTO custom_words VALUES (?,?)', (word,reading))
        return True

    def export_state(self):
        with self.connect() as con:
            con.execute('BEGIN')
            selections = [dict(word=w,count=c,last_used=t) for w,c,t in con.execute(
                'SELECT word,count,last_used FROM selections ORDER BY word')]
            custom = [dict(word=w,reading=r) for w,r in con.execute(
                'SELECT word,reading FROM custom_words ORDER BY word,reading')]
        return dict(version=2, selections=selections, custom_words=custom)

    def import_state(self, data):
        if not isinstance(data, dict) or type(data.get('version')) is not int or data['version'] not in (1,2):
            raise ValueError('只支援第 1 或第 2 版詞庫備份 JSON。')
        records = data.get('selections')
        custom = data.get('custom_words', []) if data['version'] == 2 else []
        if not isinstance(records, list) or not isinstance(custom, list) or len(records)>200000 or len(custom)>5000:
            raise ValueError('備份清單格式錯誤或超過本版筆數上限。')
        words, selections = set(), []
        for row in custom:
            if not isinstance(row,dict):
                raise ValueError('自訂詞格式錯誤。')
            words.add((valid_word(row.get('word')), valid_reading(row.get('reading'))))
        seen = set()
        for row in records:
            if not isinstance(row,dict):
                raise ValueError('選詞紀錄格式錯誤。')
            w = valid_word(row.get('word')); count = row.get('count')
            if w in seen or type(count) is not int or not 1 <= count <= 10**12:
                raise ValueError('選詞次數錯誤或詞彙重複。')
            seen.add(w)
            selections.append((w,count,valid_time(row.get('last_used'))))
        # Validate the full file before mutating; merge all rows in one transaction.
        with self.connect() as con:
            con.execute('BEGIN IMMEDIATE')
            current = set(con.execute('SELECT word,reading FROM custom_words'))
            merged = current | words
            if len(merged)>5000:
                raise ValueError('合併後自訂詞超過 5000 筆。')
            known = self.lexicon.known_words(w for w,c,t in selections) | {w for w,r in WORDS} | {w for w,r in merged}
            if any(w not in known for w,c,t in selections):
                raise ValueError('備份包含缺少讀音的未知詞彙，已取消還原。')
            con.executemany('INSERT OR IGNORE INTO custom_words VALUES (?,?)', sorted(words))
            con.executemany('INSERT INTO selections VALUES (?,?,?) ON CONFLICT(word) DO UPDATE SET '
                            'count=max(selections.count,excluded.count), '
                            'last_used=max(selections.last_used,excluded.last_used)', selections)
        return dict(custom_added=len(words-current), records_merged=len(selections))


def valid_word(value):
    if not isinstance(value, str):
        raise ValueError('詞彙必須是文字。')
    value = value.strip()
    if not 1 <= len(value) <= 40 or any(c.isspace() or unicodedata.category(c).startswith('C') for c in value):
        raise ValueError('詞彙須為 1～40 字，不能含空白或控制字元。')
    return value


def valid_reading(value):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= 120:
        raise ValueError('注音須為 1～120 個字元。')
    value = value.strip().lower()
    if all(c in KEYS or c.isspace() for c in value):
        value = ''.join(KEYS.get(c, ' ') for c in value)
    if any(not ('ㄅ' <= c <= 'ㄩ' or c in 'ˉˊˇˋ˙' or c.isspace()) for c in value) or not normalize(value):
        raise ValueError('讀音只能填入注音符號或標準注音鍵位。')
    return ' '.join(value.split())


def valid_time(value):
    if not isinstance(value, str):
        raise ValueError('備份時間格式錯誤。')
    try:
        parsed = datetime.strptime(value, '%Y-%m-%dT%H:%M:%SZ')
    except ValueError:
        raise ValueError('備份時間格式錯誤。') from None
    if parsed.strftime('%Y-%m-%dT%H:%M:%SZ') != value:
        raise ValueError('備份時間格式錯誤。')
    return value

