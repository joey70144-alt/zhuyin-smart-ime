import tempfile
import unittest
from pathlib import Path
from app import Engine, normalize

class LearningTests(unittest.TestCase):
    def test_persistence_and_personal_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'learning.sqlite3'
            engine = Engine(path)
            self.assertEqual(engine.candidates('ㄕㄐㄧㄝ')[0]['word'], '世界')
            engine.confirm('ㄕㄐㄧㄝ', '視界')
            engine = Engine(path)  # New connection and instance, read committed data.
            self.assertEqual(engine.candidates('ㄕㄐㄧㄝ')[0]['word'], '視界')
            self.assertEqual(engine.records()[0]['count'], 1)

    def test_missing_and_wrong_phoneme(self):
        with tempfile.TemporaryDirectory() as tmp:
            engine = Engine(Path(tmp) / 'test.sqlite3')
            for query in ('ㄕㄐㄧ', 'ㄕㄐㄧㄛ'):
                self.assertIn('世界', [v['word'] for v in engine.candidates(query)])
            with self.assertRaises(ValueError):
                engine.confirm('ㄕㄐㄧㄝ', '任意詞')
            self.assertEqual(engine.records(), [])

    def test_keyboard(self):
        self.assertEqual(normalize('g4ru,4'), normalize('ㄕˋㄐㄧㄝˋ'))

if __name__ == '__main__':
    unittest.main()
