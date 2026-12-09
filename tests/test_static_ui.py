"""Offline ASGI tests for the web UI; no provider initialization or keys."""
import importlib
import os
from pathlib import Path
import sys
from types import ModuleType
import unittest
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient


class StaticUITests(unittest.TestCase):
    def setUp(self):
        logic = ModuleType("core.logic")
        logic.RazielLogic = Mock()
        security = ModuleType("core.security")
        security.RazielSecurity = Mock()
        security.RazielSecurity.return_value.load_keys.return_value = True
        economics = ModuleType("core.economics")
        economics.TokenEconomics = Mock()
        router = ModuleType("core.router")
        router.IntelligentRouter = Mock()
        router.route_query = Mock()
        self.modules = patch.dict(sys.modules, {
            "core.logic": logic, "core.security": security,
            "core.economics": economics, "core.router": router,
        })
        self.modules.start()
        self.addCleanup(self.modules.stop)
        sys.modules.pop("core.server", None)
        self.server = importlib.import_module("core.server")
        self.client = TestClient(self.server.app)
        self.addCleanup(self.client.close)

    def test_root_serves_extracted_html(self):
        path = Path(__file__).resolve().parents[1] / "static" / "index.html"
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.headers["content-type"].startswith("text/html"))
        self.assertEqual(response.content, path.read_bytes())
        self.assertIn(b"<!DOCTYPE html>", response.content)
        self.assertIn(b"</html>", response.content)

    def test_root_does_not_depend_on_working_directory(self):
        path = Path(__file__).resolve().parents[1] / "static" / "index.html"
        old = Path.cwd()
        try:
            os.chdir(path.parent)
            response = self.client.get("/")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.content, path.read_bytes())
        finally:
            os.chdir(old)

    def test_api_and_unknown_paths_keep_behavior(self):
        self.assertEqual(self.client.get("/health").json()["status"], "healthy")
        self.assertEqual(self.client.post("/ask", json={"message": "test", "tier": "bad"}).status_code, 400)
        self.assertEqual(self.client.get("/missing").status_code, 404)
        self.assertEqual(self.client.get("/openapi.json").status_code, 200)
        self.assertEqual(self.client.get("/ask").status_code, 405)


if __name__ == "__main__":
    unittest.main()
