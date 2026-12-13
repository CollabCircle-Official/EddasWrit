import unittest
from unittest.mock import Mock, patch

from eddas_writ.ollama_setup import ensure


class OllamaSetupTests(unittest.TestCase):
    def test_missing_ollama_fails_closed_to_rules_mode(self):
        with patch("eddas_writ.ollama_setup.shutil.which", return_value=None):
            self.assertFalse(ensure(output=lambda _: None))

    def test_installed_model_requires_no_download(self):
        with patch("eddas_writ.ollama_setup.shutil.which", return_value="ollama"), \
             patch("eddas_writ.ollama_setup.model_names", return_value={"qwen3:4b"}):
            runner = Mock()
            self.assertTrue(ensure(run=runner, output=lambda _: None))
            runner.assert_not_called()

    def test_missing_model_can_be_pulled_without_manual_command(self):
        completed = Mock(returncode=0)
        with patch("eddas_writ.ollama_setup.shutil.which", return_value="ollama"), \
             patch("eddas_writ.ollama_setup.model_names", return_value=set()):
            runner = Mock(return_value=completed)
            self.assertTrue(ensure(yes=True, run=runner, output=lambda _: None))
            runner.assert_called_once_with(["ollama", "pull", "qwen3:4b"], check=False)


if __name__ == "__main__":
    unittest.main()
