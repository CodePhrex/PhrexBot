import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from standalone_history_store import ConversationStore
from standalone_live import History
from standalone_cli import main

class HistoryStorageTests(unittest.TestCase):
    def test_roundtrip_and_no_context_replay(self):
        with TemporaryDirectory() as folder:
            p=Path(folder)/"history.db"
            store=ConversationStore(p)
            key=store.create("Example")
            h=History()
            h.add("YOU","hello")
            h.add("PHREX","world")
            h.context.remember("hello","world")
            self.assertEqual(store.save(key,h.snapshot(),0),1)
            rows,rev=ConversationStore(p).load(key)
            other=History(); other.restore(rows)
            self.assertEqual(other.snapshot(),h.snapshot())
            self.assertEqual(len(other.context.messages("new")),1)
            self.assertEqual(rev,1)
            store.rename(key,"Renamed")
            self.assertEqual(store.list()[0][1],"Renamed")
            with self.assertRaises(ValueError): store.save(key,[],0)
            store.delete(key)
            self.assertFalse(store.list())
            with self.assertRaises(ValueError): store.load(key)
    def test_clear_and_invalid(self):
        with TemporaryDirectory() as folder:
            store=ConversationStore(Path(folder)/"history.db")
            key=store.create()
            with self.assertRaises(ValueError): store.save(key,[{"role":"TOOL","text":"x","wall":"bad"}],0)
            self.assertEqual(store.save(key,[],0),1)
            self.assertEqual(store.load(key),([],1))
    def test_opt_in_boundary(self):
        with self.assertRaises(SystemExit): main(["--neural","--save-history","ask","hello"])
