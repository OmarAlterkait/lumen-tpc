# AGENTS.md: lumen-tpc for a coding agent

lumen-tpc is the liquid-argon package of [lumen](https://github.com/OmarAlterkait/lumen) (a differentiable
optical-photon simulation in JAX): the recipes, inputs, LArSoft optics tables, PMT/X-ARAPUCA/ArCLight value sets and
reference manifest of SBND, MicroBooNE, ICARUS and DUNE. It has no simulation code of its own: lumen converts and
simulates. Users start at `README.md`.

## Layout

| Path | What |
|---|---|
| `src/lumen_tpc/__init__.py` | `DETECTORS` (name: recipe, GDML, inputs), `REFERENCES`, `prepare` |
| `src/lumen_tpc/larsoft.py`, `dune.py`, `icarus.py` | the recipes (`lumen.convert("lumen_tpc:NAME")`) |
| `src/lumen_tpc/runs.py` | the run modes: physical, or a reference simulation's settings, for a comparison |
| `src/lumen_tpc/larsoft_optics.py`, `larsoft_scintillation.py`, `data/` | LArSoft's public LAr and reflector tables |
| `src/lumen_tpc/gdml/` | each detector's inputs (GDML xz, channel maps, ICARUS's optics and PMTs) with source, sha256 and rebuild (`gdml/SOURCES.json`) |
| `src/lumen_tpc/sensor_values/` | the value sets, `lumen_tpc:<set>`, written by `tools/transcribe.py` and `tools/dune_values.py` |
| `src/lumen_tpc/references.json`, `sources/` | the reference manifest of the checks (`python -m lumen.compare ... --package lumen_tpc`) and their source configs |
| `refs/` | how every reference is made; `refs/larsoft/` the optional LArSoft cross-check |
| `tools/` | `transcribe.py`, `dune_values.py`, `icarus_inputs.py`: the value sets and inputs from their public sources |
| `notebooks/` | the five user notebooks |
| `tests/` | recipes, value sets, runs, references, docs, notebooks |
| `docs/` | detectors, ICARUS, DUNE, the validation report (generated) |

## Set up and test

```bash
git clone https://github.com/OmarAlterkait/lumen.git ../lumen          # lumen's tools (CI, hooks) and, editable, its code
pip install -e "../lumen[cuda,dev,plot]" pytest jupyter nbclient nbformat ipykernel   # no GPU: drop cuda
pip install --no-deps -e .
pre-commit install --hook-type pre-commit --hook-type commit-msg --hook-type pre-push
JAX_PLATFORMS=cpu pytest -m "not slow" -q            # as GitHub runs it; the notebooks skip themselves without a GPU
pytest tests/test_notebooks.py                       # on a GPU: the five notebooks end to end
../lumen/tools/ci/local.sh                           # GitHub's CI on HEAD, a fresh clone and venv per cell (needs uv)
```

`--no-deps` keeps your editable lumen: this package pins lumen's release tag, which pip would install over it
(lumen's `docs/dev/README.md`). To test against the pinned release instead: `pip install -e ".[notebooks,test]"`.

## Rules

- **No site paths, accounts or private data in the repository** (lumen's style rules 9 and 13). The privacy guard
  (lumen's `tools/hooks/privacy_guard.py`, run when `LUMEN_PRIVATE_PATTERNS` names the maintainer's patterns file)
  checks staged content, commit messages and pushes.
- **Hooks pass before a commit**: `pre-commit run --all-files` (ruff format, ruff check, the privacy guard).
- **lumen's `tools/ci/local.sh` passes on the exact commit before it is pushed**, run from this checkout:
  `../lumen/tools/ci/local.sh`.
- **Results are bitwise.** A change to a recipe, a value set or an input that is meant to keep outputs identical must
  keep them bit for bit: the MC gate, `python -m lumen.compare gate --package lumen_tpc` (run by lumen's `tools/ci/gpu.sh
  ../lumen-tpc` on a GPU), compares this tree and lumen's with the last release of both (each side runs
  from its own trees: a release that follows a lumen API change is gated too) on the same GPU; it needs the release
  tags in both clones (`git fetch --tags`). A change meant to move results fails
  it by design; it is validated by the charge and gradient checks and the validation report regenerated
  (`docs/validation-report.md`, lumen's `tools/validation/reports.sh`).
- Every number in a value set or input cites its source (`provenance`); the tests check it. Value sets and inputs are written by
  the scripts in `tools/`, never by hand.
- lumen is pinned at its release tag (`pyproject.toml`); a lumen API change is followed here in the same release.
- Style: lumen's `docs/dev/style.md`.
