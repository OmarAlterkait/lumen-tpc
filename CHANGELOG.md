# Changelog

Changes a user of lumen-tpc can see, newest first. Each entry says what changed, what an old call or file does now,
and what to do. Every change marked **Breaking** removes public API or needs a new lumen; they are why this release
may be numbered 0.3.0 rather than 0.2.5.

## Unreleased

### Removed

- **Breaking: nothing is downloaded.** `g4ref-events-tpc-933e631d` (SBND's muon and electron from Geant4, fetched from
  a release) is gone from the manifest. `references.product("g4ref-events-tpc-933e631d", ...)` now raises; build
  `sbnd-g4ref-examples` instead (below), which gives the same events. The one product left, `larsoft-sbnd-v10_26_00`,
  is user-supplied and has no url, as before.

### Changed

- **Breaking: needs the lumen release that removes downloads.** The package's inputs are `inputs.package(GDML_DIR)`
  (lumen's new signature); lumen 0.2.4 refuses that call, and the new lumen refuses lumen-tpc 0.2.4's manifest.
  Install the two releases together.
- **Notebook 02 compares Geant4's full-yield events with lumen on the detector's own parameters.** It builds rows 0
  and 100 of `sbnd-g4ref-events-export` in lumen-sim. These carry argon's full 24,000 photons per MeV, so lumen runs
  as converted (`runs.config("sbnd")`), as the gated `sbnd_scint` check does. Its "Two ways to run (physical / g4ref)"
  section is gone: run with `runs.config("sbnd", "g4ref")` on these events, lumen predicts 0.0699 of Geant4's hits
  (only the scintillation is scaled by 0.03). The muon takes Geant4 766 s on one core. Elsewhere the notebook prints
  the build commands and skips those sections.
- **Notebook 00 and the README's quick start run without Geant4.** By default they simulate an approximation in the
  lumen image: a straight muon track (a scintillation and a Cherenkov segment) and a 30 MeV point of scintillation.
  Set `GEANT4_EVENTS = True` at the top of notebook 00 to use Geant4's events instead; the README's "The same muon
  from Geant4" does the same. Both need the events built once in lumen-sim (`python -m lumen.compare reference build
  sbnd-g4ref-examples --package lumen_tpc`); without them notebook 00 prints that command and stops.

### Added

- **Recipe `sbnd-g4ref-examples`:** the two events lumen-tpc 0.2.0 downloaded (a mu- of 800 MeV and an e- of 30 MeV),
  rebuilt in lumen-sim on SBND's original GDML with its prescaled 720 photons per MeV and Geant4's own photon count and
  fast/slow split (g4ref `--geant4-stock`). Every step and hit is identical to the old files. Compare them with lumen
  run as Geant4 ran, `runs.config("sbnd", "g4ref")`. Notebook 00's switch and the README's Geant4 block read it; it
  gates nothing.
