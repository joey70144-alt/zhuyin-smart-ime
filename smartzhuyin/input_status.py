"""Read only installed version and a non-text runtime snapshot."""
from pathlib import Path
import ast
import json
import os

if __name__=='__main__':
    try:
        root=Path(__file__).resolve().parent
        tree=ast.parse((root/'service.py').read_text(encoding='utf-8'))
        build='unknown'
        for node in tree.body:
            if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='BUILD' for t in node.targets):
                build=ast.literal_eval(node.value)
        print('已安裝的模組版本：'+str(build))
        base=os.environ.get('LOCALAPPDATA')
        if not base:raise RuntimeError('找不到 LOCALAPPDATA。')
        file=Path(base)/'ZhuyinSmartIME'/'runtime-status.json'
        if not file.is_file():
            print('尚無新版執行狀態。請重新啟動電腦，再切換智慧注音後重試。')
        else:
            state=json.loads(file.read_text(encoding='utf-8'))
            for key,label in [('build','已載入版本'),('event','最近事件'),('composing','組字中'),('candidate_count','候選數量'),('cursor','候選索引'),('navigation_events','已處理選詞次數'),('symbol_mode','標點模式'),('list_open','清單展開狀態'),('popup_status','候選視窗狀態'),('remainder_raw','保留後段注音'),('confirmed_part_count','待合併的已選段數')]:
                print(label+'：'+str(state.get(key,'unknown')))
            print('只顯示狀態數值；未讀取或輸出你輸入的文字。')
    except Exception as error:
        print('無法讀取狀態：'+str(error))
        raise SystemExit(1)
