"""Temporary copies for destructive tests. Keep the source checkout read-only."""
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


class SiteTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir="/tmp")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.site = shutil.copytree(ROOT / "site", self.root / "site")
        shutil.copytree(ROOT / "data", self.root / "data")
