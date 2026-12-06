# ICARUS

ICARUS's inputs are public and ship in the package (`src/lumen_tpc/gdml/`): ICARUS's GDML, and its optics and PMT
efficiency transcribed from SBNSoftware/icarusalg and icaruscode v10_31_00_02 and LArSoft/larsim at pinned commits,
every number with its file and line. `gdml/SOURCES.json` gives each file's source, sha256 and rebuild (`python
tools/icarus_inputs.py DIR` writes all three), and why this GDML. The recipe checks each file's sha256 and refuses
another file, by name. The GDML is `icarus_refactored_nounderscore_20230918.gdml`, the one ICARUS's Geant4 stage loads
at v10_31_00_02 (`larg4_icarus.fcl`'s services reach icarusalg's `geometry_icarus.fcl:92-95`,
`icarus_geometry_template`; the chain, file by file, is in `SOURCES.json`). lumen-tpc before 0.2.4 shipped
`icarus_complete_20220518_overburden.gdml`, which v10_31_00_02 names only in detsim, OpReco driver and archived
LegacyLArG4 fcls. The two files place every volume they share alike; the 2023 one renames the CRT and building volumes
and places the CRT strips from 11 logical volumes in place of 6,220. On the 2023 file lumen's light at
`sources/icarus.cfg` is the same, bit for bit, and so are the bounds and closure fits of section 5:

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
  skin to every volume of the materials its code names (`MaterialPropertyLoader.cxx`: Copper, G10, vm2000,
  ALUMINUM_Al, STEEL_STAINLESS_Fe7Cr2Ni), not of every material the fcl lists: the fcl's ALUMINUM_PMT (the PMTs'
  passive part, volNotOpDetSensitive) and ALUMINUM_CRYO (the cryostat's shell, volAlumShell) get none, and are black
  in ICARUS's simulation and here. The recipe skins only the volumes a photon
  can reach (`lumen_tpc.icarus`): light travels only in the LAr, whose cryostats border Air, so ICARUS's aluminium
  (the thermal shield and the CRT modules, all outside the cryostats) has no surface and no parameter. The steel
  reflector is `surfaces/reflector:STEEL_STAINLESS_Fe7Cr2Ni/REFLECTIVITY` (and its `polish`).
- **Absorption** is LArSoft's table, 8000 cm up to 8 eV and 2000 cm from 9 eV (SBND's GDML gives 2000 cm at every
  energy). Every particle scintillates with one yield and the muon's fast share, as on SBND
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

The larsoft run's photoelectrons are 0.073 times ICARUS's digitised ones (1 / 13.7): ICARUS's PMT simulation divides
its QE by the ScintPreScale (`PMTsimulationAlg.cxx:95`), and with both 0.073 its efficiency per tracked photon is 1
(before the run-2 distance survival factors). The run is for comparing photon hits, as SBND's g4ref run is ([detectors.md](detectors.md)).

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
`sbnd.lumen`, put the flashes in ICARUS's argon (the sources of `sources/icarus.cfg`) and fit RAYLEIGH, ABSLENGTH and
the steel reflector, `surfaces/reflector:STEEL_STAINLESS_Fe7Cr2Ni/REFLECTIVITY` (SBND's
`surfaces/Surface_vm2000/REFLECTIVITY` has no ICARUS counterpart).

Absorption and the steel reflector both take light away on its way to the PMTs, in nearly the same proportions at
every PMT, so their estimates are strongly correlated; a correlation is not a degeneracy, and enough light from
enough positions fixes both. Measured with lumen 0.2.4 (128 nm flashes, 2^20 samples per flash; the Cramér-Rao bound
of each factor, `space.sigma(np.linalg.inv(tools.fisher(model, space, space.vector())))` with the model and space
below, as notebook 03 prints it):

| Flashes (`icarus.cfg` sources) | Photons per flash | RAYLEIGH | ABSLENGTH | steel reflector | Correlation ABSLENGTH-steel |
|---|---|---|---|---|---|
| 1 (the first) | 1e8 | 0.94 % | 14.8 % | 14.4 % | -0.996 |
| 1 | 1e10 | 0.094 % | 1.5 % | 1.4 % | -0.996 |
| 2 (the first two) | 1e8 | 0.66 % | 10.1 % | 9.9 % | -0.996 |
| 5 (all) | 1e8 | 0.43 % | 3.0 % | 2.4 % | -0.973 |
| 5 | 1e9 | 0.14 % | 0.96 % | 0.77 % | -0.973 |
| 5 | 1e10 | 0.043 % | 0.30 % | 0.24 % | -0.973 |

The bounds fall as one over the square root of the photons, at the same correlations; more positions lower the
correlation and the bounds. The steel factor enters the vector in logit (its table's largest value, 0.66, puts its
range at [0, 1.52]): the vector's own standard deviation is 2.9 times its factor's at 1, so read the bound in the
factor's units, as `space.sigma` gives it. A fit from the first flash alone (2^19 samples) left one direction
undetermined at the model's Monte Carlo noise, every key's `sigma` infinite and the fit not converged: fit with the
five flashes. A closure fit of all three with the five flashes at 1e8 photons each (data from truth
(0.9, 1.1, 0.9) on other seeds, `tools.fit` from all factors 1, 20 steps at most) converged in 5 to 7 Fisher steps on
each of 5 toys: RAYLEIGH ± 0.0061, ABSLENGTH ± 0.057 to 0.068, steel ± 0.040, pulls between -1.4 and 1.2. The
fit's error includes the model's own Monte Carlo noise, which does not fall with the photons: at 1e9 photons per
flash and 2^21 samples it was 0.0038 on RAYLEIGH, against a bound of 0.0012, and the five toys, sharing the model's
seeds, shared one offset (RAYLEIGH's pulls -2.3 to -0.6). Raise `samples` with the photons.

```python
RAY, ABS = "materials/LAr/RAYLEIGH", "materials/LAr/ABSLENGTH"
STEEL = "surfaces/reflector:STEEL_STAINLESS_Fe7Cr2Ni/REFLECTIVITY"
cfg = Path(lumen_tpc.__file__).parent / "sources" / "icarus.cfg"
flashes = [lumen.sources.Point(tuple(float(v) / 1000 for v in line.split()[:3]), n_photons=1e8, lam=128.0)
           for line in cfg.read_text().splitlines() if line.strip() and not line.startswith("#")]


def model(p, seed):
    return jnp.concatenate([lumen.readout.pe(lumen.simulate(det, f, p, samples=2**20, seed=seed, reference=p0), p)
                            for f in flashes])


space = tools.Space(p0, factors=[RAY, ABS, STEEL])
```

Notebook 00 and section 1 of notebook 02 use SBND's Geant4 events: give ICARUS your own. The family's gradient check
(`python -m lumen.compare gradients`) runs the entries of this package's reference manifest, ICARUS's among them.

### 6. Another version of the inputs

The recipe accepts only the files whose sha256 `INPUTS` holds; a newer GDML or optics fcl is refused, by name, rather
than read silently. To use another version, write its three files (`tools/icarus_inputs.py` with new sources), put them
in `src/lumen_tpc/gdml/` and change `INPUTS` (file, sha256 and source) and `gdml/SOURCES.json` with them. If the new
GDML renames the sensors' volume or the detector volume, `SENSOR_LV` and `DETECTOR_VOLUME` in `lumen_tpc.icarus`
change with it.
