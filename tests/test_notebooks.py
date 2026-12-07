"""The notebooks (notebooks/NN_*.ipynb) run end to end, each in a fresh kernel, in order, sharing one work directory.

    pytest tests/test_notebooks.py --durations=0     # on a machine with a GPU

Skipped without a GPU (JAX's default backend in a fresh interpreter). The notebooks read the references they compare
against from ``lumen.compare.references.store()`` (``LUMEN_DATA``, else lumen's cache), built there in lumen-sim;
without them they print the build commands. ``LUMEN_NOTEBOOKS`` names
the work directory (default: a temporary one), where each executed notebook is written with its outputs; ``G4REF``
(the g4ref binary) lets notebook 01 run its geometry check against Geant4. The checks are lumen's
(``lumen.testing.notebooks``, ``check_notebooks_clean``, ``run_notebook``).
"""

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from lumen import testing

NOTEBOOKS = testing.notebooks(Path(__file__).resolve().parents[1] / "notebooks")


def _gpu() -> bool:
    out = subprocess.run([sys.executable, "-c", "import jax; print(jax.default_backend())"], capture_output=True,
                         text=True, timeout=300)  # fmt: skip
    return out.stdout.strip().endswith("gpu")


needs_gpu = pytest.mark.skipif(not NOTEBOOKS or not _gpu(), reason="needs a GPU")


@pytest.fixture(scope="module")
def work(tmp_path_factory):
    path = Path(os.environ.get("LUMEN_NOTEBOOKS") or tmp_path_factory.mktemp("notebooks"))
    path.mkdir(parents=True, exist_ok=True)
    return path


def test_the_test_process_leaves_the_gpu_to_the_notebooks():
    """Each notebook's kernel is a process of its own on the same GPU: the test process takes device memory as it needs
    it (``lumen.testing.pytest_configure``, from conftest.py), not JAX's 75 % at its first operation (an in-process
    test before them left notebook 03 out of memory on an 11 GB GPU)."""
    assert os.environ.get("XLA_PYTHON_CLIENT_PREALLOCATE") == "false"


def test_notebooks_are_committed_without_outputs():
    testing.check_notebooks_clean(NOTEBOOKS)


def test_a_calibration_is_saved_outside_the_detector_file_and_a_rerun_replaces_it():
    """lumen saves a calibration never inside a detector file (Detector.save_calibration): notebook 01 replaces that
    file (overwrite), which deleted the calibration notebook 04 had saved in it, and a rerun of 04 refused its own
    name (FileExistsError). Every save_calibration in the notebooks writes to a directory outside the detector file
    and first removes that notebook's previous calibration of the name."""
    import json
    import re

    saves = 0
    for path in NOTEBOOKS:
        for cell in json.loads(path.read_text())["cells"]:
            code = "".join(cell["source"])
            for name, where in re.findall(r'save_calibration\([^,]+, "(\w+)", directory=([\w.]+)', code):
                saves += 1
                assert where != "path" and not where.startswith("path /"), (path.name, where)
                assert f'shutil.rmtree({where} / "{name}"' in code, (path.name, name)
                assert f'({where} / "{name}.params.json").unlink(missing_ok=True)' in code, (path.name, name)
            assert "save_calibration(" not in code or saves, path.name  # every call is one the pattern reads
    assert saves


@pytest.mark.parametrize("path", NOTEBOOKS, ids=lambda p: p.stem)
@needs_gpu
def test_notebook_runs(path, work, monkeypatch):
    monkeypatch.setenv("LUMEN_NOTEBOOKS", str(work))
    t0 = time.time()
    testing.run_notebook(path, work)
    print(f"{path.stem}: {time.time() - t0:.0f} s")
