"""The shipped inputs are their sources' (sha256, rebuild); DUNE's value sets load with provenance, FD2 converts and
loads; ICARUS's recipe refuses other inputs, which come from pinned public sources; the run settings (physical, a
reference's) apply to a run only."""

import lzma
import re
import warnings
from pathlib import Path

import numpy as np
import pytest

import lumen
from lumen import inputs, sensors, testing
from lumen_tpc import DETECTORS, GDML_DIR, icarus, runs
from lumen_tpc.larsoft_scintillation import lar_scintillation

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "src" / "lumen_tpc"
DUNE = ("dune_fd1", "dune_fd1_1x2x6", "dune_fd2", "dune_ndlar")
DUNE_SETS = ("dune_fd1_xarapuca", "dune_fd2_xarapuca", "dune_ndlar_arclight")


@pytest.mark.parametrize("name", sorted(inputs.shipped(GDML_DIR)))
def test_every_shipped_input_is_its_source_s_with_a_rebuild(name):
    """Each input in gdml/ (DUNE's, SBND's, MicroBooNE's, ICARUS's) is the published file (a GDML xz-compressed) at
    its sha256 and size, with its source and the command that writes it again."""
    import hashlib

    src = inputs.shipped(GDML_DIR)[name]
    path = GDML_DIR / (name + ".xz" if name.endswith(".gdml") else name)
    data = lzma.decompress(path.read_bytes()) if path.suffix == ".xz" else path.read_bytes()
    assert len(data) == src["bytes"] and hashlib.sha256(data).hexdigest() == src["sha256"]
    assert src["rebuild"] and src["why"]
    if "commit" in src:  # a file as published: its repository, commit and path
        assert src["url"] == f"https://raw.githubusercontent.com/{src['repo'].removeprefix('https://github.com/')}/" \
                             f"{src['commit']}/{src['path']}"  # fmt: skip
    else:  # lumen's transcription (ICARUS's optics and PMTs): tools/icarus_inputs.py from pinned public sources
        assert "tools/icarus_inputs.py" in src["rebuild"]


def test_every_detector_reads_only_shipped_inputs():
    for name, entry in DETECTORS.items():
        for p in (entry.gdml, *entry.inputs.values()):
            assert p.parent == GDML_DIR and p.exists(), (name, p)


@pytest.mark.parametrize("name", DUNE_SETS)
def test_dune_value_sets_load_each_number_sourced(name):
    """Each DUNE set loads with its provenance, and each of its numbers is transcribed or a stated choice
    (lumen.testing.check_value_set)."""
    testing.check_value_set(f"lumen_tpc:{name}")
    d = sensors.read_values(f"lumen_tpc:{name}")
    p = d["provenance"]
    assert p["source"] and "not published" in p["warning"]
    if "xarapuca" in name:  # DUNE's simulation's efficiency, flat, transcribed from duneopdet with its lines
        assert p["status"] == "transcribed" and d["qe"] == {"band_edges_nm": [], "values": [0.03]}
        assert "opticaldetectorservices_dune.fcl:47" in p["fields"]["qe"] and "arXiv" not in p["fields"]["qe"]
    else:
        assert p["status"] == "unverified"
    assert d["tts"] is None and d["charge"] is None  # no public number: left out
    assert abs(sum(d["delay"]["pdf"]) - 1.0) < 1e-9 and d["delay"]["edges_ns"][-1] == 12000.0  # the full table


def test_xarapuca_delay_is_the_papers_two_decays():
    """The X-ARAPUCA sets' delay is the pTP and EJ-286 decays of arXiv:2406.07514 convolved, nothing else (the box
    transport time is not published): its mean is the two decay times' sum, to the table's binning."""
    for name in ("dune_fd1_xarapuca", "dune_fd2_xarapuca"):
        d = sensors.read_values(f"lumen_tpc:{name}")
        edges, pdf = np.asarray(d["delay"]["edges_ns"]), np.asarray(d["delay"]["pdf"])
        mean = float(np.sum(pdf * 0.5 * (edges[:-1] + edges[1:])))
        assert abs(mean - (1.14 + 1.2)) < 0.02, (name, mean)
        assert (
            "arXiv:2406.07514" in d["provenance"]["fields"]["delay"]
            and "box transport time" in d["provenance"]["warning"]
        )


