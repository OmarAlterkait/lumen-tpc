# How lumen-tpc's references are made

lumen-tpc's Geant4 references are built by whoever runs the checks, from the recipes in
`src/lumen_tpc/references.json`, in the lumen-sim image (lumen's `docs/howto/references.md`, `docs/howto/images.md`):

```bash
python -m lumen.compare reference list --package lumen_tpc
python -m lumen.compare reference build sbnd-g4ref-export sbnd-g4ref-original --package lumen_tpc --jobs 32
```

| Recipes | Geometry | Sources |
|---|---|---|
| `sbnd-g4ref-export`, `sbnd-g4ref-original` | the overlap-free export of `lumen_tpc:sbnd` (it cut an overlap); SBND's public GDML (shipped in `src/lumen_tpc/gdml/`), its run reported beside the export's | `src/lumen_tpc/sources/sbnd.cfg` |
| `sbnd-g4ref-examples` (notebook 00's and the README's events) | SBND's public GDML as it is (its scintillation: LArSoft's prescaled 720 photons per MeV), g4ref `--cherenkov --scintillation --geant4-stock` (Geant4 10.7.4's own Cherenkov count and fast/slow split, as lumen-tpc 0.2.0's g4ref) | `sources/sbnd_examples.json`: a mu- of 800 MeV and an e- of 30 MeV from (-1.0065, 0, 2.547) m along z (seeds 3111009, 3111011); regenerates lumen-tpc 0.2.0's downloaded `g4ref-events-tpc-933e631d` (`sbnd_mu800.npz`, `sbnd_e30.npz`), every step and hit the same. Compare with lumen run as Geant4 ran: `runs.config("sbnd", "g4ref")` |
| `microboone-g4ref-export`, `microboone-g4ref-original` | the export (it cut overlaps); MicroBooNE's public GDML with LArSoft's public optics added (`lumen_tpc.microboone_optics`, the recipe's `prepare` step: Geant4 has no other source of them) | `sources/microboone.cfg` |
| `dune-fd1-`, `dune-fd1-1x2x6-`, `dune-fd2-`, `dune-ndlar-g4ref-export` | the export, which writes the optics DUNE's GDMLs lack (written as it is: no run on the original) | `sources/<det>.cfg` |

Every recipe runs g4ref (lumen's `src/lumen/compare/g4ref.cc`, Geant4 10.7.4) with photons as primaries at 128 nm;
each recipe names the volumes it counts on (its `sensors`: `^volOpDetSensitive` for SBND and MicroBooNE, each DUNE
detector's own sensitive volumes). SBND's charge check splits the light at 6.19 eV (the check's `split_ev`, larsim's
PhotonHitConverter energy).

Nothing is downloaded: every Geant4 reference the checks and the validation report compare against is built by its
recipe in lumen-sim. The `events` checks' references too (`sbnd-g4ref-events-export`, `sbnd-g4ref-events-original`):
each chunk is one Geant4 event, a row of `src/lumen_tpc/sources/sbnd_events.json` (lumen's `tools/g4ref/events.py
table`: 100 mu- of 800 MeV, then 100 e- of 30 MeV), so `--chunks` picks the events. Those events carry the detector file's physics (the export writes argon's full 24,000
photons per MeV): the gated `events` checks and notebook 02 compare them with lumen run on the detector's own
parameters. `sbnd-g4ref-examples`, lumen-tpc 0.2.0's two events rebuilt on the prescaled original GDML, serve notebook
00's `GEANT4_EVENTS` switch and the README's Geant4 block (with `runs.config("sbnd", "g4ref")`), and gate nothing. The MC gate stores nothing:
`python -m lumen.compare gate --package lumen_tpc` runs lumen's latest release tag (or `--base REF`) and the working
tree on the same GPU, photons and seeds and compares their records bit for bit (lumen's `lumen.compare.mc`).

## The LArSoft cross-check (optional)

`sbnd_larsoft` compares lumen with LArSoft's own full optical simulation of SBND at `sources/sbnd.cfg`'s sources. Nothing
of LArSoft's run ships with lumen-tpc: its product `larsoft-sbnd-v10_26_00` is user-supplied (`"user_supplied"` in the
manifest, no release asset, no sha256), and `python -m lumen.compare charge --all --package lumen_tpc` reports the entry as
skipped until you make it. lumen-sim cannot run LArSoft; you need your own LArSoft install, from CVMFS:

- Fermilab's `fnal-dev-sl7` image (Scientific Linux 7) with `/cvmfs` mounted;
- `source /cvmfs/sbnd.opensciencegrid.org/products/sbnd/setup_sbnd.sh` and `setup sbndcode v10_26_00 -q e26:prof`
  (larsoft v10_26_00, larsim v10_22_01, larg4 v10_20_07, artg4tk v13_00_01, geant4 v4_11_2_p02, art 3.14.04).

Then, with `refs/larsoft/`:

1. In the image, run `ls_task.sh` once per task (environment: `WD` the task's directory `RUN_DIR/task_<i>`, `SRC` the sources file
   `src/lumen_tpc/sources/sbnd.cfg`, `NPH` photons per event, `K` events per source, `SEED` the task's seed, distinct per
   task). It writes the per-photon SimPhotons dump `DumpSimPhotons.log.gz` in `WD`. `sbnd_fullopt_g4.fcl` includes
   sbndcode's `g4_full_simulation_sbnd.fcl` (the full optical simulation; its optics are the GDML's).
2. Outside the image (lumen's environment): `python parse_dump.py WD/DumpSimPhotons.log.gz WD/photons.npz` per task.
3. Build `sbnd-g4ref-original` (above), then `python reduce_compare.py RUN_DIR $LUMEN_DATA/larsoft-sbnd-v10_26_00
   --nph NPH --k K`. It writes the product's four files and compares
   them with g4ref's run of the same sources.

A product made before 0.2.3 ran `sbnd.cfg`'s sources at 9.69 eV; 0.2.3 runs them at 9.686 eV (h c / 128 nm), so
`sbnd-g4ref-original` has a new key and the product must be made again from a new LArSoft run.

`python -m lumen.compare charge sbnd_larsoft --package lumen_tpc` then runs the cross-check. Its rows are reported,
never gated (sbnd gates on g4ref on its export). LArSoft times a hit at the end of the photon's first step inside the
OpDet volume, g4ref and lumen at its entry, so its times are not compared at that resolution.

DUNE's GDMLs ship in `src/lumen_tpc/gdml/` (xz, `SOURCES.json`: their public URLs and commits); the geometry checks
read them there.

## What g4ref changes in Geant4

g4ref links Geant4 10.7.4 unmodified (`G4OpticalPhysics`, photons as primaries). Its stepping action changes two
Geant4 10.7 behaviours, both on by default:

- the photon's speed after a boundary step (`--no-fix-velocity` turns it off): Geant4 10.7 keeps the speed c a photon
  takes on a zero-length step into a volume without RINDEX (and the old medium's speed after a reflection); g4ref sets
  the GROUPVEL of the medium the photon continues in, also after a reflection at which Geant4 relocated the photon
  into an overlapping sibling that contains the point, or when a ground (glisur) dielectric_dielectric facet loop
  that refracted, swapped the media and then reflected left it beyond the surface (from 0.2.3). It moves arrival
  times, not counts;
- a NoRINDEX kill on a step shorter than 1 um out of a volume without RINDEX into one with RINDEX (`--no-revive`):
  g4ref keeps the photon alive in the medium it re-enters (Geant4 10.7 leaves a photon reflected off a
  dielectric_metal surface inside the volume behind it, and its step back is StepTooSmall only within 1e-9 mm). It
  moves counts.

Its other defaults (the Cherenkov photon count, the scintillation split, a hit's reflection count) and the flags that
restore Geant4's own are listed in lumen's docs/howto/references.md.
