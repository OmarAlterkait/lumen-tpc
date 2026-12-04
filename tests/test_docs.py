"""docs/detectors.md's code runs as written (it converts MicroBooNE, whose GDML ships here: no reference data read);
the notebooks read the versions without installed metadata."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_the_detectors_page_runs(tmp_path, monkeypatch):
    monkeypatch.setenv("LUMEN_EXAMPLES_OUT", str(tmp_path))
    ns: dict = {}
    for code in re.findall(r"```python\n(.*?)```", (ROOT / "docs/detectors.md").read_text(), re.S):
        exec(compile(code, "docs/detectors.md", "exec"), ns)
    assert len(ns["det"].sensor_table().name) > 0


def test_the_version_needs_no_installed_metadata():
    """``lumen_tpc.__version__`` is the release (the one pyproject.toml builds), and notebook 02 reads it and lumen's
    ``__version__``, not the installed metadata: a checkout on PYTHONPATH (the lumen image) has none."""
    import lumen_tpc

    # pyproject.toml builds its version from __version__ (so the installed metadata, where there is any, is it)
    pyproject = (ROOT / "pyproject.toml").read_text()
    assert re.search(r'\[tool\.hatch\.version\]\npath = "src/lumen_tpc/__init__.py"', pyproject)
    assert re.fullmatch(r"\d+\.\d+\.\d+", lumen_tpc.__version__)
    assert "importlib.metadata" not in (ROOT / "notebooks/02_compare_geant4.ipynb").read_text()
