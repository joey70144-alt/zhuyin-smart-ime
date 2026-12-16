"""AI-assisted project code. Experimental PIME adapter, not Windows-validated.

Implements PIME's TextService contract; does not copy framework implementation.
"""
import os
import json
import tempfile
from pathlib import Path
import sqlite3
from textService import TextService
from .core import Engine, KEYS
from .candidate_window import get_popup

VK_BACK, VK_TAB, VK_RETURN, VK_ESCAPE, VK_SPACE = 8, 9, 13, 27, 32
VK_PRIOR, VK_NEXT = 33, 34
VK_LEFT, VK_UP, VK_RIGHT, VK_DOWN = 37, 38, 39, 40
VK_SHIFT, VK_CONTROL, VK_MENU, VK_CAPITAL = 16, 17, 18, 20
VK_LWIN, VK_RWIN = 91, 92
VK_F1, VK_F9 = 112, 120
BUILD = '0.9.3'
SYMBOLS = {',':'，', '.':'。', ';':'；', ':':'：', '/':'？', '?':'？',
           '!':'！', '[':'「', ']':'」', '(':'（', ')':'）', '\\':'、',
           '-':'—', '=':'＝', '+':'＋', '*':'＊', '"':'＂', "'":'、', '`':'｀'}

def punctuation(event):
    if not event.isKeyDown(VK_CONTROL) or any(event.isKeyDown(k) for k in (VK_MENU,VK_LWIN,VK_RWIN)):
        return None
    if event.isKeyDown(VK_SHIFT):
        if event.keyCode==186:return '：'
    return {188:'，',190:'。',222:'、',186:'；'}.get(event.keyCode)



def user_database():
    base = os.environ.get('LOCALAPPDATA')
    if not base:
        raise RuntimeError('找不到 Windows LOCALAPPDATA，無法保存詞庫。')
    return Path(base) / 'ZhuyinSmartIME' / 'learning.sqlite3'


