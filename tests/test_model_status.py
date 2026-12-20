import unittest
from types import SimpleNamespace
from unittest.mock import patch

from relay.network import ServiceError
from relay.server import handle


class ModelStatusTests(unittest.TestCase):
    def setUp(self):
        self.agent = SimpleNamespace(c=SimpleNamespace(
            base="http://127.0.0.1:11434/v1", model="local:4b", key="", local=True
        ))

    @patch("relay.server.request")
    def test_only_checks_configured_local_endpoint(self, request):
        request.return_value = {"data": [{"id": "local:4b"}]}
        result = handle(self.agent, "local-model", {"base": "https://example.com", "chat": "private"})
        self.assertEqual(result, {"status": "listed"})
        request.assert_called_once_with("http://127.0.0.1:11434/v1/models", token="", timeout=3)

    @patch("relay.server.request")
    def test_no_remote_probe(self, request):
        self.agent.c.local = False
        self.agent.c.base = "https://example.com/v1"
        self.assertEqual(handle(self.agent, "local-model", {}), {"status": "remote"})
        request.assert_not_called()

    @patch("relay.server.request")
    def test_distinguishes_missing_model_from_bad_catalog(self, request):
        for catalog, expected in [([], "missing"), ([{"id": "other"}], "missing"),
                                  (None, "unknown"), ([{"id": []}], "unknown")]:
            with self.subTest(catalog=catalog):
                request.return_value = {"data": catalog}
                self.assertEqual(handle(self.agent, "local-model", {})["status"], expected)

    @patch("relay.server.request")
    def test_connection_failure_does_not_expose_secrets(self, request):
        for code, expected in [(0, "unreachable"), (401, "unknown")]:
            request.side_effect = ServiceError(code, "private details")
            self.assertEqual(handle(self.agent, "local-model", {}), {"status": expected})
