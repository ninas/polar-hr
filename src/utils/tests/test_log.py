import unittest
from unittest.mock import patch

from src.utils import log


class TestIsDebugLoggingEnabled(unittest.TestCase):
    def setUp(self):
        log.is_debug_logging_enabled.cache_clear()
        self.addCleanup(log.is_debug_logging_enabled.cache_clear)

    def _is_enabled(self, cfg):
        with patch.object(log.config, "read_config", return_value=cfg):
            return log.is_debug_logging_enabled()

    def test_defaults_to_off(self):
        self.assertFalse(self._is_enabled({}))

    def test_reads_config(self):
        self.assertTrue(self._is_enabled({"debug_logging": True}))

    def test_only_uses_cloud_config_if_enabled(self):
        with patch.object(log.gcp_utils, "fetch_config", return_value="1") as fetch:
            self.assertFalse(
                self._is_enabled({"use_cloud_config": False, "debug_logging": False})
            )
            fetch.assert_not_called()

            log.is_debug_logging_enabled.cache_clear()
            self.assertTrue(self._is_enabled({"use_cloud_config": True}))
            fetch.assert_called_once()


if __name__ == "__main__":
    unittest.main()
