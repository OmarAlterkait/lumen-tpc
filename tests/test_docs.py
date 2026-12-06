"""docs/detectors.md's and dune.md's code runs as written (they convert MicroBooNE and FD2, whose GDML ships here: no
reference data read); the notebooks read the versions without installed metadata."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_the_detectors_page_runs(tmp_path, monkeypatch):
    monkeypatch.setenv("LUMEN_EXAMPLES_OUT", str(tmp_path))
    ns: dict = {}
    for code in re.findall(r"```python\n(.*?)```", (ROOT / "docs/detectors.md").read_text(), re.S):
        exec(compile(code, "docs/detectors.md", "exec"), ns)
    assert len(ns["det"].sensor_table().name) > 0


def test_the_dune_page_runs_twice(tmp_path, monkeypatch):
    """docs/dune.md's code runs as written, and again: a second run in the same directory does not stop at the
    detector file the first one wrote."""
    monkeypatch.chdir(tmp_path)
    for _ in range(2):
        ns: dict = {}
        for code in re.findall(r"```python\n(.*?)```", (ROOT / "docs/dune.md").read_text(), re.S):
            exec(compile(code, "docs/dune.md", "exec"), ns)
        assert len(ns["det"].sensor_table().name) == 672


def test_the_version_needs_no_installed_metadata():
    """``lumen_tpc.__version__`` is the release (the one pyproject.toml builds), and the reference build
    commands notebook 02 prints read it and lumen's ``__version__``, not the installed metadata: a checkout on
    PYTHONPATH (the lumen image) has none."""
    import lumen
    import lumen_tpc
    from lumen.compare import references

    # pyproject.toml builds its version from __version__ (so the installed metadata, where there is any, is it)
    pyproject = (ROOT / "pyproject.toml").read_text()
    assert re.search(r'\[tool\.hatch\.version\]\npath = "src/lumen_tpc/__init__.py"', pyproject)
    assert re.fullmatch(r"\d+\.\d+\.\d+", lumen_tpc.__version__)
    commands = references.build_commands(["a", "b"], "lumen_tpc", "0-9")
    assert f"--branch v{lumen_tpc.__version__} https://github.com/OmarAlterkait/lumen-tpc.git" in commands
    assert f"lumen-sim:{lumen.__version__}" in commands and "--package lumen_tpc --chunks 0-9" in commands
    assert "importlib.metadata" not in (ROOT / "notebooks/02_compare_geant4.ipynb").read_text()
