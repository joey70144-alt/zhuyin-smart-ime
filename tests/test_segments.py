import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import types
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
LEX=os.environ.get('SMARTZH_LEXICON','');API=os.environ.get('PIME_TEXTSERVICE','')
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);sys.modules[name]=m;spec.loader.exec_module(m);return m
# Isolate this test's imports from the regression suite.
package=types.ModuleType('segment_test_package');package.__path__=[str(ROOT/'smartzhuyin')];sys.modules[package.__name__]=package
core=load('segment_test_package.core',ROOT/'smartzhuyin/core.py')
window=load('segment_test_package.candidate_window',ROOT/'smartzhuyin/candidate_window.py')
READY=bool(API and LEX and Path(API).is_file() and Path(LEX).is_file())
if READY:
    load('textService',API)
    svc=load('segment_test_package.service',ROOT/'smartzhuyin/service.py')

@unittest.skipUnless(Path(LEX).is_file(),'需要詞庫路徑')
class CoreSegmentTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.engine=core.Engine(Path(self.tmp.name)/'u.sqlite3',lexicon_path=LEX)
    def tearDown(self):self.tmp.cleanup()
    def test_night_can_be_selected_without_consuming_yu(self):
        rows=self.engine.selection_candidates('u,4m3')
        row=next(r for r in rows if r['word']=='夜' and r['partial'])
        self.assertLess(rows.index(row),9)
        self.assertEqual(row['consumed'],3)
        self.assertEqual(row['lookup_query'],'u,4')
        self.assertEqual(self.engine.confirm_selection('u,4m3',row),'m3')
        self.assertEqual({r['word']:r['count'] for r in self.engine.records()},{'夜':1})
        self.assertFalse(any(r['word']=='夜' and not r['partial'] for r in rows))
    def test_first_tone_space_is_retained_in_head_query(self):
        rows=self.engine.selection_candidates('gj m3')
        row=next(r for r in rows if r['word']=='書' and r['partial'])
        self.assertEqual(row['lookup_query'],'gj ')
        self.assertEqual(self.engine.confirm_selection('gj m3',row),'m3')
        self.assertEqual(core.tone_signature('gj '),{2:'ˉ'})
    def test_first_tone_excludes_other_tones_from_safe_prefix(self):
        rows=self.engine.selection_candidates('gj m3')
        safe={r['word'] for r in rows if r['partial'] and r['preview_safe']}
        self.assertIn('書',safe)
        self.assertNotIn('署',safe)
    def test_full_phrase_consumes_all(self):
        row=next(r for r in self.engine.selection_candidates('2u04y3') if r['word']=='電子' and not r['partial'])
        self.assertEqual(self.engine.confirm_selection('2u04y3',row),'')
    def test_tampered_consumption_rejected(self):
        row=next(r for r in self.engine.selection_candidates('u,4m3') if r['word']=='夜' and r['partial'])
        row['consumed']=len('u,4m3')
        with self.assertRaises(ValueError):self.engine.confirm_selection('u,4m3',row)
        self.assertEqual(self.engine.records(),[])
    def test_wrong_tone_head_choice_also_preserves_tail(self):
        rows=self.engine.selection_candidates('u,3m3')
        row=next(r for r in rows if r['word']=='夜' and r['partial'])
        self.assertFalse(row['preview_safe'])
        self.assertEqual(self.engine.confirm_selection('u,3m3',row),'m3')

    def test_unicode_boundaries_and_tones(self):
        self.assertEqual(core.first_complete_prefix('ㄧㄝˋㄩˇ'),3)
        self.assertEqual(core.tone_signature('ㄕㄨ',default_first=True),{2:'ˉ'})
        self.assertEqual(core.tone_signature('ㄕㄨ'),{})
        self.assertEqual(core.tone_signature('u,4m3'),{2:'ˋ',3:'ˇ'})

