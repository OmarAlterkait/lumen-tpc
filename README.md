# lumen-tpc

lumen for liquid-argon TPC detectors (LArSoft: SBND, MicroBooNE, ICARUS; DUNE: FD1, FD2, ND-LAr).

Owns: LArSoft recipes, LArSoft public optics tables, sensor data and PDS mappings with provenance, reference numbers and the comparisons with LArSoft and Geant4, built on lumen.compare.

## Install

lumen-tpc needs Linux and Python 3.10 to 3.13 (`python3 --version`; where the system's is older, `uv python install
3.12` or a conda environment gives one). In a fresh virtual environment:

```bash
# without a GPU
pip install "lumen-tpc[notebooks] @ git+https://github.com/OmarAlterkait/lumen-tpc.git@v0.2.4"
# with an NVIDIA GPU (CUDA 12 driver): lumen's cuda extra too, in the same call
pip install "lumen[cuda] @ git+https://github.com/OmarAlterkait/lumen.git@v0.2.4" \
    "lumen-tpc[notebooks] @ git+https://github.com/OmarAlterkait/lumen-tpc.git@v0.2.4"
# the notebooks, the tests and refs/ are in the repository, not the package: clone the same release
git clone --branch v0.2.4 https://github.com/OmarAlterkait/lumen-tpc.git
export LUMEN_CACHE=/path/with/space/lumen-cache   # converted detectors, compiled kernels, references: kept between jobs
```

This installs lumen 0.2.4 from its repository (lumen is not on PyPI; `pip install lumen` installs an unrelated
package). lumen's cache defaults to the system's temporary directory, which on a cluster is often emptied after each
job; pip's own cache goes to HOME (about 3 GB with `[cuda]`: set `PIP_CACHE_DIR`). The tests need the `test` extra
too: `lumen-tpc[notebooks,test]`. [Installing lumen](https://github.com/OmarAlterkait/lumen/blob/v0.2.4/docs/howto/install.md)
covers the GPU and every cache. The detectors' inputs ship in this package, each with its source, sha256 and the command that rebuilds
it (`src/lumen_tpc/gdml/SOURCES.json`). The Geant4 references the checks compare against are built by you, from this
package's recipes, in lumen's lumen-sim image (`python -m lumen.compare reference build NAME --package lumen_tpc`;
lumen's [references how-to](https://github.com/OmarAlterkait/lumen/blob/v0.2.4/docs/howto/references.md)), into
`LUMEN_DATA`, or `data` under lumen's cache root (`LUMEN_CACHE`) when it is unset. Fetched on first use from this
repository's release assets and checked by sha256: the notebooks' two Geant4 events (0.7 MB); `LUMEN_ASSETS` names a
mirror of them (a base URL, `file://` too).

### With the container

lumen's image holds everything lumen needs (JAX, tallymap, a compiler, jupyter) but not lumen: the two clones are the
code ([images.md](https://github.com/OmarAlterkait/lumen/blob/v0.2.4/docs/howto/images.md)).

```bash
apptainer pull docker://ghcr.io/omaralterkait/lumen:0.2.4          # writes lumen_0.2.4.sif (3.6 GB)
git clone --branch v0.2.4 https://github.com/OmarAlterkait/lumen.git
git clone --branch v0.2.4 https://github.com/OmarAlterkait/lumen-tpc.git
apptainer exec --nv lumen_0.2.4.sif env PYTHONPATH=$PWD/lumen/src:$PWD/lumen-tpc/src LUMEN_CACHE=$LUMEN_CACHE \
    jupyter nbconvert --to notebook --execute --output-dir out lumen-tpc/notebooks/00_quickstart.ipynb
```

## Start here

Five notebooks in `notebooks/` of the clone, with SBND as the running example. They need the `notebooks` extra (above).
00 to 03 also run on a CPU: on 48 cores (AMD EPYC 7713) with empty caches, 00 took 2.5 minutes, 01 half a minute, 02 2
minutes and 03 17 minutes; 04, a fit with 20 toys, is for a GPU (24 minutes on an A100; not timed on a CPU). On an A100-40GB
with empty caches the five take about 34 minutes, most of it 03 (7
minutes) and 04 (24 minutes). Section 2 of notebook 02 compares against SBND's two Geant4 references (the overlap-free
export and SBND's own GDML), which you build in the lumen-sim image, on CPUs; until they are built its cell prints the
command (`sbnd-g4ref-export sbnd-g4ref-original --chunks 0-59`, a tenth of each: 3.5 minutes on 28 cores, then notebook 02 takes 2 minutes). `LUMEN_NOTEBOOKS` names where the notebooks put the converted detector (default
`./lumen-notebooks`).

| Notebook | What it shows |
|---|---|
| [`00_quickstart`](notebooks/00_quickstart.ipynb) | a muon and an electron from Geant4 steps, simulated: charge and time per sensor, event displays |
| [`01_convert`](notebooks/01_convert.ipynb) | the GDML and the recipe to a detector file; the geometry and overlap checks; what the file holds |
| [`02_compare_geant4`](notebooks/02_compare_geant4.ipynb) | the same steps through lumen and Geant4 (the physical run and the run with the GDML's settings); the family's charge check |
| [`03_gradients`](notebooks/03_gradients.ipynb) | what a derivative of a run is; forward mode against finite differences; the Cramér-Rao bound; a 2D loss landscape |
| [`04_calibrate`](notebooks/04_calibrate.ipynb) | three optical parameters fitted by gradient steps and by Fisher scoring; their uncertainty, a profile scan, coverage over toys |

With the `test` extra, `pytest tests/test_notebooks.py` runs them all end to end (skipped without a GPU).

| Path | What |
|---|---|
| `src/lumen_tpc/larsoft.py` | the recipes (SBND, MicroBooNE); `lumen_tpc.DETECTORS` names each one's GDML and inputs, `lumen.convert("lumen_tpc:NAME", out=...)` converts it |
| `src/lumen_tpc/dune.py`, `icarus.py`, `runs.py` | DUNE's recipes (`docs/dune.md`); ICARUS's recipe, made from its inputs (`docs/icarus.md`); the run modes (physical, a reference's) |
| `src/lumen_tpc/gdml/` | every detector's inputs as published (SBND's, MicroBooNE's, ICARUS's and DUNE's GDML, xz; SBND's channel map; ICARUS's transcribed optics and PMTs), each with its source, sha256, rebuild command and why this file (`SOURCES.json`), checked at conversion (`lumen_tpc.prepare`) |
| `src/lumen_tpc/larsoft_optics.py`, `data/` | LArSoft's public LAr and reflector tables (written by `tools/transcribe.py`) |
| `src/lumen_tpc/sensor_values/` | the PMT, X-ARAPUCA and ArCLight value sets, `lumen_tpc:<set>` (written by `tools/transcribe.py`; DUNE's by `tools/dune_values.py`) |
| `src/lumen_tpc/references.json` | the reference manifest of the comparisons (`python -m lumen.compare charge|geometry|gradients NAME --package lumen_tpc`) |
| `docs/detectors.md`, `docs/dune.md`, `docs/icarus.md`, `docs/validation-report.md` | the detectors; DUNE; ICARUS; the comparisons' report |
| `refs/` | how every reference is made (`README.md`: the recipes, built with `python -m lumen.compare reference build` in lumen-sim) and the LArSoft cross-check's tools (`larsoft/`) |
| `notebooks/` | the user notebooks (Start here, above) |
| `tests/` | the recipes', value sets' and references' tests (`pytest`) |

What runs where: `pytest` here needs no GPU except the notebooks. The MC gate runs from clones of lumen and lumen-tpc,
not from a pip install, since it compares lumen's git checkout with a base ref (`PYTHONPATH=lumen/src:lumen-tpc/src`,
or `pip install -e` of both). The gate (`python -m lumen.compare gate --package lumen_tpc [NAME ...] [--base REF]`: lumen's latest release tag, or REF, installed with its own pinned dependencies in an
isolated environment, and the working tree, each converting the detectors with the recipes and running the same photons
and seeds on the same GPU, compared bit for bit; a change meant to alter outputs fails it by design and is validated by
the charge and gradient checks), the gradient gates on 64 seeds and the comparisons with LArSoft and Geant4 need a GPU;
they run on a GPU host before a release, not on GitHub.