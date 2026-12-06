# lumen-tpc

[lumen](https://github.com/OmarAlterkait/lumen) for liquid-argon TPCs: SBND, MicroBooNE and ICARUS (LArSoft), and
DUNE's FD1, FD2 and ND-LAr. It holds each detector's recipe and inputs (GDML, LArSoft's optics tables, the PMT and
X-ARAPUCA values, each with its source) and the comparisons with Geant4 and LArSoft.

## Install

Linux, Python 3.10 to 3.13 and, for full speed, an NVIDIA GPU with a CUDA 12 driver. In a fresh environment:

```bash
python -m venv lumen-env && source lumen-env/bin/activate
pip install "lumen[cuda] @ git+https://github.com/OmarAlterkait/lumen.git@v0.2.4" \
    "lumen-tpc[notebooks] @ git+https://github.com/OmarAlterkait/lumen-tpc.git@v0.2.4"   # no GPU: the second package only
export LUMEN_CACHE=/path/with/space/lumen-cache   # converted detectors, compiled kernels, references: kept between runs
mkdir -p $LUMEN_CACHE
```

This installs lumen 0.2.4 with it. If pip or JAX complains, see lumen's
[install page](https://github.com/OmarAlterkait/lumen/blob/v0.2.4/docs/howto/install.md#when-it-fails).

### Or in a container

Instead of pip, lumen's container image holds everything lumen and lumen-tpc need to run: Python, JAX with CUDA 12,
tallymap and Jupyter. The code is not inside it: it comes from your clones, so one image serves any commit and your
edits take effect. The images are public on the GitHub Container Registry (no login), one per release, built by lumen's
`images` workflow from its `tools/images/`:

| Image | Holds | For | Size |
|---|---|---|---|
| `ghcr.io/omaralterkait/lumen:0.2.4` | Python 3.10, JAX 0.6.2 with CUDA 12, tallymap v0.9.3, Jupyter | simulating, fitting, the notebooks | 3.6 GB |
| `ghcr.io/omaralterkait/lumen-sim:0.2.4` | the above, plus Geant4 10.7.4, ROOT 6.26 and WCSim | building the Geant4 references | 4.9 GB |

```bash
apptainer pull docker://ghcr.io/omaralterkait/lumen:0.2.4          # writes lumen_0.2.4.sif (or: docker pull ...)
git clone --branch v0.2.4 https://github.com/OmarAlterkait/lumen.git
git clone --branch v0.2.4 https://github.com/OmarAlterkait/lumen-tpc.git
export LUMEN_CACHE=/path/with/space/lumen-cache && mkdir -p $LUMEN_CACHE
apptainer exec --nv -B $LUMEN_CACHE lumen_0.2.4.sif env PYTHONPATH=$PWD/lumen/src:$PWD/lumen-tpc/src \
    python -c "import lumen, lumen_tpc, jax; print(lumen.__version__, jax.devices())"      # --nv: use the GPU
```

Every command on this page runs the same way, prefixed with `apptainer exec --nv -B $LUMEN_CACHE lumen_0.2.4.sif env
PYTHONPATH=...`. Run it from the directory that holds the clones: apptainer sees only your home, the current directory
and `/tmp`; bind (`-B`) every other directory a run reads or writes. [The images
page](https://github.com/OmarAlterkait/lumen/blob/v0.2.4/docs/howto/images.md) covers Docker, the notebooks and pinning
an image by digest.

## Quick start: a muon in SBND, against Geant4

Geant4 tracked an 800 MeV muon through SBND and saved its charged steps and the photon hits it recorded (a 0.7 MB file
from this repository's release, fetched and checked on first use). lumen makes light from the same steps and compares
its expected hits with Geant4's, sensor by sensor:

```python
import lumen
import lumen_tpc
from lumen.compare import event, references
from lumen_tpc import runs

det = lumen.load(lumen.convert("lumen_tpc:sbnd", out="sbnd.lumen", overwrite=True))   # the detector file, once (~1 min)
files = references.product("g4ref-events-tpc-933e631d", extra=[lumen_tpc.REFERENCES])  # the Geant4 events
muon = event.read(files / "sbnd_mu800.npz")

light = event.simulate(det, muon, samples=2**18, seed=0)           # scintillation and Cherenkov light of every step
pe = lumen.readout.pe(light, det.params())
print(f"{float(pe.sum()):.0f} photoelectrons on {pe.shape[0]} sensors")

run = runs.config("sbnd", "g4ref")            # the settings lumen's Geant4 references ran (prescaled, Cherenkov on)
res = event.compare(det, muon, run.params(det.params()), lights=run.lights, samples=2**18, seed=0, dt=4.0, nt=1000)
s = res["summary"]
print(f"lumen / Geant4 = {s['ratio']:.4f} ± {s['err']:.4f}; chi2/ndf {s['chi2'] / s['ndf']:.2f} over {s['ndf']} sensors")
```

The first run takes a few minutes, most of it the conversion and the first compilation (3.6 minutes on an RTX 2080
Ti with empty caches; 1.2 minutes when run again); a CPU runs it too.
`samples` is how many Monte Carlo photons stand for the light (more samples, smaller errors); the physics comes from
the steps. The ratio should be 1 within its error (0.9988 ± 0.0071 here). Notebooks 00 and 02 go through each step with plots.

## Any detector, against a Geant4 reference: ICARUS

A comparison reads a Geant4 reference that you generate first, on CPUs, in lumen's `lumen-sim` image (Geant4 10.7.4
and g4ref, [images](https://github.com/OmarAlterkait/lumen/blob/v0.2.4/docs/howto/images.md)), then runs on a GPU. A
tenth of ICARUS's reference (100 of its 1000 chunks) took 126 s on 32 CPU cores:

```bash
python -c 'import lumen; lumen.convert("lumen_tpc:icarus", out="icarus.lumen", overwrite=True)'
apptainer pull docker://ghcr.io/omaralterkait/lumen-sim:0.2.4      # 4.9 GB, once
git clone --branch v0.2.4 https://github.com/OmarAlterkait/lumen.git
git clone --branch v0.2.4 https://github.com/OmarAlterkait/lumen-tpc.git
apptainer exec -B $LUMEN_CACHE lumen-sim_0.2.4.sif env PYTHONPATH=lumen/src:lumen-tpc/src \
    python -m lumen.compare reference build icarus-g4ref-export --package lumen_tpc --chunks 0-99 --jobs $(nproc)
python -m lumen.compare charge icarus --package lumen_tpc --detector-file icarus.lumen --photons-factor 0.1   # a GPU
```

The check prints how many of its rows pass (`charge icarus: 23/23 pass`) and writes the rows (the total light ratio, per-sensor
agreement, timing, each with its pass, fail or reported) to `validation/charge_icarus.json`;
`python -m lumen.compare report validation` makes them a Markdown table. The reference goes into `$LUMEN_CACHE/data` (`LUMEN_DATA`), where
the check finds it. `python -m lumen.compare list --package lumen_tpc` lists every check;
[the CLI page](https://github.com/OmarAlterkait/lumen/blob/v0.2.4/docs/reference/cli.md) every command.

## References

The Geant4 references the tests and the validation report compare against are generated by the recipes in
`src/lumen_tpc/references.json`, in lumen-sim ([refs/README.md](refs/README.md) says how). Nothing is downloaded. The
LArSoft cross-check is optional and made by you: LArSoft is not in lumen-sim (refs/README.md, "The LArSoft
cross-check").

## Notebooks

Five notebooks in `notebooks/` of the repository (clone it as above), SBND as the running example. `LUMEN_NOTEBOOKS`
names where they put the converted detector (default `./lumen-notebooks`). Run 00 first: 02 to 04 load the detector
file it converts.

| Notebook | What it shows | Minutes: 48 CPU cores | RTX 2080 Ti | A100 | H200 |
|---|---|---|---|---|---|
| [`00_quickstart`](notebooks/00_quickstart.ipynb) | a muon and an electron from Geant4 steps: charge and time per sensor, event displays | 2.5 | 3.5 | 2.4 | 1.1 |
| [`01_convert`](notebooks/01_convert.ipynb) | the GDML and the recipe to a detector file; the geometry and overlap checks | 0.5 | 0.6 | 0.3 | 0.2 |
| [`02_compare_geant4`](notebooks/02_compare_geant4.ipynb) | a muon and an electron generated in Geant4, through lumen; the charge check against SBND's references | not measured | 3.2 | 1.2 | not measured |
| [`03_gradients`](notebooks/03_gradients.ipynb) | derivatives of a run against finite differences; the Cramér-Rao bound; a loss landscape | 17 | 13 | 7.5 | 4.7 |
| [`04_calibrate`](notebooks/04_calibrate.ipynb) | three optical parameters fitted; their uncertainty, a profile scan, coverage over toys | GPU only | 31 | 18 | 12 |

The GPU columns are measured with lumen 0.2.4, the notebooks in order from empty caches (compilation included);
the CPU column was not measured again for this release.

Notebook 02 compares with Geant4 runs it generates. Run in lumen-sim, it builds them itself: rows 0 and 100 of SBND's
events table (a muon of 800 MeV and an electron of 30 MeV) and a tenth of SBND's two charge references
(`sbnd-g4ref-export sbnd-g4ref-original --chunks 0-59`); the whole notebook took 16 minutes there on an A100 with
28 CPU cores, from empty references, most of it Geant4 on the muon (one event runs on one core: 766 s). Anywhere else
its cells print the commands to run in lumen-sim. Its row in the table is measured with the references built, in the
lumen image, the conversion excluded (on the A100 with the compilation caches of an earlier run).

## More

- [The detectors](docs/detectors.md): every recipe, its inputs and their sources; [ICARUS](docs/icarus.md);
  [DUNE](docs/dune.md).
- [The validation report](docs/validation-report.md): every comparison with Geant4 and LArSoft.
- [How each reference is made](refs/README.md), and the optional LArSoft cross-check.
- lumen's [documentation](https://github.com/OmarAlterkait/lumen/blob/v0.2.4/docs/index.md): the API, errors,
  parameters, the container images.
- Working on this repository: [AGENTS.md](AGENTS.md).