@unittest.skipUnless(READY,'需要詞庫與官方 PIME API')
class ServiceSegmentTests(unittest.TestCase):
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
        filtered=self.ime.handleRequest(dict(method='filterKeyDown',**msg))
        if not filtered['return']:return filtered
        return self.ime.handleRequest(dict(method='onKeyDown',**msg))
    def type(self,value):
        for c in value:
            key={',':188,'.':190,' ':32}.get(c,ord(c.upper()))
            result=self.key(key,ord(c))
        return result
    def choose(self,word,partial=False):
        if not self.ime.list_open:self.key(40)
        for _ in range(60):
            row=self.ime.rows[self.ime.cursor]
            if row['word']==word and row['partial']==partial:return self.key(13)
            self.key(9)
        self.fail('候選找不到：'+word)
    def test_night_then_yu_and_natural_termination_preserves_tail(self):
        self.type('u,4m3')
        first=self.choose('夜',True)
        self.assertEqual(first['commitString'],'夜')
        self.assertEqual(first['compositionString'],'ㄩˇ')
        self.assertEqual(self.ime.buffer,'m3')
        self.assertTrue(self.ime.list_open)
        self.ime.handleRequest(dict(method='onCompositionTerminated',forced=False))
        self.assertEqual(self.ime.buffer,'m3')
        self.assertEqual(self.ime.compositionString,'ㄩˇ')
        second=self.choose('羽')
        self.assertEqual(second['commitString'],'羽')
        self.assertEqual(second['compositionString'],'')
        self.assertEqual(first['commitString']+second['commitString'],'夜羽')
        self.assertEqual({r['word']:r['count'] for r in self.engine.records()},{'夜':1,'羽':1,'夜羽':1})
    def test_document_suffix_is_outside_replaced_composition(self):
        # Apply official PIME order: commit old composition, then start remainder.
        self.type('u,4m3')
        reply=self.choose('夜',True)
        prefix='前文';suffix='後文'
        committed=prefix+reply['commitString']
        composing=reply['compositionString']
        self.assertEqual(committed+composing+suffix,'前文夜ㄩˇ後文')
        reply=self.choose('羽')
        self.assertEqual(committed+reply['commitString']+reply['compositionString']+suffix,'前文夜羽後文')
    def test_space_adds_tone_not_commit_even_with_open_list(self):
        self.type('gj');self.key(40)
        reply=self.key(32,32)
        self.assertNotIn('commitString',reply)
        self.assertEqual(self.ime.buffer,'gj ')
        self.assertEqual(self.engine.records(),[])
        self.assertFalse(self.ime.list_open)
        self.type('m3')
        reply=self.choose('書',True)
        self.assertEqual(reply['commitString'],'書')
        self.assertEqual(reply['compositionString'],'ㄩˇ')
    def test_repeated_space_and_space_after_tone_never_select(self):
        self.type('gj ');reply=self.key(32,32)
        self.assertNotIn('commitString',reply)
        self.assertEqual(self.ime.buffer,'gj ')
        self.ime.clear();self.type('u,4');reply=self.key(32,32)
        self.assertNotIn('commitString',reply)
        self.assertEqual(self.ime.buffer,'u,4')
        self.assertEqual(self.engine.records(),[])
    def test_empty_buffer_space_passes_through(self):
        self.assertFalse(self.key(32,32)['return'])
    def test_forced_termination_cancels_only_pending_tail(self):
        self.type('u,4m3');reply=self.choose('夜',True)
        self.ime.handleRequest(dict(method='onCompositionTerminated',forced=True))
        self.assertEqual(reply['commitString'],'夜')
        self.assertEqual(self.ime.buffer,'')
        self.assertEqual({r['word']:r['count'] for r in self.engine.records()},{'夜':1})
    def test_failed_prefix_save_keeps_all_phonetics(self):
        self.type('u,4m3');self.key(40)
        row=next(i for i,r in enumerate(self.ime.rows) if r['word']=='夜' and r['partial'])
        self.ime.cursor=row
        def fail(*args):raise sqlite3.OperationalError('disk failure')
        self.engine.confirm_selection=fail
        reply=self.key(13)
        self.assertNotIn('commitString',reply)
        self.assertEqual(self.ime.buffer,'u,4m3')
    def test_ctrl_punctuation_cannot_discard_unselected_tail(self):
        self.type('u,4m3');self.key(40)
        self.ime.cursor=next(i for i,r in enumerate(self.ime.rows) if r['word']=='夜' and r['partial'])
        reply=self.key(188,0,(17,))
        self.assertNotIn('commitString',reply)
        self.assertEqual(self.ime.buffer,'u,4m3')
        self.assertEqual(self.engine.records(),[])
    def test_first_tone_commit_never_inserts_literal_space(self):
        self.type('gj ')
        reply=self.choose('書')
        self.assertEqual(reply['commitString'],'書')
        self.assertEqual(self.ime.buffer,'')

    def test_three_segments_keep_every_unselected_segment(self):
        self.type('u,4m3gj ')
        one=self.choose('夜',True)
        self.assertEqual(self.ime.buffer,'m3gj ')
        self.ime.handleRequest(dict(method='onCompositionTerminated',forced=False))
        two=self.choose('羽',True)
        self.assertEqual(self.ime.buffer,'gj ')
        self.ime.handleRequest(dict(method='onCompositionTerminated',forced=False))
        three=self.choose('書')
        self.assertEqual(one['commitString']+two['commitString']+three['commitString'],'夜羽書')

    def test_tail_punctuation_does_not_overwrite_committed_head(self):
        self.type('u,4m3');first=self.choose('夜',True)
        self.ime.cursor=next(i for i,r in enumerate(self.ime.rows) if r['word']=='羽' and not r['partial'])
        last=self.key(188,0,(17,))
        self.assertEqual(first['commitString']+last['commitString'],'夜羽，')
        self.assertEqual(self.ime.buffer,'')

    def test_backspace_on_remainder_does_not_touch_committed_prefix(self):
        self.type('u,4m3');reply=self.choose('夜',True)
        back=self.key(8)
        self.assertEqual(reply['commitString'],'夜')
        self.assertEqual(self.ime.buffer,'m')
        self.assertNotIn('commitString',back)

if __name__=='__main__':unittest.main()
