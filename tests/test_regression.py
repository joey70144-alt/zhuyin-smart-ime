import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
LEXICON=os.environ.get('SMARTZH_LEXICON','')
API=os.environ.get('PIME_TEXTSERVICE','')
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);sys.modules[name]=m;spec.loader.exec_module(m);return m
package=types.ModuleType('smartzhuyin');package.__path__=[str(ROOT/'smartzhuyin')];sys.modules['smartzhuyin']=package
core=load('smartzhuyin.core',ROOT/'smartzhuyin/core.py')
window=load('smartzhuyin.candidate_window',ROOT/'smartzhuyin/candidate_window.py')
if API and Path(API).is_file():
    load('textService',API)
    service=load('smartzhuyin.service',ROOT/'smartzhuyin/service.py')

@unittest.skipUnless(Path(LEXICON).is_file(),'需要指定 SMARTZH_LEXICON')
class CompositionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/'user.sqlite3'
        self.engine=core.Engine(self.path,lexicon_path=LEXICON)
    def tearDown(self):self.tmp.cleanup()
    def test_have_a_way_does_not_insert_zi(self):
        rows=self.engine.candidates('u.3104z83')
        self.assertEqual(rows[0]['word'],'有辦法')
        self.assertTrue(rows[0]['preview_safe'])
        for row in rows:
            if row['preview_safe']:
                self.assertEqual(core.normalize(row['reading']),core.normalize('u.3104z83'))
        auto=next((r for r in rows if r['word']=='自有辦法'),None)
        if auto:self.assertFalse(auto['preview_safe'])
    def test_confirmed_composition_learns_reading_and_roundtrips(self):
        self.assertEqual(self.engine.custom_words(),[])
        self.engine.confirm('u.3104z83','有辦法')
        self.assertEqual(self.engine.records()[0]['count'],1)
        self.assertIn('有辦法',[r['word'] for r in self.engine.custom_words()])
        other=core.Engine(Path(self.tmp.name)/'restore.sqlite3',lexicon_path=LEXICON)
        state=self.engine.export_state();other.import_state(state);other.import_state(state)
        self.assertEqual(other.export_state(),state)
    def test_frequent_longer_word_cannot_enter_preview(self):
        with self.engine.connect() as con:
            con.execute("INSERT INTO selections VALUES ('自有辦法',999,'2026-12-13T00:00:00Z')")
        self.assertEqual(self.engine.candidates('u.3104z83')[0]['word'],'有辦法')

    def test_explicit_wrong_tone_does_not_auto_preview(self):
        rows=self.engine.candidates('ㄉㄧㄢˋㄗˊ')
        row=next(r for r in rows if r['word']=='電子')
        self.assertFalse(row['preview_safe'])

    def test_common_words_still_exact(self):
        self.assertEqual(self.engine.candidates('2u04y3')[0]['word'],'電子')
        self.assertEqual(self.engine.candidates('284vm,6')[0]['word'],'大學')
    def test_derived_reading_covers_all_and_only_input(self):
        for query in ['ㄧㄡˇㄅㄢˋㄈㄚˇ','ㄇㄟˊㄧㄡˇㄅㄢˋㄈㄚˇ','ㄧㄡˇㄧㄍㄜ˙']:
            for word,reading,freq,tier,d in self.engine.lexicon.compose(core.normalize(query),query):
                self.assertEqual(core.normalize(reading),core.normalize(query))
    def test_fuzzy_still_available_but_not_preview_safe(self):
        rows=self.engine.candidates('ㄉㄚㄒㄧㄝ')
        target=next(r for r in rows if r['word']=='大學')
        self.assertFalse(target['preview_safe'])

