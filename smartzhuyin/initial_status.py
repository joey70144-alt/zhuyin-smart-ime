"""Read-only check of initial-symbol dictionary and the example personal term."""
from pathlib import Path
import importlib.util
import json
import os
import sqlite3
import sys

if __name__=='__main__':
    try:
        root=Path(__file__).resolve().parent
        spec=importlib.util.spec_from_file_location('_smartzhuyin_initial_check',root/'core.py')
        core=importlib.util.module_from_spec(spec);sys.modules[spec.name]=core;spec.loader.exec_module(core)
        lex=core.Lexicon(root/'lexicon.sqlite3')
        if not lex.has_initials:raise RuntimeError('尚未放入含簡寫索引的新版 lexicon.sqlite3。')
        meta=json.loads((root/'lexicon-source.json').read_text(encoding='utf-8'))
        print('開頭注音索引：已啟用')
        print('索引讀音筆數：'+str(meta.get('initials_rows_indexed','unknown')))
        for q,w in [('ㄉㄗ','電子'),('ㄍㄔㄕ','工程師')]:
            if not any(word==w and tier==0.5 for word,reading,freq,tier,d in lex.matches(q,include_fuzzy=False)):
                raise RuntimeError('未找到測試簡寫：'+w)
            print(w+'：'+q+'（基礎詞庫可查到）')
        base=os.environ.get('LOCALAPPDATA')
        found=False
        file=Path(base)/'ZhuyinSmartIME/learning.sqlite3' if base else None
        if file and file.is_file():
            con=sqlite3.connect(file.resolve().as_uri()+'?mode=ro',uri=True)
            try:
                for reading, in con.execute("SELECT reading FROM custom_words WHERE word='夜羽'"):
                    if core.initial_key('夜羽',reading)=='ㄧㄩ':found=True
            finally:con.close()
        print('夜羽：'+('已登錄，可用 ㄧㄩ 查詢。' if found else '尚未找到可分音節的讀音；請先用完整注音選過一次夜羽。'))
        print('本工具只讀取狀態，不增加選詞次數。')
    except Exception as error:
        print('檢查未完成：'+str(error))
        raise SystemExit(1)
