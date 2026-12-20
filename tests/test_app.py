import unittest
from pathlib import Path
from streamlit.testing.v1 import AppTest
class UITests(unittest.TestCase):
    def test_workspaces(self):
        at=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=40).run()
        self.assertFalse(at.exception)
        at.button[0].click().run()
        self.assertFalse(at.exception)
        for page in ["3D fence","Maps","Data & QC","Method","Correlation"]:
            at.radio[0].set_value(page).run()
            self.assertFalse(at.exception,page)

    def test_maps_survey_workflow(self):
        at=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=40).run()
        at.radio[0].set_value("Maps").run()
        self.assertFalse(at.exception)
        at.radio[1].set_value("Vertical interval thickness").run()
        self.assertFalse(at.exception)
        at.radio[0].set_value("Data & QC").run()
        next(b for b in at.button if b.label=="Try synthetic deviated wells").click().run()
        self.assertFalse(at.exception)
        at.radio[0].set_value("3D fence").run()
        self.assertFalse(at.exception)
        at.radio[1].set_value("Trajectory view").run()
        self.assertFalse(at.exception)
        at.radio[0].set_value("Maps").run()
        self.assertFalse(at.exception)
        at.radio[1].set_value("Structure elevation").run()
        self.assertFalse(at.exception)

    def test_hot_reload_legacy_renderer(self):
        from geocorrelate import scene
        import inspect
        original=scene.render_scene
        def old_renderer(wells,picks,coords,synthetic=False):
            return original(wells,picks,coords,synthetic)
        try:
            scene.render_scene=old_renderer
            at=AppTest.from_file(str(Path(__file__).resolve().parents[1]/"app.py"),default_timeout=40).run()
            self.assertFalse(at.exception)
            self.assertIn("paths",inspect.signature(scene.render_scene).parameters)
            at.radio[0].set_value("3D fence").run()
            self.assertFalse(at.exception)
        finally:
            scene.render_scene=original
