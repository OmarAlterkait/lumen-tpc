# How lumen-tpc's references are made

lumen-tpc's Geant4 references are built by whoever runs the checks, from the recipes in
`src/lumen_tpc/references.json`, in the lumen-sim image (lumen's `docs/howto/references.md`, `docs/howto/images.md`):

```bash
python -m lumen.compare reference list --package lumen_tpc
python -m lumen.compare reference build sbnd-g4ref-export sbnd-g4ref-original --package lumen_tpc --jobs 32
```

| Recipes | Geometry | Sources |
|---|---|---|
| `sbnd-g4ref-export`, `sbnd-g4ref-original` | the overlap-free export of `lumen_tpc:sbnd` (it cut an overlap); SBND's public GDML (the product `gdml`), its run reported beside the export's | `src/lumen_tpc/sources/sbnd.cfg` |
| `microboone-g4ref-export`, `microboone-g4ref-original` | the export (it cut overlaps); MicroBooNE's public GDML with LArSoft's public optics added (`lumen_tpc.microboone_optics`, the recipe's `prepare` step: Geant4 has no other source of them) | `sources/microboone.cfg` |
| `dune-fd1-`, `dune-fd1-1x2x6-`, `dune-fd2-`, `dune-ndlar-g4ref-export` | the export, which writes the optics DUNE's GDMLs lack (written as it is: no run on the original) | `sources/<det>.cfg` |

Every recipe runs g4ref (lumen's `src/lumen/compare/g4ref.cc`, Geant4 10.7.4) with photons as primaries at 128 nm;
SBND's and MicroBooNE's split the light at 6.19 eV (`--split-ev`, larsim's PhotonHitConverter energy) and count on
`^volOpDetSensitive`; DUNE's count on each detector's own sensitive volumes (the recipe's `sensors`).

Fixed inputs, not rebuilt (each file's sha256 in the manifest):

- `gdml`: the public GDMLs SBND's and MicroBooNE's detector files are converted from and SBND's PDS mapping,
  unmodified, from the sbndcode and ubcore commits its producer names (each URL and commit there).
- `larsoft-sbnd-v10_26_00`: LArSoft (sbndcode v10_26_00, Geant4 11.2.2, Fermilab's fnal-dev-sl7 image with CVMFS)
  running `sources/sbnd.cfg`'s sources through `refs/larsoft` (`ls_task.sh` per task with `ls_gen.fcl`, `ls_g4.fcl`,
  `sbnd_fullopt_g4.fcl`; per-photon SimPhotons dumps parsed by `parse_dump.py`, reduced by `reduce_compare.py`). lumen-sim
  cannot run LArSoft: this is an external input, identified by its manifest entry (the sbndcode release, the sha256 of
  each fcl file, the container, and every file's sha256), the reported `sbnd_larsoft` cross-check.
- `g4ref-events-tpc-933e631d` (two Geant4 events of SBND, a muon of 800 MeV and an electron of 30 MeV, the notebooks'
  examples).
- The MC gate stores nothing: `python -m lumen.compare gate --package lumen_tpc` runs lumen's latest release tag (or `--base REF`) and the working tree
  on the same GPU, photons and seeds and compares their records bit for bit (lumen's `lumen.compare.mc`).

DUNE's GDMLs ship in `src/lumen_tpc/gdml/` (xz, `SOURCES.json`: their public URLs and commits); the geometry checks
read them there.

## What g4ref changes in Geant4

g4ref links Geant4 10.7.4 unmodified (`G4OpticalPhysics`, photons as primaries). Its stepping action changes two
Geant4 10.7 behaviours, both on by default:

- the photon's speed after a boundary step (`--no-fix-velocity` turns it off): Geant4 10.7 keeps the speed c a photon
  takes on a zero-length step into a volume without RINDEX (and the old medium's speed after a reflection); g4ref sets
  the GROUPVEL of the medium the photon continues in, also after a reflection at which Geant4 relocated the photon
  into an overlapping sibling that contains the point. It moves arrival times, not counts;
- a NoRINDEX kill on a step shorter than 1 um out of a volume without RINDEX into one with RINDEX (`--no-revive`):
  g4ref keeps the photon alive in the medium it re-enters (Geant4 10.7 leaves a photon reflected off a
  dielectric_metal surface inside the volume behind it, and its step back is StepTooSmall only within 1e-9 mm). It
  moves counts.
