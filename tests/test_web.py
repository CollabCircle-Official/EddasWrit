import tempfile
import unittest
from pathlib import Path

from eddas_writ.web import WebApp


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


if __name__ == "__main__":
    unittest.main()
