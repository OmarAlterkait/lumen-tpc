# The LArSoft detectors

lumen-tpc holds the recipes (`lumen_tpc.larsoft`), LArSoft's public optics tables (`lumen_tpc.larsoft_optics`)
and the sensor value sets of SBND and MicroBooNE. Convert one once from its GDML and load its file:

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
| `microboone` | MicroBooNE (LArSoft's public optics and scintillation) | its 32 PMTs' optical-detector discs, counted on entry | `lumen_tpc:microboone_qe` (readout `pe`) |
| `dune_fd1`, `dune_fd1_1x2x6`, `dune_fd2`, `dune_ndlar` | DUNE's far detectors and ND-LAr, their GDML shipped here: [dune.md](dune.md) | X-ARAPUCAs, ArCLight tiles | `lumen_tpc:dune_*` |
| `icarus` | ICARUS, made from its inputs (shipped here): [icarus.md](icarus.md) | the PMTs of both cryostats | the PMT input |

SBND has four modelled groups: read each with `light.group("pmt_coated")` and so on. SBND's LAr scintillates as
sbndcode's LArProperties give it: LArSoft's standard_properties under sbndcode's opticalproperties_sbnd.fcl, at the
physical yield, 24000 photons/MeV, with the muon's fast share 0.23 (ScintByParticleType true) and time constants 6 ns
and 1300 ns. These replace the GDML's keys: its yield, 720, is lardataalg's 24000 times LArSoft's default
ScintPreScale 0.03 (a prescale stands in for the detection efficiency that the value sets apply here; SBND's own fcl
sets 0.0392), and its YIELDRATIO 0.27 is not what LArSoft uses. SBND's readout gate is 0 to 6500 ns after emission (five of
LAr's 1.3 µs slow scintillation time constants); `lumen.simulate(..., gate=(start, end))` overrides it for a run.
SBND's GDML gives its scintillation in Geant4 10's keys (FASTCOMPONENT, YIELDRATIO, ...); the recipe replaces them
with the keys above. MicroBooNE's GDML has none: its LAr scintillates as MicroBooNE's Geant4 jobs give it
(uboonecode standard_g4_uboone.fcl: ubevt services_microboone_simulation.fcl's microboone_g4_services over
standard_properties): 40000 photons/MeV, the muon's fast share 0.23, time constants 6 ns and 1590 ns. Those are the
muon's; MicroBooNE's jobs set ScintByParticleType true with a yield per particle (electron 33333, proton 32000, alpha
28000 photons/MeV; `services_microboone_simulation.fcl:91-103`), which its legacy LArG4 reads (larsim's default
calculator, `ISCalculationSeparate.cxx:128-186`). Here every particle takes the muon's 40000 and 0.23, so an
electron's light is 1.20 times MicroBooNE's, a proton's 1.25 and an alpha's 1.43. Its ScintPreScale 0.0093 and Cherenkov switch (off) are settings of MicroBooNE's run, not of the detector:
`lumen_tpc.runs.config("microboone", "larsoft")` sets them for a comparison with its LArSoft output.

## Where the GDML comes from

Every detector's inputs ship in the package (`src/lumen_tpc/gdml/`, the GDML xz-compressed), so a conversion reads
nothing else: SBND's `sbnd_v02_00_full_simulation.gdml` with its channel map `sbnd_pds_mapping.json` (sbndcode), and
MicroBooNE's `microboonev12.gdml` (ubcore), both as published. `gdml/SOURCES.json` gives each file's source
repository, commit and path, its sha256 (checked when it is converted), its rebuild, and why this file (ICARUS, DUNE
and ND-LAr: their pages).

MicroBooNE's is the file its LArSoft jobs load: ubcore's `geometry_microboone.fcl` (`microboone_geo`, GDML
`microboonev12.gdml` since ubcore 324c1ad6, 2018, through v11_01_00), the Geometry service of every MicroBooNE job
(ubevt `services_microboone_basic.fcl:33`). It places the 32 PMTs (`volPMT`) and the 4 acrylic light-guide paddles
(`volPaddle_PMT`). LArSoft's optical detectors are the volumes named `volOpDetSensitive` (larcorealg
`GeometryBuilderStandard`), one in each PMT and none in a paddle, so the detector file has 32 sensors and the paddles
are opaque acrylic, as in LArSoft's simulation. ubcore's readout map counts 36 optical detectors
(`microboone_opdetmap.fcl`: the 32 PMTs and the 4 paddles) and the QE table 36 channels; the value set is one QE for
every PMT. lumen-tpc before 0.2.4 shipped `microboone.gdml` instead: ubcore's README calls it the old MCC5 geometry
(MicroBooNE's default until 2015), with 30 PMTs on an idealised grid and no paddles.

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
- **Not modelled either:** the DAPHNE waveform. The PMT pulse and gain are sbndcode's "ideal" single photoelectron
  (`PMTSinglePEmodel: "ideal"`: a two-sided Gaussian from `PMTRiseTime` / `PMTFallTime`, gain `PMTChargeToADC` x
  `PMTMeanAmplitude`). sbndcode's configured default is `"data"` (`digi_pmt_sbnd.fcl:18`): each channel's measured
  response, read from its PDS calibration database, which a per-channel table pulse would need and the sets do not
  transcribe.

### SBND's detector file against SBND's own simulation

Each value follows the source it names; these are where that source is not what SBND's own simulation does, or where
a name says less than the value:

- **The cathode foil's reflectivity is stainless steel's.** The GDML gives the foil's surface `Surface_vm2000`
  (`unified`, `groundfrontpainted`) the table `REFLECTIVITY_STEEL_STAINLESS_Fe7Cr2Ni`: 0.60 and 0.59 at 2.82 and
  2.95 eV, TPB's light. sbndcode's LArSoft tables give vm2000 0.93 there (`opticalproperties_sbnd.fcl`,
  `ReflectiveSurfaceReflectances`' 4th row). The detector file keeps the GDML's, so the key
  `surfaces/Surface_vm2000/REFLECTIVITY` is the steel table. With sbndcode's 0.93 in its place, a 128 nm flash 1 m
  from a wire plane gives 27 % more photoelectrons on the visible X-ARAPUCAs and the uncoated PMTs (4 seeds of 2^20
  photons).
- **One yield and one fast share for every particle.** A material holds one of each: 24000 photons/MeV and the muon's
  fast share, 0.23. SBND's and ICARUS's LArSoft make their light with ISCalcCorrelated (`ionandscint_sbnd.fcl:9`,
  `ionandscint_icarus.fcl:9`), which never reads LArSoft's per-particle ScintYield table (larsim 72d698f8
  `ISCalcCorrelated.cxx:152-160`): a step's photons come from its energy less the electrons that escape
  recombination at its field and dE/dx, and ScintByParticleType only picks the fast share per particle
  (`ISCalc.cxx:41-63`). On SBND's own event files (the notebooks' mu800 and e30) at 0.5 kV/cm that model gives
  muons 23,378 photons/MeV and electrons 23,482 to 24,026, so the single 24000 is within 3 % of it in the TPC's
  active volume. Outside it the field is 0 there (`ISCalcCorrelated.cxx:174`): no recombination model applies, only
  LArQL's escaping electrons are taken away, and a step makes 39,400 to 41,600 photons/MeV between 1.7 and
  5 MeV/cm, 1.6 to 1.7 times the 24000 (computed from larsim's constants, `simulationservices.fcl`, and sbndcode's
  `simulationservices_sbnd.fcl`; not run in LArSoft). SBND's LArSoft makes that light in the LAr outside the TPCs
  (`ionandscint_sbnd.fcl:13-15`: the cryostat, wire planes, field cage and PDS boxes); here it takes the 24000.
  ICARUS's makes none there (`ionandscint_icarus.fcl:8`: the TPCs and wire planes only), where here all LAr
  scintillates. What differs per particle is not modelled here: the fast share (electron 0.27, proton 0.29, alpha
  0.56, where every step here takes 0.23), and the quenching of protons and alphas and their dE/dx-dependent
  recombination.
