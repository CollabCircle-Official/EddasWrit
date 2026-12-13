import tempfile
import unittest
import json
from http.client import HTTPConnection
from pathlib import Path
from http.server import ThreadingHTTPServer

from eddas_writ.web import Handler, WebApp
from eddas_writ.research_export import validate_bundle
from eddas_writ.research_replay import replay_bundle


class WebSessionTests(unittest.TestCase):
    def test_web_journey_reuses_core_state_machine(self):
        with tempfile.TemporaryDirectory() as folder:
            app = WebApp(Path(folder))
            sid, session = app.new("traveler", "D")
            self.assertEqual(session.snapshot()["scene"]["id"], "ford")
            state = session.action("road")
            self.assertEqual(state["scene"]["id"], "gate")
            state = session.action("trail")
            self.assertEqual(state["scene"]["id"], "shelter")
            self.assertEqual(app.saves()[0]["save_id"], session.folder.name)
            session.close()

    def test_courier_web_save_is_registry_backed(self):
        with tempfile.TemporaryDirectory() as folder:
            app = WebApp(Path(folder))
            _, session = app.new("courier", "D")
            self.assertTrue(session.snapshot()["registry_verified"])
            session.close()

    def test_web_snapshot_exposes_research_trace_status(self):
        with tempfile.TemporaryDirectory() as folder:
            app = WebApp(Path(folder))
            _, session = app.new("traveler", "D", "rules", "test-model")
            self.assertEqual(session.snapshot()["trace_status"]["status"], "not_started")
            session.action("road")
            session.action("talk", "I carry a royal writ.")
            decision = session.action("pass")
            self.assertEqual(decision["provider"], "rules")
            self.assertEqual(decision["model"], "test-model")
            self.assertTrue(decision["trace_status"]["ok"])
            self.assertEqual(decision["trace_status"]["missing"], [])
            session.close()

    def test_research_export_contains_replayable_stores(self):
        with tempfile.TemporaryDirectory() as folder:
            app = WebApp(Path(folder))
            _, session = app.new("traveler", "D")
            session.action("road")
            session.action("talk", "I carry a royal writ.")
            bundle = session.research_export()
            self.assertEqual(bundle["export_schema"], "eddas-writ-research-v2")
            self.assertEqual(bundle["current_state"]["scene"], "gate")
            self.assertEqual(len(bundle["history"]), 3)
            self.assertEqual([row["action"] for row in bundle["history"]], ["", "road", "talk"])
            self.assertEqual(bundle["history"][-1]["input_text"], "I carry a royal writ.")
            self.assertEqual(len(bundle["beliefs"]), 1)
            self.assertTrue(bundle["trace"])
            self.assertEqual(bundle["state_events"], [])
            self.assertTrue(validate_bundle(bundle)["ok"])
            replay = replay_bundle(bundle)
            self.assertTrue(replay["ok"])
            self.assertEqual(replay["status"], "matched")
            invalid = dict(bundle, current_state={"scene": "wrong"})
            self.assertFalse(validate_bundle(invalid)["ok"])
            invalid_trace = dict(bundle, trace=[{"corr_id": "wrong", "hop": "state_mutation", "payload": {"seqs": [1]}}])
            self.assertFalse(validate_bundle(invalid_trace)["ok"])
            session.close()

    def test_http_api_covers_new_action_load_and_export(self):
        with tempfile.TemporaryDirectory() as folder:
            app = WebApp(Path(folder))
            server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
            server.app = app
            thread = __import__("threading").Thread(target=server.serve_forever, daemon=True)
            thread.start()
            connection = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
            try:
                connection.request("GET", "/api/health")
                response = connection.getresponse()
                self.assertEqual(response.status, 200)
                self.assertTrue(json.loads(response.read())["ok"])

                connection.request("OPTIONS", "/api/action", headers={"Origin": "null"})
                response = connection.getresponse()
                self.assertEqual(response.status, 204)
                self.assertEqual(response.getheader("Access-Control-Allow-Origin"), "null")
                response.read()

                payload = json.dumps({"role": "traveler", "gate": "D", "provider": "rules", "model": "test"})
                connection.request("POST", "/api/new", payload, {"Content-Type": "application/json"})
                response = connection.getresponse()
                self.assertEqual(response.status, 200)
                state = json.loads(response.read())
                self.assertEqual(state["state"]["scene"], "ford")
                cookie = response.getheader("Set-Cookie").split(";", 1)[0]

                connection.request("POST", "/api/action", json.dumps({"action": "road"}),
                                   {"Content-Type": "application/json", "Cookie": cookie})
                response = connection.getresponse()
                self.assertEqual(response.status, 200)
                self.assertEqual(json.loads(response.read())["state"]["scene"], "gate")

                connection.request("GET", "/api/export", headers={"Cookie": cookie})
                response = connection.getresponse()
                self.assertEqual(response.status, 200)
                self.assertEqual(json.loads(response.read())["export_schema"], "eddas-writ-research-v2")

                connection.request("GET", "/api/saves")
                response = connection.getresponse()
                saves = json.loads(response.read())["saves"]
                self.assertEqual(len(saves), 1)

                connection.request("POST", "/api/load", json.dumps({"save_id": saves[0]["save_id"]}),
                                   {"Content-Type": "application/json"})
                response = connection.getresponse()
                self.assertEqual(response.status, 200)
                self.assertEqual(json.loads(response.read())["state"]["scene"], "gate")
            finally:
                connection.close()
                server.shutdown()
                server.server_close()
                app.close()

    def test_http_api_rejects_invalid_input_and_keeps_save_paths_inside_root(self):
        with tempfile.TemporaryDirectory() as folder:
            app = WebApp(Path(folder))
            server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
            server.app = app
            thread = __import__("threading").Thread(target=server.serve_forever, daemon=True)
            thread.start()
            connection = HTTPConnection("127.0.0.1", server.server_port, timeout=5)
            try:
                connection.request("GET", "/api/health")
                response = connection.getresponse()
                self.assertEqual(response.status, 200)
                health = json.loads(response.read())
                self.assertTrue(health["ok"])
                self.assertIn("ollama_ready", health)

                connection.request("POST", "/api/new", json.dumps({"role": "../outside"}),
                                   {"Content-Type": "application/json"})
                response = connection.getresponse()
                self.assertEqual(response.status, 400)
                response.read()

                connection.request("POST", "/api/action", json.dumps({"action": 42}),
                                   {"Content-Type": "application/json"})
                response = connection.getresponse()
                self.assertEqual(response.status, 400)
                response.read()
                with self.assertRaises(ValueError):
                    app.load("../outside")
            finally:
                connection.close()
                server.shutdown()
                server.server_close()
                app.close()


if __name__ == "__main__":
    unittest.main()