def test_lar_scintillation_is_larsofts_physical_light():
    """Each experiment's light in Geant4 11 keys, by one rule: ScintYield and ScintYieldRatio, or the muon's when its
    fcl sets ScintByParticleType (all four: DUNE, SBND, MicroBooNE's Geant4 jobs, and ICARUS by its input's record)."""
    by_type = {"overrides": {"by_particle_type": {"value": True, "source": "an input's record"}}}
    for name, record, y, fast in (("microboone", None, 40000.0, 0.23), ("dune", None, 24000.0, 0.23),
                                  ("icarus", by_type, 24000.0, 0.23), ("sbnd", None, 24000.0, 0.23)):  # fmt: skip
        s = lar_scintillation(name, record)
        assert set(s) == {"SCINTILLATIONYIELD", "SCINTILLATIONCOMPONENT1", "SCINTILLATIONCOMPONENT2",
                          "SCINTILLATIONTIMECONSTANT1", "SCINTILLATIONTIMECONSTANT2", "SCINTILLATIONYIELD1",
                          "SCINTILLATIONYIELD2"}  # fmt: skip
        assert float(s["SCINTILLATIONYIELD"].value) == y  # the muon's ScintYield, no ScintPreScale
        assert float(s["SCINTILLATIONYIELD1"].value) == fast and float(s["SCINTILLATIONYIELD2"].value) == 1.0 - fast
        assert float(s["SCINTILLATIONTIMECONSTANT1"].value) == 6.0
        assert float(s["SCINTILLATIONTIMECONSTANT2"].value) == (1300.0 if name == "sbnd" else 1590.0)
        assert np.array_equal(s["SCINTILLATIONCOMPONENT1"].value, s["SCINTILLATIONCOMPONENT2"].value)


def test_every_larsoft_experiment_has_its_fcl_record():
    """One record per LArSoft experiment in the tables (its fcl over standard_properties, each value with its line)."""
    from lumen_tpc import larsoft_optics

    lar = larsoft_optics.data()["lar"]
    assert set(lar) == {larsoft_optics.STANDARD, "dune", "microboone", "sbnd"}
    for name in ("dune", "microboone", "sbnd"):
        assert lar[name]["table"] and all(":" in o["source"] for o in lar[name]["overrides"].values())
    # MicroBooNE's record is its Geant4 jobs' (standard_g4_uboone.fcl: @table::microboone_g4_services)
    assert lar["microboone"]["table"] == "microboone_g4_services.LArPropertiesService"
    assert lar["microboone"]["source"].endswith("ubevt/Utilities/services_microboone_simulation.fcl")
    with pytest.raises(ValueError, match="no LArSoft experiment"):
        lar_scintillation("nonexistent")


@pytest.mark.slow  # a full far-detector conversion
def test_dune_fd2_converts_and_loads(tmp_path):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        det = lumen.load(lumen.convert("lumen_tpc:dune_fd2", out=tmp_path / "fd2.lumen", data=tmp_path))
    assert len(det.sensor_table().name) == 672
    assert float(np.asarray(det.params()["materials/LAr/SCINTILLATIONYIELD"])) == 24000.0


# ------------------------------------------------------------------------------------------------------------ ICARUS
def test_icarus_inputs_are_the_ones_its_recipe_expects():
    """The shipped ICARUS inputs are the files icarus.INPUTS names (sha256), which the recipe checks again."""
    shipped = inputs.shipped(GDML_DIR)
    for name, i in icarus.INPUTS.items():
        assert shipped[i["file"]]["sha256"] == i["sha256"], name


def test_icarus_is_the_geometry_its_geant4_stage_loads(tmp_path):
    """ICARUS's GDML input is the file its Geant4 stage loads (icarusalg geometry_icarus.fcl's icarus_geometry_template,
    which larg4_icarus.fcl's services reach): icarus_refactored_nounderscore_20230918.gdml, with its 360 PMTs."""
    import lumen

    src = inputs.shipped(GDML_DIR)[icarus.INPUTS["gdml"]["file"]]
    assert src["repo"] == "https://github.com/SBNSoftware/icarusalg"
    assert src["path"] == "icarusalg/Geometry/gdml/icarus_refactored_nounderscore_20230918.gdml"
    assert "geometry_icarus.fcl:92-95" in src["why"] and "larg4_icarus.fcl:7" in src["why"]
    det = lumen.load(lumen.convert("lumen_tpc:icarus", out=tmp_path / "icarus.lumen"))
    assert len(det.sensor_table().name) == 360


def test_icarus_recipe_refuses_another_file(tmp_path):
    for i in icarus.INPUTS.values():
        (tmp_path / i["file"]).write_text("not ICARUS's\n")
    with pytest.raises(inputs.InputError, match=r"gdml: .* has sha256 [0-9a-f]{64}, not the expected"):
        icarus.ICARUS(tmp_path / icarus.INPUTS["gdml"]["file"], {})


def test_icarus_inputs_come_from_pinned_public_sources():
    """tools/icarus_inputs.py writes ICARUS's inputs from public GitHub repositories at full commit hashes, nothing
    read from anywhere else; the run module names ICARUS only to say which input holds its runs."""
    tool = (ROOT / "tools" / "icarus_inputs.py").read_text()
    repos = re.findall(r'^\w+ = \("([\w-]+/[\w-]+)", (?:"[\w.]+"|None), "([0-9a-f]+)"\)$', tool, re.M)
    assert {r for r, _ in repos} == {"SBNSoftware/icarusalg", "SBNSoftware/icaruscode", "LArSoft/larsim"}
    assert all(len(c) == 40 for _, c in repos)
    urls = re.findall(r'https?://[^\s"\'{}]+', tool)
    assert all(u.startswith(("https://raw.githubusercontent.com/", "https://github.com/")) for u in urls), urls
    lines = [ln for ln in (PKG / "runs.py").read_text().splitlines() if "icarus" in ln.lower()]
    assert len(lines) == 1 and lines[0].startswith('RUNS_INPUT = {"icarus": "optics"}')


