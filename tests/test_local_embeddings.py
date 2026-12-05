import json
import unittest
from unittest.mock import patch, MagicMock
from local_embeddings import LocalEmbeddings, EmbeddingUnavailable, ENDPOINT


class LocalEmbeddingTests(unittest.TestCase):
    def test_normalization_and_transport(self):
        with patch("local_embeddings.requests.Session") as factory:
            session = factory.return_value.__enter__.return_value
            response = session.post.return_value.__enter__.return_value
            response.status_code = 200
            response.iter_content.return_value = [json.dumps({"embeddings": [[3, 4]]}).encode()]
            self.assertEqual(LocalEmbeddings("all-minilm").embed("test"), (0.6, 0.8))
            self.assertFalse(session.trust_env)
            self.assertEqual(session.post.call_args.args[0], ENDPOINT)
            self.assertFalse(session.post.call_args.kwargs["allow_redirects"])
            self.assertFalse(session.post.call_args.kwargs["json"]["truncate"])

    def test_reject_invalid_responses(self):
        with patch("local_embeddings.requests.Session") as factory:
            response = factory.return_value.__enter__.return_value.post.return_value.__enter__.return_value
            response.status_code = 200
            for vector in ([0, 0], [True, 1], [float("nan")], [], ["1"], [1] * 4097):
                response.iter_content.return_value = [json.dumps({"embeddings": [vector]}).encode()]
                with self.assertRaises(EmbeddingUnavailable):
                    LocalEmbeddings("all-minilm").embed("test")
            response.status_code = 302
            with self.assertRaises(EmbeddingUnavailable):
                LocalEmbeddings("all-minilm").embed("test")

    def test_model_validation(self):
        for name in ("remote/model", "all-minilm:cloud", "http://example.com", ""):
            with self.assertRaises(ValueError):
                LocalEmbeddings(name)
        with self.assertRaises(ValueError):
            LocalEmbeddings("all-minilm").embed(" ")
