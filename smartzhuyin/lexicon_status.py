"""Read-only installed lexicon check, including isolated embedded Python.

Load the adjacent core by its absolute file path; never depend on sys.path
including the directory of this script. Does not open the personal database.
"""
from pathlib import Path
import hashlib
import importlib.util
import json
import sys


def main():
    root = Path(__file__).resolve().parent
    required = ['core.py', 'lexicon.sqlite3', 'lexicon-source.json']
    missing = [name for name in required if not (root / name).is_file()]
    if missing:
        raise FileNotFoundError('同一資料夾缺少：' + '、'.join(missing) + '。請從詞庫更新包補齊；不要另建一層 smartzhuyin 資料夾。')
    spec = importlib.util.spec_from_file_location('_smartzhuyin_lexicon_check_core', root / 'core.py')
    if spec is None or spec.loader is None:
        raise ImportError('無法載入同資料夾的 core.py。')
    core = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = core
    spec.loader.exec_module(core)
    if not hasattr(core, 'Lexicon'):
        raise ImportError('core.py 仍是舊版，請取代為詞庫更新包內的 core.py。')
    meta = json.loads((root / 'lexicon-source.json').read_text(encoding='utf-8'))
    with (root / 'lexicon.sqlite3').open('rb') as file:
        digest = hashlib.sha256()
        for block in iter(lambda: file.read(1024 * 1024), b''):
            digest.update(block)
    if digest.hexdigest() != meta['sqlite_sha256']:
        raise ValueError('詞庫檔案校驗不符，請從同一更新包重新複製 lexicon.sqlite3 與 lexicon-source.json。')
    lex = core.Lexicon(root / 'lexicon.sqlite3')
    if lex.size != meta['entries']:
        raise ValueError('詞庫筆數不符，請重新複製同一更新包的詞庫檔案。')
    print('檢查工具 0.4.1：已從指定位置載入 core.py')
    print('詞庫檔案校驗：通過')
    print('字詞讀音組合：' + str(lex.size))
    print('不同字詞數：' + str(meta['unique_words']))
    print('來源：McBopomofo / MIT')
    for query, word in [('ㄉㄚㄒㄩㄝ', '大學'), ('ㄉㄧㄢㄗ', '電子'), ('ㄍㄨㄥㄔㄥㄕ', '工程師')]:
        if word not in {row[0] for row in lex.matches(query, include_fuzzy=False)}:
            raise ValueError('詞庫範例未找到：' + word)
        print('已找到：' + word)
    print('檢查完成。此檢查不代表 Windows 候選視窗已通過實測。')


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print('未完成：' + str(error))
        raise SystemExit(1)
