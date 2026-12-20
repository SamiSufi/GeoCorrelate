import unittest
from pathlib import Path
from streamlit.testing.v1 import AppTest
class UITests(unittest.TestCase):
    def test_workspaces(self):
        at=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=40).run()
        self.assertFalse(at.exception)
        at.button[0].click().run()
        self.assertFalse(at.exception)
        for page in ["3D fence","Data & QC","Method","Correlation"]:
            at.radio[0].set_value(page).run()
            self.assertFalse(at.exception,page)