@unittest.skipUnless(Path(LEXICON).is_file() and API and Path(API).is_file(),'需要上游 PIME API 與詞庫')
class ServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.patch=patch.dict(os.environ,{'LOCALAPPDATA':self.tmp.name});self.patch.start()
        self.engine=core.Engine(Path(self.tmp.name)/'user.sqlite3',lexicon_path=LEXICON)
        self.popup=window.MemoryPopup()
        with patch.object(service,'get_popup',return_value=self.popup):self.ime=service.SmartZhuyinService(None,self.engine)
        self.ime.handleRequest(dict(method='onActivate',isKeyboardOpen=True))
    def tearDown(self):self.patch.stop();self.tmp.cleanup()
    def key(self,key,char=0,held=()):
        states=[0]*256
        for k in held:states[k]=128
        msg=dict(keyCode=key,charCode=char,repeatCount=1,scanCode=0,isExtended=False,keyStates=states)
        accepted=self.ime.handleRequest(dict(method='filterKeyDown',**msg))
        if not accepted['return']:return accepted
        return self.ime.handleRequest(dict(method='onKeyDown',**msg))
    def type(self,value):
        for c in value:
            key={',':188,'.':190,';':186,'/':191,'`':192}.get(c,ord(c.upper()))
            reply=self.key(key,ord(c))
        return reply
    def test_preview_never_auto_inserts_extra_phrase(self):
        result=self.type('u.3104z83')
        self.assertEqual(result['compositionString'],'有辦法')
        self.assertEqual(self.popup.items,())
        self.assertEqual(self.key(13)['commitString'],'有辦法')
    def test_down_opens_list_tab_moves_and_enter_commits(self):
        self.type('2u04y3')
        self.assertFalse(self.ime.list_open)
        self.key(40)
        self.assertTrue(self.ime.list_open)
        self.assertEqual(self.popup.items[0],'電子')
        self.key(9)
        target=self.ime.rows[1]['word']
        self.assertEqual(self.popup.selected,1)
        self.assertEqual(self.key(13)['commitString'],target)
        self.assertEqual(self.popup.items,())
    def test_escape_closes_only_list(self):
        self.type('2u04y3');original=self.ime.buffer
        self.key(40);self.key(27)
        self.assertFalse(self.ime.list_open)
        self.assertEqual(self.ime.buffer,original)
        self.assertEqual(self.popup.items,())
    def test_ctrl_punctuation_and_shift_passthrough(self):
        for key,char,expected in [(188,',','，'),(190,'.','。'),(186,';','；'),(222,"'",'、')]:
            self.assertEqual(self.key(key,ord(char),(17,))['commitString'],expected)
        self.assertFalse(self.key(188,ord('<'),(16,))['return'])
        self.assertFalse(self.key(67,3,(17,))['return'])
        self.assertFalse(self.key(191,ord('/'),(17,))['return'])
        self.assertFalse(self.key(191,ord('?'),(17,16))['return'])
        self.assertEqual(self.engine.records(),[])
        self.assertEqual(self.key(188,0,(17,))['commitString'],'，')
    def test_ctrl_punctuation_confirms_only_safe_preview(self):
        self.type('u.3104z83')
        self.assertEqual(self.key(188,ord(','),(17,))['commitString'],'有辦法，')
        self.assertEqual(self.engine.records()[0]['count'],1)
    def test_fuzzy_enter_opens_list_instead_of_silent_replacement(self):
        self.type('28vuk')  # ㄉㄚㄒㄧㄜ, deliberately non-exact.
        self.ime.rows=[dict(word='自有辦法',reading='ㄗㄧㄡㄅㄢㄈㄚ',preview_safe=False)]
        self.ime.cursor=0
        self.ime.publish_candidates()
        self.assertNotEqual(self.ime.compositionString,'自有辦法')
        result=self.key(13)
        self.assertNotIn('commitString',result)
        self.assertTrue(self.ime.list_open)
    def test_function_key_requires_open_list(self):
        self.type('2u04y3')
        self.assertFalse(self.key(113)['return'])
        self.key(40)
        target=self.ime.rows[1]['word']
        self.assertEqual(self.key(113)['commitString'],target)
    def test_deactivation_hides_only_own_popup(self):
        self.type('2u04y3');self.key(40)
        self.ime.handleRequest(dict(method='onDeactivate'))
        self.assertEqual(self.popup.items,())
    def test_page_down_changes_visible_slice(self):
        self.type('g');self.key(40);self.key(34)
        self.assertEqual(self.popup.items[0],self.ime.rows[9]['word'])
        self.assertEqual(self.popup.selected,0)
    def test_runtime_snapshot_no_input_text(self):
        self.type('2u04y3');self.key(40);self.key(9)
        value=(Path(self.tmp.name)/'ZhuyinSmartIME/runtime-status.json').read_text()
        self.assertNotIn('電子',value)
        self.assertEqual(json.loads(value)['build'],'0.9.3')

if __name__=='__main__':unittest.main()