class SmartZhuyinService(TextService):
    def __init__(self, client, engine=None):
        super().__init__(client)
        self.engine = engine if engine is not None else Engine(user_database())
        self.buffer = ''
        self.rows = []
        self.cursor = 0
        self.symbol_mode = False
        self.navigation_events = 0
        self.list_open = False
        self.remainder_raw = False
        self.confirmed_parts = []
        self.popup = get_popup()
        self.write_status('loaded')

    def clear(self):
        self.confirmed_parts = []
        self.popup.hide(id(self))
        self.list_open = False
        self.remainder_raw = False
        self.symbol_mode = False
        self.buffer, self.rows, self.cursor = '', [], 0
        self.setCompositionString('')
        self.setCompositionCursor(0)
        self.setCandidateList([])
        self.setCandidateCursor(0)
        self.setShowCandidates(False)

    def onActivate(self):
        self.keyboardOpen = True
        self.setKeyboardOpen(True)
        self.clear()
        self.popup.hide(self.popup.owner)
        self.setSelKeys('')  # Digits are Zhuyin keys, not selection shortcuts.
        self.customizeUI(candPerRow=1, candUseCursor=True)
        self.write_status('activated')

    def onDeactivate(self):
        self.clear()
        self.write_status('deactivated')

    def onCompositionTerminated(self, forced):
        super().onCompositionTerminated(forced)
        if forced:
            self.clear()
            self.write_status('composition-cancelled')
        elif self.buffer:
            # PIME sends this for our graceful prefix commit too. The next
            # composition is already in Python state and must not be discarded.
            self.publish_candidates()
            self.write_status('remainder-continued')
        else:
            self.write_status('composition-ended')

    def onKeyboardStatusChanged(self, opened):
        self.keyboardOpen = opened
        if not opened:
            self.clear()

    def filterKeyDown(self, event):
        if not self.keyboardOpen:
            return False
        if any(event.isKeyDown(k) for k in (VK_MENU,VK_LWIN,VK_RWIN)):
            return False
        if event.isKeyDown(VK_CONTROL):
            return punctuation(event) is not None
        key = event.keyCode
        char = chr(event.charCode) if 0 < event.charCode <= 0x10ffff else ''
        if self.symbol_mode:
            return key in (VK_ESCAPE,VK_BACK) or (event.isPrintableChar())
        if punctuation(event):
            return True
        if char == '`':
            return True
        if self.rows and self.list_open and VK_F1 <= key <= VK_F9 and not event.isKeyDown(VK_SHIFT):
            return True
        # Navigation within our own composition must remain available even if
        # Caps Lock was toggled after composing. Ctrl/Alt/Win still bypass above.
        if self.buffer and key == VK_TAB:
            return True  # Shift+Tab moves backwards.
        if self.buffer and key in (VK_BACK,VK_RETURN,VK_ESCAPE,VK_SPACE,VK_UP,VK_DOWN,VK_LEFT,VK_RIGHT,VK_PRIOR,VK_NEXT):
            return not event.isKeyDown(VK_SHIFT)
        if event.isKeyDown(VK_SHIFT) or event.isKeyToggled(VK_CAPITAL):
            return False
        if 96 <= key <= 111:
            return False
        char = chr(event.charCode) if 0 < event.charCode <= 0x10ffff else ''
        return char in KEYS

    def refresh(self, open_list=False, remainder_raw=False):
        self.list_open = open_list
        self.remainder_raw = remainder_raw
        self.cursor = 0
        self.rows = self.engine.selection_candidates(self.buffer)[:120] if self.buffer else []
        self.publish_candidates()
        if len(self.buffer)==1:
            self.write_status('composition-started')

    @staticmethod
    def phonetics(value):
        return ''.join('ˉ' if c==' ' else KEYS.get(c,c) for c in value)

    def publish_candidates(self):
        raw=self.phonetics(self.buffer)
        row=self.rows[self.cursor] if self.rows else None
        # Fuzzy matches and completions never replace typed phonetics as preview.
        if self.remainder_raw:
            display=raw
        elif row and row.get('preview_safe',False):
            display=row['word']+self.phonetics(self.buffer[row['consumed']:])
        else:
            display=raw
        if self.symbol_mode:
            display += '〔標點：按 , . ; /〕'
        self.setCompositionString(display)
        self.setCompositionCursor(len(display))
        # Use an independent nonactivating popup; avoid duplicate PIME windows.
        self.setCandidateList([])
        self.setShowCandidates(False)
        start=(self.cursor//9)*9
        if self.list_open and self.rows and not self.symbol_mode:
            words=[r['word']+('（前段）' if r.get('partial') else '（簡寫）' if r.get('abbreviated') else '') for r in self.rows[start:start+9]]
            title='選字 '+str(start//9+1)+'/'+str((len(self.rows)+8)//9)+'　↑↓／Tab 選詞'
            self.popup.show(id(self),words,self.cursor-start,title)
        else:
            self.popup.hide(id(self))


    def write_status(self, event):
        # Only a current-state snapshot; never log raw keys, phrases, or drafts.
        base = os.environ.get('LOCALAPPDATA')
        if not base:
            return
        temp_path = None
        try:
            folder=Path(base)/'ZhuyinSmartIME';folder.mkdir(parents=True,exist_ok=True)
            state=dict(build=BUILD,event=event,composing=bool(self.buffer),
                       candidate_count=len(self.rows),cursor=self.cursor,
                       navigation_events=self.navigation_events,symbol_mode=self.symbol_mode,
                       list_open=self.list_open,popup_status=self.popup.status,remainder_raw=self.remainder_raw,confirmed_part_count=len(self.confirmed_parts))
            with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',dir=folder,
                                             prefix='runtime-',suffix='.tmp',delete=False) as out:
                temp_path=Path(out.name);json.dump(state,out,ensure_ascii=False)
            os.replace(temp_path,folder/'runtime-status.json')
        except OSError:
            pass
        finally:
            if temp_path is not None and temp_path.exists():
                try:temp_path.unlink()
                except OSError:pass

    def emit_punctuation(self, mark):
        word=''
        if self.buffer:
            if not self.rows:
                self.showMessage('目前注音沒有候選詞；請修正注音或按 Esc 取消後再輸入標點。')
                return
            if self.rows[self.cursor].get('partial'):
                self.symbol_mode=False;self.list_open=True;self.publish_candidates()
                self.write_status('finish-remainder-before-punctuation')
                return
            if not self.rows[self.cursor].get('preview_safe',False):
                self.list_open=True;self.publish_candidates();self.write_status('explicit-choice-needed')
                return
            word=self.rows[self.cursor]['word']
            try:self.engine.confirm_selection(self.buffer,self.rows[self.cursor],self.confirmed_parts)
            except (ValueError,sqlite3.Error):
                self.showMessage('選詞紀錄未保存，文字與標點尚未送出。')
                self.write_status('save-failed')
                return
        self.clear()
        self.setCommitString(word+mark)
        self.write_status('punctuation-committed')


    def confirm(self):
        if not self.rows:
            self.showMessage('沒有候選詞；請修改注音，或按 Esc 取消。')
            return
        if not self.list_open and not self.rows[self.cursor].get('preview_safe',False):
            self.list_open=True;self.publish_candidates();self.write_status('explicit-choice-needed')
            return
        row = self.rows[self.cursor]
        word = row['word']
        try:
            remaining=self.engine.confirm_selection(self.buffer,row,self.confirmed_parts)
        except (ValueError,sqlite3.Error):
            self.showMessage('選詞紀錄未保存，尚未送出文字；原注音保留。')
            return
        if remaining:
            self.confirmed_parts.append(dict(word=row['word'],reading=row['reading']))
            self.buffer=remaining
            self.symbol_mode=False
            try:
                self.refresh(open_list=True,remainder_raw=True)
            except (ValueError,sqlite3.Error):
                self.rows=[];self.cursor=0;self.list_open=False;self.remainder_raw=True
                self.publish_candidates()
            self.setCommitString(word)
            self.write_status('prefix-committed-remainder-kept')
        else:
            self.clear()
            self.setCommitString(word)
            self.write_status('word-committed')

    def onKeyDown(self, event):
        if not self.filterKeyDown(event):
            return False
        key = event.keyCode
        char = chr(event.charCode) if 0 < event.charCode <= 0x10ffff else ''
        if self.symbol_mode:
            if key in (VK_ESCAPE,VK_BACK):
                self.symbol_mode=False;self.publish_candidates()
            elif char in SYMBOLS:
                self.emit_punctuation(SYMBOLS[char])
            else:
                self.showMessage('標點模式：按逗號、句號、分號或斜線；Esc 取消。')
            return True
        mark=punctuation(event)
        if mark:
            self.emit_punctuation(mark)
            return True
        if char == '`':
            self.symbol_mode=True;self.publish_candidates();self.write_status('symbol-prefix')
            return True
        if self.rows and self.list_open and VK_F1<=key<=VK_F9:
            index=(self.cursor//9)*9+key-VK_F1
            if index<len(self.rows):
                self.cursor=index;self.confirm()
            return True
        if key == VK_ESCAPE:
            if self.list_open:
                self.list_open=False;self.publish_candidates()
            else:
                self.clear()
        elif key == VK_BACK:
            self.buffer = self.buffer[:-1]
            self.refresh()
        elif key == VK_SPACE:
            # A space closes the current syllable as tone 1, never selects text.
            if self.buffer and self.buffer[-1] not in '6347 ˉˊˇˋ˙':
                self.buffer += ' '
                self.refresh()
                self.write_status('first-tone-entered')
        elif key == VK_RETURN:
            self.confirm()
        elif key in (VK_UP,VK_DOWN,VK_LEFT,VK_RIGHT,VK_TAB,VK_PRIOR,VK_NEXT):
            if self.rows:
                if not self.list_open:
                    self.list_open=True
                elif key == VK_NEXT:
                    next_page=(self.cursor//9+1)*9
                    self.cursor=next_page if next_page<len(self.rows) else 0
                elif key == VK_PRIOR:
                    self.cursor=(self.cursor//9-1)*9 if self.cursor>=9 else ((len(self.rows)-1)//9)*9
                else:
                    delta = -1 if key in (VK_UP,VK_LEFT) or (key == VK_TAB and event.isKeyDown(VK_SHIFT)) else 1
                    self.cursor = (self.cursor + delta) % len(self.rows)
                self.publish_candidates()
                self.navigation_events += 1
                self.write_status('candidate-navigation')
        elif len(self.buffer) < 120:
            self.buffer += chr(event.charCode)
            self.refresh()
        return True
