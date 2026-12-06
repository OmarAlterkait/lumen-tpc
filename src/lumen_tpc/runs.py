"""How a detector is run: physically (the default), or as a reference simulation ran it, for a comparison only.

    run = runs.config("dune_fd1")                       # "physical": every light, the detector's values as converted
    run = runs.config("dune_fd1", "larsoft")            # the experiment's LArSoft run, to compare with its output
    params = run.params(det.params())                   # the run's values (the detector file is unchanged)
    if "cherenkov" in run.lights: ...                   # which lights the run's sources emit

A detector file holds the detector's physics: LAr's full physical scintillation yield, Cherenkov light, no prescale.
An experiment's own simulation may run otherwise (LArSoft's ScintPreScale multiplies the yield before Geant4 and is
divided out of its detection efficiency later; a fcl may switch Cherenkov light off). To compare with that output, the
run takes the reference's settings: a factor on named parameter values (``Params.scale``) and the lights its sources
emit; or a value a reference simulation gave a parameter in place of the detector's (``Params.set``). These are run
settings, never a second detector file or an edit of the detector's physics.

A detector's reference runs are ``REFERENCE_RUNS[name]`` (public settings, with their sources), or, for a detector
made from its inputs, the ``"runs"`` record of its input named in ``RUNS_INPUT`` (the shipped file, ``DETECTORS``).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

LIGHTS = ("scintillation", "cherenkov")
PHYSICAL = "physical"


@dataclass(frozen=True)
class Run:
    """A run's settings: the lights its sources emit, a factor per parameter key (``Params.scale``) and a value per
    parameter key (``Params.set``, after the factors)."""  # noqa: D205, D209

    name: str = PHYSICAL
    lights: tuple[str, ...] = LIGHTS
    scale: dict = field(default_factory=dict)
    source: str = ""
    values: dict = field(default_factory=dict)

    def __post_init__(self):
        """Check the lights."""
        if not set(self.lights) <= set(LIGHTS):
            raise ValueError(f"run {self.name!r}: lights {self.lights} are not among {LIGHTS}")

    def params(self, params):
        """Return ``params`` with this run's factors applied (each key's value times its factor), then its values."""
        for key, factor in self.scale.items():
            params = params.scale(key, factor)
        for key, value in self.values.items():
            params = params.set(key, value)
        return params

    @classmethod
    def of(cls, name: str, record: dict) -> Run:
        """Return the run of a record ``{"lights": [...], "scale": {key: factor}, "values": {key: value}, "source":
        "..."}``."""  # noqa: D205, D209
        return cls(name, tuple(record.get("lights", LIGHTS)), dict(record.get("scale", {})), record.get("source", ""),
                   dict(record.get("values", {})))  # fmt: skip


DUNE_LARSOFT = {
    "lights": ["scintillation"],
    "scale": {"materials/LAr/SCINTILLATIONYIELD": 0.05},
    "source": "DUNE/dunecore@1861034bf807a2f556a476615c0a0f212dc43a0e dunecore/Utilities/larproperties_dune.fcl:14 "
    "(dunefd_properties.ScintPreScale: 0.05) and :15 (EnableCerenkovLight: false); dunefdvd_properties = "
    "dunefd_properties",
}
MICROBOONE_LARSOFT = {
    "lights": ["scintillation"],
    "scale": {"materials/LAr/SCINTILLATIONYIELD": 0.0093},
    "source": "uboone/ubevt@14ad3eb1397a6ced617eba36dc5d035a64bd196e ubevt/Utilities/"
    "services_microboone_simulation.fcl:86 (microboone_g4_services ScintPreScale: 0.0093) and :105 "
    "(EnableCerenkovLight: false); uboone/uboonecode@6145f306bc231aa1a947059473b1cb6d1654c64d "
    "fcl/g4/standard_g4_uboone.fcl:16 (@table::microboone_g4_services)",
}
# The settings lumen's Geant4 references (g4ref) ran SBND's GDML with: the notebooks' events and the g4ref products.
# Their LAr scintillation is the GDML's as written, which differs from the detector file's (sbndcode's LArSoft,
# larsoft.sbnd_scintillation) in two values: SCINTILLATIONYIELD 720 /MeV, lardataalg's ScintYield x ScintPreScale (24000
# x 0.03; sbndcode's own fcl sets ScintPreScale 0.0392, so 720 is not SBND's prescale), and YIELDRATIO 0.27 (Geant4 11:
# SCINTILLATIONYIELD1 0.27, SCINTILLATIONYIELD2 0.73) where sbndcode's LArSoft gives the muon's 0.23. Its spectra and
# time constants (6 ns, 1300 ns) are the detector file's. Cherenkov light is on, as g4ref ran: SBND's own full optical
# simulation (sbndcode's g4_full_simulation_sbnd.fcl) reads the same GDML scintillation with Cherenkov light off
# (larg4_services_sbnd.fcl's enableCerenkov: false, which it does not override): emit only the scintillation to compare
# with it
SBND_G4REF = {
    "lights": ["scintillation", "cherenkov"],
    "scale": {"materials/LAr/SCINTILLATIONYIELD": 0.03},
    "values": {"materials/LAr/SCINTILLATIONYIELD1": 0.27, "materials/LAr/SCINTILLATIONYIELD2": 0.73},
    "source": "sbnd_v02_00_full_simulation.gdml (sbndcode 4e41b3d8) l.83 (SY 720/MeV), l.87 (YR 0.27), l.85-86 (FTC "
    "6, STC 1300 ns): the LAr scintillation Geant4 reads (g4ref); its yield is LArSoft/lardataalg@03f5e9a2 "
    "lardataalg/DetectorInfo/larproperties.fcl:29-30 (ScintYield 24000, ScintPreScale 0.03); Cherenkov light on, as "
    "g4ref ran (SBNSoftware/sbndcode@b21d990d sbndcode/LArG4/larg4_services_sbnd.fcl:18 has it off in SBND's own)",
}
# name: {run name: record}; the physical run needs no record
REFERENCE_RUNS: dict = {
    "sbnd": {"g4ref": SBND_G4REF},
    "dune_fd1": {"larsoft": DUNE_LARSOFT},
    "dune_fd1_1x2x6": {"larsoft": DUNE_LARSOFT},
    "dune_fd2": {"larsoft": DUNE_LARSOFT},
    "microboone": {"larsoft": MICROBOONE_LARSOFT},
}
RUNS_INPUT = {"icarus": "optics"}  # name: the input whose "runs" record holds its reference runs (shipped)


def config(name: str, run: str = PHYSICAL) -> Run:
    """Return detector ``name``'s run ``run`` (``PHYSICAL``, or a reference run its records name)."""
    if run == PHYSICAL:
        return Run()
    records = dict(REFERENCE_RUNS.get(name, {}))
    key = RUNS_INPUT.get(name)
    if key is not None:  # its reference runs are in one of its shipped inputs
        from lumen_tpc import DETECTORS

        records.update(json.loads(Path(DETECTORS[name].inputs[key]).read_text()).get("runs", {}))
    if run not in records:
        raise ValueError(f"{name!r}: no run {run!r}; it has {[PHYSICAL, *records]}")
    return Run.of(run, records[run])
