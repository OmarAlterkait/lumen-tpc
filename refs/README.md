# How each reference product was made

The products of `src/lumen_tpc/references.json`, each published as a release asset (`<id>.tar.gz`) and fetched on
first use. Each product's `producer` entry in the manifest records the tool, its commit, image and settings.

| Product | Producer |
|---|---|
| `gdml` | `make_store.sh`: the public GDMLs SBND's and MicroBooNE's detector files are converted from and SBND's PDS mapping, downloaded from the sbndcode and ubcore commits its producer names (sha256 checked) |
| `sbnd-g4ref-original`, `microboone-g4ref-original` | g4ref on the original GDMLs: their producers' `run` blocks with lumen's `tools/g4ref` (`references.sh --runs`, `make_store.sh --runs`) |
| `sbnd-g4ref-export`, `microboone-g4ref-export` | g4ref on the overlap-free exports (`python -m lumen.compare.ownership`), the same way |
| `dune-fd1-g4ref-export-7c5f402a` | g4ref 7c5f402a on the overlap-free export (`python -m lumen.compare export`) of the detector file `lumen_tpc:dune_fd1` (the export writes its optics; DUNE's GDMLs carry none, so no run on the original), point sources at 128 nm in the active LAr (`dune_fd1_sources.cfg`, kept inside); its producer's `run` block with `references.sh --runs`, `make_store.sh --runs` |
| `dune-fd1-1x2x6-g4ref-export-7c5f402a` | the same for `lumen_tpc:dune_fd1_1x2x6` (`dune_fd1_1x2x6_sources.cfg`) |
| `dune-fd2-g4ref-export-7c5f402a` | the same for `lumen_tpc:dune_fd2` (`dune_fd2_sources.cfg`) |
| `dune-ndlar-g4ref-export-7c5f402a` | the same for `lumen_tpc:dune_ndlar` (`dune_ndlar_sources.cfg`) |
| `larsoft-sbnd-v10_26_00` | LArSoft (sbndcode v10_26_00, Geant4 11.2.2, Fermilab's fnal-dev-sl7 image) full optical simulation of `sbnd-g4ref-original`'s sources: larsim LightSource point sources through `refs/larsoft` (`ls_task.sh` per task with `ls_gen.fcl`, `ls_g4.fcl`, `sbnd_fullopt_g4.fcl`), per-photon SimPhotons dumps parsed by `parse_dump.py` and reduced by `reduce_compare.py` into the g4ref product form; the `sbnd_larsoft` cross-check |
| `gdml-dune-1861034b` | DUNE's public GDMLs (`src/lumen_tpc/gdml/SOURCES.json`: dunecore 1861034b, 2x2_sim 7c621864), decompressed: the geometry checks' Geant4 probes |
| `mc-gate-tpc-3b241f1` | the MC gate's stored records at lumen 3b241f1 with tallymap 0.7.1 on an RTX 2080 Ti, from before the gate compared a base ref with the working tree; no check reads it |

`microboone_optics.gdml` (inside `microboone-g4ref-original`) is written by `microboone_optics.py` from the product
`gdml`'s `microboone.gdml` (sha256 f18c8e60...) and this package's LArSoft tables: its output is the stored file byte for
byte (sha256 2268bca0...), and `make_store.sh` refuses a run GDML that differs.

The MC gate stores nothing: `python -m lumen.compare gate --package lumen_tpc` runs lumen's latest release tag (or
`--base REF`) and the working tree on the same GPU, photons and seeds and compares their records bit for bit (lumen's
`lumen.compare.mc`); each `mc` entry names its detector and the parameter keys it differentiates, and its photons are
written from the gradients entry of the same name. `mc-gate-tpc-3b241f1` is an earlier stored record, read by no check.

Fixed inputs, kept as stored (no producer in any repository): the source configurations `sbnd_sources_1e7.cfg` and
`microboone_sources_2e7.cfg` (kept inside their g4ref products) and `g4ref-events-tpc-933e631d` (two Geant4 events of
SBND, a muon of 800 MeV and an electron of 30 MeV, the notebooks' examples).

## What g4ref changes in Geant4

g4ref (lumen's `tools/g4ref/g4ref.cc`) links Geant4 10.7.4 unmodified (`G4OpticalPhysics`, photons as primaries). Its
stepping action changes two Geant4 10.7 behaviours, both on by default and used by every g4ref product here:

- the photon's speed after a boundary step (`--no-fix-velocity` turns it off): Geant4 10.7 keeps the speed c a photon
  takes on a zero-length step into a volume without RINDEX (and the old medium's speed after a reflection); g4ref sets
  the GROUPVEL of the medium the photon continues in. `tools/g4ref/velocity_after_relocation.patch` (already in
  `g4ref.cc`) extends it to a reflection after which Geant4 relocated the photon into an overlapping sibling that
  contains the point: the photon continues in that sibling's medium. It moves arrival times, not counts;
- a NoRINDEX kill on a step shorter than 1 um out of a volume without RINDEX into one with RINDEX (`--no-revive`):
  g4ref keeps the photon alive in the medium it re-enters (Geant4 10.7 leaves a photon reflected off a
  dielectric_metal surface inside the volume behind it, and its step back is StepTooSmall only within 1e-9 mm). It
  moves counts.
