import unittest
from hybrid_ranking import fuse


class HybridRankingTests(unittest.TestCase):
    def test_agreement_beats_single_channel(self):
        lexical = [{"id": "a"}, {"id": "b"}]
        semantic = [{"id": "c", "similarity": .9}, {"id": "b", "similarity": .8}]
        results = fuse(lexical, semantic)
        self.assertEqual(results[0]["id"], "b")
        self.assertEqual(results[0]["channels"], ["lexical", "semantic"])

    def test_threshold_and_deduplication(self):
        results = fuse([{"id": "a"}, {"id": "a"}],
                       [{"id": "b", "similarity": .1}, {"id": "c", "similarity": .8}])
        self.assertEqual([r["id"] for r in results], ["a", "c"])
        self.assertAlmostEqual(results[0]["score"], 1 / 61)

    def test_single_channel_and_empty(self):
        self.assertEqual(fuse([], []), [])
        self.assertEqual(fuse([{"id": "a"}], [])[0]["id"], "a")
        self.assertEqual(fuse([], [{"id": "b", "similarity": .8}])[0]["id"], "b")

    def test_limits_and_invalid_scores(self):
        self.assertEqual(len(fuse([{"id": str(i)} for i in range(30)], [], limit=2)), 2)
        for similarity in (float("nan"), float("inf"), 1.1, True):
            with self.assertRaises(ValueError):
                fuse([], [{"id": "a", "similarity": similarity}])
        with self.assertRaises(ValueError):
            fuse([], [], limit=0)
