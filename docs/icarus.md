# ICARUS

ICARUS's inputs are public and ship in the package (`src/lumen_tpc/gdml/`): ICARUS's GDML, and its optics and PMT
efficiency transcribed from SBNSoftware/icarusalg and icaruscode v10_31_00_02 and LArSoft/larsim at pinned commits,
every number with its file and line. `gdml/SOURCES.json` gives each file's source, sha256 and rebuild
(`python tools/icarus_inputs.py DIR` writes all three), and why this GDML. The recipe checks each file's sha256 and
refuses another file, by name:

```python
import lumen
det = lumen.load(lumen.convert("lumen_tpc:icarus", out="icarus.lumen", overwrite=True))
```

The recipe (`lumen_tpc.icarus`) is LArSoft's legacy optical loader read from those inputs: LAr with LArSoft's tables
and its scintillation at the physical yield (the optics input's `lar` record, ICARUS's fcl overrides of
standard_properties in the form `lumen_tpc.larsoft_scintillation` reads for every LArSoft experiment), a reflector
skin on every volume of each material the optics input lists, every other material opaque, the `volOpDetSensitive`
shells counted on entry and read by `lumen:sensor` with the PMT input. The detector volume is `volDetEnclosure`, the
common mother of both cryostats (360 PMTs).

## What ICARUS has, and what it does not

ICARUS's public sources give less than SBND's, and the detector file says only what they give:

- **Photoelectrons only.** ICARUS's PMT value set is one flat efficiency (readout `pe`): `lumen.readout.pe`,
  `pe_error` and `poisson_nll` work, and `light.mean_arrival_time` gives the mean arrival time. There are no hits,
  waveforms or time histograms: `pe_density`, `expected_hits`, `expected_waveform` and `sample` refuse, naming
  readout `pe`.
- **No channel numbers.** ICARUS's GDML has no copy numbers, so `det.sensor_table().columns` is empty: the sensors
  are in lumen's placement order (their positions are `det.sensor_table().position`), not ICARUS's OpDet channels. A
  per-PMT comparison with ICARUS's output needs a map, by position. Notebook 01's last cell reads SBND's `type`
  column, which ICARUS does not have.
- **The efficiency is an empirical tune.** The value set's 0.073 is ICARUS's ScintPreScale ("test value, empiric",
  `opticalproperties_icarus.fcl:76`), which its PMT simulation applies per photon (`pmtsimulation_icarus.fcl:392`,
  `PMTsimulationAlg.cxx:95`). It is tuned to ICARUS's own light simulation, applied at every wavelength (to Cherenkov
  light too), and without the run-2 distance survival factors (the set's `provenance.choices`). The set is a recipe
  input checked by its sha256, not a `lumen_tpc:` value set: load it by path,
  `lumen.sensors.load_model(lumen_tpc.GDML_DIR / "icarus_pmt.json")`.
- **The reflectors are SBND's old tables.** ICARUS's fcl says its reflectivities are "stolen from SBND (sbndcode
  v09_00_00)" and ignored by its fast optical simulation; LArSoft's legacy loader, which the recipe follows, gives a
  skin only to the materials it names (steel and aluminium). The aluminium skin has no effect: its derivative is
  exactly 0 at every PMT (section 5).
- **Absorption** is LArSoft's table, 8000 cm up to 8 eV and 2000 cm from 9 eV (SBND's GDML gives 2000 cm at every
  energy). Every particle scintillates with LArSoft's muon yield and fast share, as on SBND
  ([detectors.md](detectors.md)).

## The two run modes

- **physical** (the default, how the detector is converted and run): Cherenkov light on, LAr's full physical
  scintillation yield, no prescale.
