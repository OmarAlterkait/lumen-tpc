# The LArSoft detectors

lumen-tpc holds the recipes (`lumen_tpc.larsoft`), LArSoft's public optics tables (`lumen_tpc.larsoft_optics`)
and the PMT value sets of SBND and MicroBooNE. Convert one once from its GDML and load its file:

```python
import os
from pathlib import Path

import lumen

out = Path(os.environ.get("LUMEN_EXAMPLES_OUT", "lumen-examples"))
path = lumen.convert("lumen_tpc:microboone", out=out / "microboone.lumen", overwrite=True)   # once
det = lumen.load(path)
print(det)
print(len(det.params()), "parameters;", len(det.sensor_table().name), "sensors")
```

| Name | Detector | Sensors | PMT values (sensor model `lumen:sensor`) |
|---|---|---|---|
| `sbnd` | SBND (sbndcode's full-simulation GDML) | PMTs and X-ARAPUCAs, counted on entry, in four groups by sbndcode's type: `pmt_coated` (96), `pmt_uncoated` (24), `xarapuca_vuv` (96), `xarapuca_vis` (96) | `lumen_tpc:sbnd_pmt`, `lumen_tpc:sbnd_pmt_uncoated`, `lumen_tpc:sbnd_xarapuca_vuv`, `lumen_tpc:sbnd_xarapuca_vis` (one per group) |
| `microboone` | MicroBooNE (LArSoft's public optics and scintillation) | the optical-detector discs, counted on entry | `lumen_tpc:microboone_qe` (readout `pe`) |
| `dune_fd1`, `dune_fd1_1x2x6`, `dune_fd2`, `dune_ndlar` | DUNE's far detectors and ND-LAr, their GDML shipped here: [dune.md](dune.md) | X-ARAPUCAs, ArCLight tiles | `lumen_tpc:dune_*` |
| `icarus` | ICARUS, made from its inputs (shipped here): [icarus.md](icarus.md) | the PMTs of both cryostats | the PMT input |

SBND has four modelled groups: read each with `light.group("pmt_coated")` and so on. SBND's LAr scintillates as
sbndcode's LArProperties give it: LArSoft's standard_properties under sbndcode's opticalproperties_sbnd.fcl, at the
physical yield, 24000 photons/MeV, with the muon's fast share 0.23 (ScintByParticleType true) and time constants 6 ns
and 1300 ns. These replace the GDML's keys: its yield, 720, carries LArSoft's ScintPreScale, which stands in for the
detection efficiency that the value sets apply here, and its YIELDRATIO 0.27 is not what LArSoft uses. SBND's readout gate is 0 to 6500 ns after emission (five of
LAr's 1.3 µs slow scintillation time constants); `lumen.simulate(..., gate=(start, end))` overrides it for a run.
SBND's GDML gives its scintillation in Geant4 10's keys (FASTCOMPONENT, YIELDRATIO, ...); the recipe replaces them
with the keys above. MicroBooNE's GDML has none: its LAr scintillates as MicroBooNE's Geant4 jobs give it
(uboonecode standard_g4_uboone.fcl: ubevt services_microboone_simulation.fcl's microboone_g4_services over
standard_properties): 40000 photons/MeV, the muon's fast share 0.23 (ScintByParticleType true), time constants 6 ns and
1590 ns. Its ScintPreScale 0.0093 and Cherenkov switch (off) are settings of MicroBooNE's run, not of the detector:
`lumen_tpc.runs.config("microboone", "larsoft")` sets them for a comparison with its LArSoft output.

## Where the GDML comes from

Every detector's inputs ship in the package (`src/lumen_tpc/gdml/`, the GDML xz-compressed), so a conversion reads
nothing else: SBND's `sbnd_v02_00_full_simulation.gdml` with its channel map `sbnd_pds_mapping.json` (sbndcode), and
MicroBooNE's `microboone.gdml` (ubcore), both as published. `gdml/SOURCES.json` gives each file's source repository,
commit and path, its sha256 (checked when it is converted), its rebuild, and why this file: MicroBooNE's is not its default: the
older MCC5 geometry, on which the recipe, sources and references were made, where MicroBooNE's own configuration loads
`microboonev12.gdml` (ICARUS, DUNE and ND-LAr: their pages).

What each recipe decides, and why, is in the module docstring of `lumen_tpc.larsoft`. The value sets are written by
`tools/transcribe.py` from sbndcode v10_26_00, sbnd_data v01_42_00, larsim v10_22_01 (the PhotonHitConverter energy
that splits the VUV and visible bands), uboone's ubevt and ubsim (MicroBooNE's QE), and it writes LArSoft's LAr
tables (`data/larsoft_optics_public.json`) from lardataalg's larproperties.fcl. Every number is parsed from its source and cites its file and line (`provenance.fields`); a number lumen needs that
no source gives (fit ranges, the charge histogram's grid, an efficiency or gain of 1) is a stated choice with its
reason (`provenance.choices`), and the tests check that every field is one or the other. The validation report is
regenerated after a change to the value sets or the recipes.

What SBND's sets do not take from sbndcode, or leave out, is each set's note (`provenance["warning"]`, read with
`lumen.sensors.load_model("lumen_tpc:sbnd_pmt").provenance`; a transcribed set's note is not warned at load).
DUNE's sets: [dune.md](dune.md).

### SBND's value sets against sbndcode's digitisation

Each set's `provenance.warning` states these, with their sbndcode v10_26_00 lines, as `tools/transcribe.py` writes them:

- **Re-emission and box times.** sbndcode draws the TPB re-emission time (`timeTPB`) and the VUV X-ARAPUCA box time
  (`TimeXArapucaVUV`) with `CLHEP::RandGeneral`, whose `fire()` returns a value in [0, 1). It adds that value as ns
  (`DigiPMTSBNDAlg.cc:58, 248`; `DigiArapucaSBNDAlg.cc:45, 50, 118, 138, 210`), so in sbndcode both times are under
  1 ns.
  - lumen's sets keep the physical tables, read in their 1 ns bins.
  - Their photons are later than sbndcode's: by the TPB time on PMTs and visible X-ARAPUCAs (mean 30.2 ns, a tail to
    1 µs), and by the box time on VUV X-ARAPUCAs (mean 3.5 ns, to 20 ns).
  - This matters for timing compared with sbndcode's digitised output. It does not matter against Geant4 or LArSoft's
    SimPhotons, which have neither time.
  - A VUV X-ARAPUCA's visible light is timed with the box time in sbndcode, not the TPB time
    (`DigiArapucaSBNDAlg.cc:138`).
- **SiPM cross-talk** (X-ARAPUCA). A photoelectron (or dark count) counts as two with the probability
  `digi_arapuca_sbnd.fcl` sets, as one extra photoelectron's charge and never more (`DigiArapucaSBNDAlg.cc:120, 440`).
  It is the SPE's `crosstalk` field. The PMT sets omit it (sbndcode has none), so there it is 0 and fixed.
- **PMT non-linearity**, not modelled. From 100 photoelectrons within 5 ns on one tube, sbndcode scales each 1 ns
  bin's photoelectrons by 1 / sqrt(1 + (x / PEsat)^alpha), with PEsat and alpha per channel from its calibration
  database (`digi_pmt_sbnd.fcl:52`, `PMTAlg/pmtnonlinearity_config.fcl`). That is a 9 % loss at 100 photoelectrons on
  average (2–23 % by channel), rising above.
- **Hits.** sbndcode's digitisers write waveforms; hits come from a hit finder downstream, which is not transcribed. A
  hits set's zero window and zero charge noise are therefore stated choices.
- **Not modelled either:** the DAPHNE waveform; the SPE shapes and gains are sbndcode's defaults, not the per-channel
  calibrations of production.

## Overlapping siblings

SBND's and MicroBooNE's GDML place overlapping siblings (MicroBooNE's wire planes overlap volTPCActive). lumen gives
each shared region one owner (`lumen.geometry.ownership`); Geant4 on the original GDML navigates the overlap its own
way. `lumen.compare.ownership.export(det, path)` writes the overlap-free GDML that says lumen's ownership in Geant4's
terms, so a Geant4 reference runs the geometry lumen simulates. The charge and geometry comparisons gate against
Geant4 on that export (the g4ref products whose producer has an `export`) and report Geant4 on the original GDML beside it; on
MicroBooNE Geant4 on the export sees 0.784 of the light Geant4 on the original sees, on SBND 0.9994 ± 0.0007.

## Validation summary (0.2.3)

Every gated row of the 0.2.3 checks (charge, Geant4 events, geometry and gradients; lumen 0.2.3, lumen-sim 0.2.3)
passes, 260 of 260: the numbers are in [validation-report.md](validation-report.md).

## Comparisons

`python -m lumen.compare charge|geometry|gradients NAME --package lumen_tpc --detector-file NAME.lumen` runs lumen's
checks (`lumen.compare`) with this package's reference manifest (`src/lumen_tpc/references.json`); the records make
`docs/validation-report.md` (`python -m lumen.compare report`); the references are built from the manifest's recipes
in lumen's lumen-sim image (`python -m lumen.compare reference build`; `refs/README.md` says what each recipe runs). These, and the gradient gates on 64 seeds, need a GPU and run before a
release, not in CI.