# -------------------------------------------------------------------------------------------------------------- runs
class _Params(dict):
    def scale(self, key, factor):
        return _Params({**self, key: self[key] * factor})


def test_physical_run_is_the_default_and_changes_nothing():
    run = runs.config("dune_fd1")
    p = _Params({"materials/LAr/SCINTILLATIONYIELD": 24000.0})
    assert run.lights == ("scintillation", "cherenkov") and run.params(p) == p


def test_dune_larsoft_run_takes_its_fcl_settings():
    run = runs.config("dune_fd2", "larsoft")
    assert run.lights == ("scintillation",)  # EnableCerenkovLight false
    p = run.params(_Params({"materials/LAr/SCINTILLATIONYIELD": 24000.0}))
    assert p["materials/LAr/SCINTILLATIONYIELD"] == pytest.approx(1200.0)  # ScintPreScale 0.05
    assert "larproperties_dune.fcl" in run.source


def test_reference_runs_are_named_and_refused_otherwise():
    """A run a detector's records do not name is refused; ICARUS's are in its shipped optics input, read without
    being given its path."""
    with pytest.raises(ValueError, match="no run 'larsoft'"):
        runs.config("dune_ndlar", "larsoft")
    run = runs.config("icarus", "larsoft")
    key = "materials/LAr/SCINTILLATIONYIELD"
    assert run.params(_Params({key: 1000.0}))[key] == pytest.approx(73.0)  # ScintPreScale 0.073
    assert run.lights == ("scintillation",) and "opticalproperties_icarus.fcl" in run.source
    with pytest.raises(ValueError, match="lights"):
        runs.Run("x", ("muons",))


ICARUS_TOY = """<?xml version="1.0" encoding="UTF-8" ?>
<gdml>
<materials>
  <element name="Ar" formula="Ar" Z="18"> <atom value="39.95"/> </element>
  <material name="LAr" state="liquid"> <D value="1.39"/> <fraction n="1.0" ref="Ar"/> </material>
  <material name="Air" state="gas"> <D value="0.0012"/> <fraction n="1.0" ref="Ar"/> </material>
  <material name="STEEL_STAINLESS_Fe7Cr2Ni" state="solid"> <D value="7.9"/> <fraction n="1.0" ref="Ar"/> </material>
  <material name="ALUMINUM_Al" state="solid"> <D value="2.7"/> <fraction n="1.0" ref="Ar"/> </material>
</materials>
<solids>
  <box name="World" x="10" y="10" z="10" lunit="m"/>
  <box name="Cryo" x="2" y="2" z="2" lunit="m"/>
  <box name="Plate" x="0.1" y="1" z="1" lunit="m"/>
</solids>
<structure>
  <volume name="volCathode"> <materialref ref="STEEL_STAINLESS_Fe7Cr2Ni"/> <solidref ref="Plate"/> </volume>
  <volume name="volWarmSteel"> <materialref ref="STEEL_STAINLESS_Fe7Cr2Ni"/> <solidref ref="Plate"/> </volume>
  <volume name="volShield"> <materialref ref="ALUMINUM_Al"/> <solidref ref="Plate"/> </volume>
  <volume name="volCryostat"> <materialref ref="LAr"/> <solidref ref="Cryo"/>
    <physvol name="cathode"> <volumeref ref="volCathode"/> </physvol>
  </volume>
  <volume name="volDetEnclosure"> <materialref ref="Air"/> <solidref ref="World"/>
    <physvol name="cryo"> <volumeref ref="volCryostat"/> </physvol>
    <physvol name="warm"> <volumeref ref="volWarmSteel"/> <position name="pw" unit="m" x="3" y="0" z="0"/> </physvol>
    <physvol name="shield"> <volumeref ref="volShield"/> <position name="ps" unit="m" x="-3" y="0" z="0"/> </physvol>
  </volume>
</structure>
<setup name="Default" version="1.0"> <world ref="volDetEnclosure"/> </setup>
</gdml>
"""


def test_icarus_reflector_skins_only_volumes_a_photon_reaches(tmp_path):
    """Only LAr carries light (RINDEX), so a reflector skin acts only on a volume whose mother or a daughter is LAr:
    the steel cathode in the LAr gets one; steel and aluminium in the Air outside get none, and a material with no
    reachable volume (ICARUS's aluminium: its shield and CRT modules) gives no surface and no parameter."""
    from lumen.gdml import importer

    path = tmp_path / "icarus_toy.gdml"
    path.write_text(ICARUS_TOY)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        df = importer.read_gdml(path)
    out = icarus.icarus_optics(df, {"optics": DETECTORS["icarus"].inputs["optics"]})
    assert sorted(s.volume for s in out.skins) == ["volCathode"]
    assert "reflector:STEEL_STAINLESS_Fe7Cr2Ni" in out.surfaces and "reflector:ALUMINUM_Al" not in out.surfaces
    assert "no photon reaches" in out.report[-1]
