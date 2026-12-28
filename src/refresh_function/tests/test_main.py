import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

# main.py imports polar as a top level module, as it does once deployed
sys.path.append(str(Path(__file__).parents[1]))

from src.refresh_function import main


class TestHttp(unittest.TestCase):
    def _http(self, error=None):
        with (
            patch.object(main.log, "new_logger") as new_logger,
            patch.object(main, "_refresh", side_effect=error),
        ):
            body, status = main.http(None)
        self.assertEqual(json.loads(body)["statusCode"], status)
        return status, new_logger.return_value

    def test_success(self):
        status, logger = self._http()
        self.assertEqual(status, 200)
        logger.exception.assert_not_called()

    def test_failure_is_logged(self):
        status, logger = self._http(ValueError("broken"))
        self.assertEqual(status, 500)
        logger.exception.assert_called_once()


if __name__ == "__main__":
    unittest.main()