- **larsoft** (a comparison with ICARUS's own LArSoft/Geant4 output only): the settings of ICARUS's LArSoft run, held
  in the optics input's `runs` record (with their sources), applied to the run, never to the detector file:

```python
from lumen_tpc import runs
run = runs.config("icarus", "larsoft")
params = run.params(det.params())          # the run's values; emit only the lights in run.lights
```

## Using ICARUS, step by step

This is for someone who wants to simulate, differentiate or calibrate ICARUS's light with lumen. The notebooks
(`notebooks/`, SBND as the running example) are the tutorial; each step below says what differs, and the section
above what ICARUS does not have.

### 1. The three inputs

The package ships the three files in `lumen_tpc.GDML_DIR` (the GDML xz-compressed), under the names
`lumen_tpc.icarus.INPUTS` gives; `python tools/icarus_inputs.py DIR` writes them again from their sources:

| Input | File | What it is |
|---|---|---|
| `gdml` | `INPUTS["gdml"]["file"]` | ICARUS's GDML, from SBNSoftware's icarusalg geometry, as published (not repaired) |
| `optics` | `INPUTS["optics"]["file"]` | the transcription of ICARUS's optical fcl (the JSON form below) |
| `pmt` | `INPUTS["pmt"]["file"]` | the PMT value set (`lumen-sensor-values/1`, lumen's [value sets](https://github.com/OmarAlterkait/lumen/blob/v0.2.4/docs/reference/value-sets.md)) |

`INPUTS[name]["source"]` says where each file comes from, and the recipe checks each one's sha256.

The optics input is one JSON object, which the recipe and `lumen_tpc.runs` read:

- `lar`: ICARUS's overrides of lardataalg's standard_properties, `{"overrides": {entry: {"value": ..., "source":
  ...}}}`, the record form of every LArSoft experiment (`src/lumen_tpc/data/larsoft_optics_public.json`, `lar.sbnd`,
  is one; `lumen_tpc.larsoft_scintillation` reads it);
- `surfaces`: `energies_eV` (the photon energies of the tables), `reflectivity` (`{material: [REFLECTIVITY at each
  energy]}`: every volume of that material gets a reflector skin), and the surface's `type`, `model`, `finish` and
  `polish`, as Geant4 names them;
- `provenance`: `reflective_surfaces` and `surface`, the sources the detector file records for those tables and for
  the surface;
- `runs`: `{run name: {"lights": [...], "scale": {key: factor}, "values": {key: value}, "source": "..."}}`, the
  reference runs (`lumen_tpc.runs.Run.of`); `larsoft` is ICARUS's LArSoft run.

### 2. Convert once

```python
import lumen

path = lumen.convert("lumen_tpc:icarus", out="/path/to/work/icarus.lumen", overwrite=True)
det = lumen.load(path)
print(det)
for line in det.file.report:   # every decision, and the placement check's verdict
    print("-", line)
```

As for SBND (notebook 01), the conversion applies lumen's import rules and the recipe's decisions, checks the
structure and runs the placement check; where the GDML's volumes overlap, the report names the owner lumen gives each
shared region. ICARUS is large (two cryostats), so its conversion and its first compile take longer than SBND's. The
sensors, in the order every result uses, are `det.sensor_table()` (positions only: no channel column).

### 3. Simulate light

Any of lumen's [sources](https://github.com/OmarAlterkait/lumen/blob/v0.2.4/docs/howto/sources.md) runs on ICARUS. Use
positions in m in the GDML's frame, inside the argon:

```python
src = lumen.sources.Point(position=(x, y, z), lam=128.0, n_photons=1e6)   # argon's scintillation light
light = lumen.simulate(det, src, samples=2**18, seed=0)
pe = lumen.readout.pe(light, det.params())                             # expected photoelectrons per PMT
```

For a particle, give its charged steps (from your own Geant4 or LArSoft run) as `ScintillationSteps.of(det.params(),
"LAr", start=, end=, t_start=, t_end=, edep=)` and `CherenkovSteps("LAr", ...)`, or as an event file that
`lumen.compare.event.read` reads, then `event.simulate(det, ev, samples=2**18, seed=0)` (notebook 00).
`lumen.tools.plot.event(det, pe, light.mean_arrival_time)` draws the event display.

### 4. Physical, or as ICARUS's LArSoft ran

The detector file is physical: LAr's full scintillation yield and Cherenkov light. To compare with ICARUS's own
LArSoft/Geant4 output, run with its settings (the run modes above) and emit only `run.lights`:

```python
run = runs.config("icarus", "larsoft")
res = event.compare(det, ev, run.params(det.params()), lights=run.lights, samples=2**18, seed=0)
```

`event.compare` needs the event's Geant4 hits as well as its steps (notebook 02). This package's reference manifest
validates ICARUS as it does the other detectors, against Geant4 on its overlap-free export (`icarus-g4ref-export`, 128
nm point sources in `sources/icarus.cfg`): the charge check (`python -m lumen.compare charge icarus --package
lumen_tpc`), with its timing, and the geometry, gradient and MC-gate checks. A comparison with ICARUS's own LArSoft
output is yours to make and keep.

### 5. Derivatives and calibration

Every optical number of the detector file is a parameter (`det.params()`; `p.explain(key)` says where its value came
from). Notebooks 03 and 04 show derivatives of a run by each parameter, checked against finite differences, and a
calibration of LAr's optics by gradient steps and by Fisher scoring. On ICARUS, load `icarus.lumen` in place of
`sbnd.lumen`, put the flash in ICARUS's argon (the first source of `sources/icarus.cfg` below) and fit parameters that
one flash can tell apart. ICARUS's reflector keys are `surfaces/reflector:STEEL_STAINLESS_Fe7Cr2Ni/REFLECTIVITY` and
`surfaces/reflector:ALUMINUM_Al/REFLECTIVITY` (SBND's `surfaces/Surface_vm2000/REFLECTIVITY` has no ICARUS
counterpart). Measured with lumen 0.2.4 at that flash (1e8 photons at 128 nm, 2^20 samples; the Cramér-Rao bound
per factor, notebook 03):

| Parameters | Bound per factor | Correlation |
|---|---|---|
| RAYLEIGH, ABSLENGTH, steel reflector | 0.94 %, 14.8 %, 42 % | ABSLENGTH with the steel reflector -0.996 |
| the same, from the five sources of `icarus.cfg` | 0.43 %, 3.0 %, 7.2 % | -0.973 |
| RAYLEIGH, ABSLENGTH | 0.87 %, 1.27 % | -0.15 |
| RAYLEIGH, steel reflector | 0.88 %, 3.6 % | -0.18 |

Absorption and the steel reflector both take light away on its way to the PMTs, in nearly the same proportions at
every PMT, so one flash, or five, cannot tell them apart: fit RAYLEIGH with one of them and keep the other fixed. The
aluminium reflector has no effect: its derivative is exactly 0 at every PMT (no photon that reaches a PMT has met
it), so leave it out. A closure fit of RAYLEIGH and ABSLENGTH as notebook 04 makes it (`tools.fit`, data from
truth (0.9, 1.1), started at 1) gave 0.907 ± 0.012 and 1.093 ± 0.022 in 10 Fisher steps:

```python
RAY, ABS = "materials/LAr/RAYLEIGH", "materials/LAr/ABSLENGTH"
flash = lumen.sources.Point((-2.844, -0.234, -4.475), n_photons=1e8, lam=128.0)   # sources/icarus.cfg, the first
space = tools.Space(p0, factors=[RAY, ABS])
```

Notebook 00 and section 1 of notebook 02 use SBND's Geant4 events: give ICARUS your own. The family's gradient check
(`python -m lumen.compare gradients`) runs the entries of this package's reference manifest, ICARUS's among them.

### 6. Another version of the inputs

The recipe accepts only the files whose sha256 `INPUTS` holds; a newer GDML or optics fcl is refused, by name, rather
than read silently. To use another version, write its three files (`tools/icarus_inputs.py` with new sources), put them
in `src/lumen_tpc/gdml/` and change `INPUTS` (file, sha256 and source) and `gdml/SOURCES.json` with them. If the new
GDML renames the sensors' volume or the detector volume, `SENSOR_LV` and `DETECTOR_VOLUME` in `lumen_tpc.icarus`
change with it.
