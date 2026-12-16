import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
LEX=os.environ.get('SMARTZH_LEXICON','');API=os.environ.get('PIME_TEXTSERVICE','')
READY=bool(LEX and API and Path(LEX).is_file() and Path(API).is_file())
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);sys.modules[name]=m;spec.loader.exec_module(m);return m
package=types.ModuleType('phrase_test_package');package.__path__=[str(ROOT/'smartzhuyin')];sys.modules[package.__name__]=package
core=load('phrase_test_package.core',ROOT/'smartzhuyin/core.py')
window=load('phrase_test_package.candidate_window',ROOT/'smartzhuyin/candidate_window.py')
if READY:
    load('textService',API)
    svc=load('phrase_test_package.service',ROOT/'smartzhuyin/service.py')

@unittest.skipUnless(READY,'需要上游 PIME API 與詞庫')
class PhraseLearningTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.patch=patch.dict(os.environ,{'LOCALAPPDATA':self.tmp.name});self.patch.start()
        self.engine=core.Engine(Path(self.tmp.name)/'u.sqlite3',lexicon_path=LEX)
        self.popup=window.MemoryPopup()
        with patch.object(svc,'get_popup',return_value=self.popup):self.ime=svc.SmartZhuyinService(None,self.engine)
        self.ime.handleRequest(dict(method='onActivate',isKeyboardOpen=True))
    def tearDown(self):self.patch.stop();self.tmp.cleanup()
    def key(self,key,char=0,held=()):
        states=[0]*256
        for k in held:states[k]=128
        msg=dict(keyCode=key,charCode=char,repeatCount=1,scanCode=0,isExtended=False,keyStates=states)
        result=self.ime.handleRequest(dict(method='filterKeyDown',**msg))
        return self.ime.handleRequest(dict(method='onKeyDown',**msg)) if result['return'] else result
    def type(self,value):
        for c in value:self.key({',':188,'.':190,' ':32}.get(c,ord(c.upper())),ord(c))
    def choose(self,word,partial=False):
        if not self.ime.list_open:self.key(40)
        for _ in range(120):
            row=self.ime.rows[self.ime.cursor]
            if row['word']==word and row['partial']==partial:return self.key(13)
            self.key(9)
        self.fail('找不到候選：'+word)
    def counts(self):return {r['word']:r['count'] for r in self.engine.records()}
    def segment_night_yu(self):
        self.type('u,4m3');self.choose('夜',True)
        self.ime.handleRequest(dict(method='onCompositionTerminated',forced=False))
        return self.choose('羽')
    def test_completed_sequence_learns_phrase_reading_and_order(self):
        self.segment_night_yu()
        self.assertEqual(self.counts(),{'夜':1,'羽':1,'夜羽':1})
        words=self.engine.custom_words();row=next(r for r in words if r['word']=='夜羽')
        self.assertEqual(core.normalize(row['reading']),core.normalize('u,4m3'))
        fresh=core.Engine(self.engine.path,lexicon_path=LEX)
        self.assertEqual(fresh.candidates('u,4m3')[0]['word'],'夜羽')
        self.assertEqual(self.ime.confirmed_parts,[])
    def test_repeated_segmented_sequence_counts_once_each(self):
        self.segment_night_yu();self.segment_night_yu()
        self.assertEqual(self.counts(),{'夜':2,'羽':2,'夜羽':2})
    def test_whole_phrase_later_does_not_double_count(self):
        self.segment_night_yu()
        self.type('u,4m3');self.choose('夜羽')
        self.assertEqual(self.counts(),{'夜':1,'羽':1,'夜羽':2})
    def test_cancelled_tail_does_not_learn_incomplete_phrase(self):
        self.type('u,4m3');self.choose('夜',True)
        self.key(27);self.key(27)
        self.type('2u04y3');self.choose('電子')
        self.assertEqual(self.counts(),{'夜':1,'電子':1})
        self.assertNotIn('夜羽',[r['word'] for r in self.engine.custom_words()])
    def test_punctuation_finishes_phrase_without_learning_punctuation(self):
        self.type('u,4m3');self.choose('夜',True)
        self.ime.cursor=next(i for i,r in enumerate(self.ime.rows) if r['word']=='羽' and not r['partial'])
        self.assertEqual(self.key(188,0,(17,))['commitString'],'羽，')
        self.assertEqual(self.counts(),{'夜':1,'羽':1,'夜羽':1})
    def test_three_parts_only_count_completed_whole_phrase(self):
        self.type('u,4m3gj ')
        self.choose('夜',True);self.choose('羽',True);self.choose('書')
        self.assertEqual(self.counts(),{'夜':1,'羽':1,'書':1,'夜羽書':1})
        self.assertNotIn('夜羽',self.counts())
    def test_backup_roundtrip_preserves_complete_phrase(self):
        self.segment_night_yu();state=self.engine.export_state()
        other=core.Engine(Path(self.tmp.name)/'restore.sqlite3',lexicon_path=LEX)
        other.import_state(state);other.import_state(state)
        self.assertEqual(other.export_state(),state)
        self.assertEqual(other.candidates('u,4m3')[0]['word'],'夜羽')
    def test_final_learning_failure_rolls_back_and_retry_does_not_duplicate(self):
        self.type('u,4m3');self.choose('夜',True)
        with self.engine.connect() as con:
            con.execute("CREATE TRIGGER fail_phrase BEFORE INSERT ON custom_words WHEN NEW.word='夜羽' BEGIN SELECT RAISE(ABORT,'test'); END")
        result=self.choose('羽')
        self.assertNotIn('commitString',result)
        self.assertEqual(self.ime.buffer,'m3')
        self.assertEqual(len(self.ime.confirmed_parts),1)
        self.assertEqual(self.counts(),{'夜':1})
        with self.engine.connect() as con:con.execute('DROP TRIGGER fail_phrase')
        self.assertEqual(self.choose('羽')['commitString'],'羽')
        self.assertEqual(self.counts(),{'夜':1,'羽':1,'夜羽':1})
    def test_readonly_count_view_works_with_isolated_python(self):
        self.segment_night_yu()
        target=Path(self.tmp.name)/'ZhuyinSmartIME/learning.sqlite3'
        shutil.copyfile(self.engine.path,target);stamp=target.stat().st_mtime_ns
        result=subprocess.run([sys.executable,'-I','-X','utf8',str(ROOT/'smartzhuyin/learning_status.py')],capture_output=True,text=True,encoding='utf-8')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertIn('夜羽：1 次',result.stdout)
        self.assertEqual(target.stat().st_mtime_ns,stamp)
    def test_long_sequence_does_not_block_individual_selection(self):
        row=next(r for r in self.engine.selection_candidates('m3') if r['word']=='羽')
        history=[dict(word='夜',reading='ㄧㄝˋ')]*121
        self.assertEqual(self.engine.confirm_selection('m3',row,history),'')
        self.assertEqual(self.counts(),{'羽':1})

if __name__=='__main__':unittest.main()