- **The X-ARAPUCA efficiencies are sbndcode's digitiser's**, which carry the factors its comments give
  (`digi_arapuca_sbnd.fcl:25-27`): 0.8 for the APA mesh ("not simulated in G4"), and on visible light 0.79 for the
  "CPA TPB area". The GDML already places the cathode's TPB as 16 foils on each cathode face, 84 % of its area, so
  with this geometry the 0.79 counts the partial coverage a second time, as sbndcode's full simulation, which uses
  the same digitiser, does too. Without it, the X-ARAPUCAs' visible-light photoelectrons would be 1 / 0.79 = 1.27
  times higher.
- **The OpDet channel is the GDML's copy number**, as in SBND's full optical simulation: art-g4tk's `PhotonSD` keeps
  the copy number as the hit's ID and larsim's `PhotonHitConverter` uses it as the channel. LArSoft's geometry
  numbers OpDets by sorting their centres (`GeoObjectSorterSBND::compareOpDets`: z, then y, then x). That sort of the
  detector file's sensor positions (to 10 µm; not run in LArSoft) gives another number than the copy number for 144
  of the 312 sensors, all on the x > 0 side; were `sbnd_pds_mapping.json` keyed by it, 96 X-ARAPUCAs would swap
  `xarapuca_vis` and `xarapuca_vuv`. No public file says which numbering the map uses (it holds no positions); the
  recipe takes the full simulation's. A per-channel comparison with products keyed by the geometry's OpDet number
  (SBND's fast simulation) needs that map.
- **The absorption length is the GDML's**, 2000 cm at every energy. ICARUS and MicroBooNE take LArSoft's table,
  8000 cm up to 8 eV and 2000 cm from 9 eV.
- **Run settings.** The g4ref run (`runs.config("sbnd", "g4ref")`) is the settings lumen's Geant4 references ran
  the GDML with: its scintillation (720 /MeV, fast share 0.27) and Cherenkov light. SBND's own full optical
  simulation reads the same scintillation with Cherenkov light off (sbndcode's `larg4_services_sbnd.fcl:18`); in the
  g4ref run Cherenkov light is 41 % of the arrivals of `sbnd-g4ref-examples`' muon (notebook 00's and the README's)
  and 45 % of its electron's. The full-yield events of the `events` checks and notebook 02 run with the detector's
  own parameters instead (`runs.config("sbnd")`). The g4ref run's
  photoelectrons are 1 / 0.0392 = 25.5 times below sbndcode's digitised ones, whose efficiencies are divided by
  SBND's ScintPreScale 0.0392: it is for comparing photon hits with g4ref.

## Overlapping siblings

SBND's and MicroBooNE's GDML place overlapping siblings (MicroBooNE's wire planes overlap volTPCActive). lumen gives
each shared region one owner (`lumen.geometry.ownership`); Geant4 on the original GDML navigates the overlap its own
way. `lumen.compare.ownership.export(det, path)` writes the overlap-free GDML that says lumen's ownership in Geant4's
terms, so a Geant4 reference runs the geometry lumen simulates. The charge and geometry comparisons gate against
Geant4 on that export (the g4ref products whose producer has an `export`) and report Geant4 on the original GDML beside it; on
MicroBooNE Geant4 on the export sees 0.792 of the light Geant4 on the original sees, on SBND 0.9994 ± 0.0007.

## Validation summary (0.2.4)

Every gated row of the 0.2.4 checks (charge, Geant4 events, geometry and gradients; lumen 0.2.4, lumen-sim 0.2.4)
passes, 260 of 260 (MicroBooNE and ICARUS on the GDML each one's simulation loads): the numbers are in
[validation-report.md](validation-report.md).

## Comparisons

The README shows a comparison end to end; lumen's [CLI page](https://github.com/OmarAlterkait/lumen/blob/v0.2.4/docs/reference/cli.md)
lists every check (`python -m lumen.compare ... --package lumen_tpc`), and [refs/README.md](../refs/README.md) what each
reference runs and how to build it.
