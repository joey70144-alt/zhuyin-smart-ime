import importlib.util
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
LEX=os.environ.get('SMARTZH_LEXICON','');API=os.environ.get('PIME_TEXTSERVICE','')
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);sys.modules[name]=m;spec.loader.exec_module(m);return m
package=types.ModuleType('initial_test_package');package.__path__=[str(ROOT/'smartzhuyin')];sys.modules[package.__name__]=package
core=load('initial_test_package.core',ROOT/'smartzhuyin/core.py')
window=load('initial_test_package.candidate_window',ROOT/'smartzhuyin/candidate_window.py')
READY=bool(API and LEX and Path(API).is_file() and Path(LEX).is_file())
if READY:
    load('textService',API);svc=load('initial_test_package.service',ROOT/'smartzhuyin/service.py')

class ReadingTests(unittest.TestCase):
    def test_first_symbol_per_syllable(self):
        for value,result in [('ㄧㄝˋ ㄩˇ','ㄧㄩ'),('ㄧㄝˋㄩˇ','ㄧㄩ'),('ㄍㄨㄥ ㄔㄥˊ ㄕ','ㄍㄔㄕ'),('ㄉㄧㄢˋ ㄗˇ','ㄉㄗ')]:
            self.assertEqual(core.reading_initials(value),result)
    def test_ambiguous_compact_reading_is_not_guessed(self):
        self.assertIsNone(core.initial_key('工程師','ㄍㄨㄥㄔㄥˊㄕ'))
        self.assertEqual(core.initial_key('工程師','ㄍㄨㄥ ㄔㄥˊ ㄕ'),'ㄍㄔㄕ')

@unittest.skipUnless(Path(LEX).is_file(),'需要含簡寫索引的詞庫')
class InitialLookupTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.engine=core.Engine(Path(self.tmp.name)/'u.sqlite3',lexicon_path=LEX)
    def tearDown(self):self.tmp.cleanup()
    def add_night_yu(self):self.engine.add_word('夜羽','ㄧㄝˋ ㄩˇ')
    def test_personal_phrase_initials_visible_on_first_page(self):
        self.add_night_yu();self.engine.confirm('u,4m3','夜羽')
        for query in ['um','ㄧㄩ']:
            rows=self.engine.candidates(query)
            row=next(r for r in rows if r['word']=='夜羽')
            self.assertTrue(row['abbreviated']);self.assertFalse(row['preview_safe'])
            self.assertLess(rows.index(row),9)
    def test_unused_custom_term_is_not_hidden_by_base_frequency(self):
        self.add_night_yu()
        self.assertIn('夜羽',[r['word'] for r in self.engine.candidates('um')[:9]])
    def test_base_terms_indexed(self):
        self.assertTrue(self.engine.lexicon.has_initials)
        for query,word in [('2y','電子'),('etg','工程師')]:
            row=next(r for r in self.engine.candidates(query) if r['word']==word)
            self.assertTrue(row['abbreviated']);self.assertFalse(row['preview_safe'])
    def test_single_character_can_use_its_first_symbol(self):
        self.engine.confirm('u,4','夜')
        row=next(r for r in self.engine.candidates('u') if r['word']=='夜')
        self.assertTrue(row['abbreviated']);self.assertFalse(row['preview_safe'])
    def test_full_tones_disable_abbreviation_mode(self):
        self.add_night_yu()
        rows=self.engine.candidates('u,4m3')
        self.assertFalse(any(r['abbreviated'] for r in rows))
        self.assertTrue(next(r for r in rows if r['word']=='夜羽')['preview_safe'])
        self.assertFalse(any(r['abbreviated'] for r in self.engine.candidates('gj ')))
    def test_confirm_abbreviation_keeps_full_reading_and_counts(self):
        self.add_night_yu();self.engine.confirm('um','夜羽')
        row=next(r for r in self.engine.custom_words() if r['word']=='夜羽')
        self.assertEqual(row['reading'],'ㄧㄝˋ ㄩˇ')
        self.assertEqual(self.engine.records()[0]['count'],1)
        self.assertTrue(self.engine.candidates('u,4m3')[0]['preview_safe'])
    def test_initial_sql_uses_index_and_is_readonly(self):
        con=self.engine.lexicon.connect()
        try:
            plan=str(con.execute('EXPLAIN QUERY PLAN SELECT word FROM entries WHERE initials=?',('ㄧㄩ',)).fetchall())
            self.assertIn('initials_index',plan)
        finally:con.close()
    def test_backup_retains_initial_search(self):
        self.add_night_yu();self.engine.confirm('um','夜羽')
        other=core.Engine(Path(self.tmp.name)/'restore.sqlite3',lexicon_path=LEX)
        other.import_state(self.engine.export_state())
        self.assertIn('夜羽',[r['word'] for r in other.candidates('um')[:9]])

@unittest.skipUnless(READY,'需要 PIME 與詞庫')
class InitialServiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.patch=patch.dict(os.environ,{'LOCALAPPDATA':self.tmp.name});self.patch.start()
        self.engine=core.Engine(Path(self.tmp.name)/'u.sqlite3',lexicon_path=LEX)
        self.engine.add_word('夜羽','ㄧㄝˋ ㄩˇ')
        self.popup=window.MemoryPopup()
        with patch.object(svc,'get_popup',return_value=self.popup):self.ime=svc.SmartZhuyinService(None,self.engine)
        self.ime.handleRequest(dict(method='onActivate',isKeyboardOpen=True))
    def tearDown(self):self.patch.stop();self.tmp.cleanup()
    def key(self,key,char=0):
        msg=dict(keyCode=key,charCode=char,repeatCount=1,scanCode=0,isExtended=False,keyStates=[0]*256)
        reply=self.ime.handleRequest(dict(method='filterKeyDown',**msg))
        return self.ime.handleRequest(dict(method='onKeyDown',**msg)) if reply['return'] else reply
    def type(self,value):
        for c in value:reply=self.key(ord(c.upper()),ord(c))
        return reply
    def test_night_yu_in_list_without_auto_replacement(self):
        reply=self.type('um')
        self.assertNotEqual(reply['compositionString'],'夜羽')
        self.assertEqual(self.engine.records(),[])
        self.key(40)
        row=next(i for i,r in enumerate(self.ime.rows) if r['word']=='夜羽')
        self.assertLess(row,9)
        self.assertIn('夜羽（簡寫）',self.popup.items)
        self.ime.cursor=row
        self.assertEqual(self.key(13)['commitString'],'夜羽')
        self.assertEqual(self.engine.records()[0]['count'],1)
    def test_electronics_abbreviation_requires_explicit_choice(self):
        self.type('2y')
        reply=self.key(13)
        self.assertNotIn('commitString',reply)
        self.assertTrue(self.ime.list_open)
        self.assertEqual(self.key(13)['commitString'],'電子')

if __name__=='__main__':unittest.main()
