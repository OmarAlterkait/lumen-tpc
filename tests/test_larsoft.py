"""lumen-tpc's recipes, value sets and references: each value set loads with its provenance and holds sbndcode's
numbers; SBND's recipe reads each sensor type and LArSoft's physical yield; each timed group has its readout gate; the
g4ref references gate. (Moved from lumen's unit tests.)"""

from pathlib import Path

import jax.numpy as jnp
import numpy as np
import pytest

from lumen import readout as rd
from lumen import testing
from lumen.compare import references
from lumen.format import schema
from lumen.units import wavelength_of
from lumen_tpc import DETECTORS, REFERENCES, larsoft

SETS = ("sbnd_pmt", "sbnd_pmt_uncoated", "microboone_qe", "sbnd_xarapuca_vuv", "sbnd_xarapuca_vis")


def test_the_sbnd_sets_load_without_warnings_their_notes_in_their_provenance():
    """SBND's four transcribed sets warn nothing at load (they did at every lumen.load); what each leaves out of
    sbndcode stays in its provenance (and docs/detectors.md)."""
    import warnings

    from lumen.sensors import value_sets

    for name in ("sbnd_pmt", "sbnd_pmt_uncoated", "sbnd_xarapuca_vuv", "sbnd_xarapuca_vis"):
        d = value_sets.read_values(f"lumen_tpc:{name}")
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            m = value_sets.model_from_dict(d)  # not the cached load: every load is checked
        # the note says where the set departs from sbndcode; the version it departs from is the set's source
        assert "sbndcode" in m.provenance["warning"] and "sbndcode v10_26_00" in m.provenance["source"]


def _load(name):
    return testing.load_value_set(f"lumen_tpc:{name}")


def _hist(m, n=400, n_sensors=3, gate=(0.0, 120.0), t0=20.0, seed=0):
    """A histogram of a photon list: random sensors, wavelengths in 320-580 nm, crossing points at cathode angles in
    0-80 deg (on the unit sphere about the sensor's axis), times t0."""
    rng = np.random.default_rng(seed)
    a = np.radians(rng.uniform(0.0, 80.0, n))
    ph = dict(sensor=rng.integers(0, n_sensors, n), lam=rng.uniform(320.0, 580.0, n),
              pos=np.stack([np.sin(a), np.zeros(n), np.cos(a)], -1), time=t0 + 0.0 * rng.standard_normal(n),
              weight=rng.uniform(0.5, 1.5, n))  # fmt: skip
    return testing.histograms(m, gate, n_sensors, ph, group="pmt")


@pytest.mark.parametrize("name", ["sbnd_xarapuca_vuv", "sbnd_xarapuca_vis"])
def test_an_sbnd_xarapuca_event_samples_from_light_at_one_instant(name):
    """A flash near an X-ARAPUCA (light at one instant): its table time spread (and the visible bar's TPB delay) are
    split linearly on nodes at a sixteenth of a 1 ns bin, so the expected density is negative only by its rounding and
    ``sample`` draws the event (the cubic split overshot the table's steps, and sample refused both groups)."""
    m = _load(name)
    n, rng = 200000, np.random.default_rng(0)
    lam = 128.0 if name.endswith("vuv") else 450.0  # each box's own light: argon's VUV, the visible re-emission
    ph = dict(sensor=rng.integers(0, 4, n), lam=np.full(n, lam), pos=np.tile([0.0, 0.0, 1.0], (n, 1)),
              time=np.full(n, 50.0), weight=np.ones(n))  # fmt: skip
    h = testing.histograms(m, (-100.0, 1500.0), 4, ph, group="pmt")
    p = {k: np.asarray(v, np.float32) for k, v in m.defaults("pmt", 4).items()}
    ev = rd.sample(h, p, seed=1)
    assert ev.pe.sum() > 0 and len(ev.hits.t) > 0
    assert (h.grid.split, h.grid.dt) == ("linear", 1.0 / 16)


GDML = """<?xml version="1.0" encoding="UTF-8" ?>
<gdml>
<define>
  <constant name="HALF" value="0.5"/>
  <position name="p1" unit="cm" x="1.25" y="0" z="HALF*2"/>
  <rotation name="r1" unit="deg" x="90" y="0" z="0"/>
  <matrix name="RIX0x1" coldim="2" values="2.0*eV 1.33 3.0*eV 1.34 4.5e-06 1.35"/>
  <matrix name="ABS0x2" coldim="2" values="2.0*eV 1000.0 4.5*eV 20*m"/>
  <matrix name="REF" coldim="2" values="2.0*eV 0.9 4.5*eV 0.8"/>
  <matrix name="GV" coldim="2" values="2.0*eV 220 4.5*eV 1e30"/>
</define>
<materials>
  <element name="H" formula="H" Z="1"> <atom value="1.008"/> </element>
  <element name="O" formula="O" Z="8"> <atom value="15.999"/> </element>
  <material name="Water" state="liquid">
    <property name="RINDEX" ref="RIX0x1"/>
    <property name="ABSLENGTH" ref="ABS0x2"/>
    <D value="1.0" unit="g/cm3"/>
    <composite n="2" ref="H"/> <composite n="1" ref="O"/>
  </material>
  <material name="Steel" state="solid"> <D value="7.9"/> <fraction n="1.0" ref="O"/> </material>
</materials>
<solids>
  <box name="World" x="4" y="4" z="4" lunit="m"/>
  <box name="Tank" x="2000" y="2000" z="2000" lunit="mm"/>
  <tube name="Pmt" rmax="12.5" z="10" deltaphi="360" aunit="deg" lunit="cm"/>
  <opticalsurface name="Liner" model="unified" finish="ground" type="dielectric_metal" value="0.1">
    <property name="REFLECTIVITY" ref="REF"/>
    <property name="GROUPVEL" ref="GV"/>
  </opticalsurface>
</solids>
<structure>
  <volume name="PmtLV"> <materialref ref="Steel"/> <solidref ref="Pmt"/> </volume>
  <volume name="TankLV"> <materialref ref="Water"/> <solidref ref="Tank"/>
    <physvol name="pmt0x10"> <volumeref ref="PmtLV"/> <positionref ref="p1"/> <rotationref ref="r1"/> </physvol>
    <physvol name="pmt0x20" copynumber="2"> <volumeref ref="PmtLV"/> <position name="q" x="-500" y="0" z="0"/>
    </physvol>
  </volume>
  <volume name="WorldLV"> <materialref ref="Water"/> <solidref ref="World"/>
    <physvol name="tank"> <volumeref ref="TankLV"/> </physvol>
    <auxiliary auxtype="Region" auxvalue="R"> <auxiliary auxtype="cut" auxvalue="1" auxunit="mm"/> </auxiliary>
  </volume>
  <skinsurface name="LinerSkin" surfaceproperty="Liner"> <volumeref ref="TankLV"/> </skinsurface>
  <bordersurface name="B1" surfaceproperty="Liner"> <physvolref ref="tank"/> <physvolref ref="pmt0x10"/>
  </bordersurface>
</structure>
<setup name="Default" version="1.0"> <world ref="WorldLV"/> </setup>
</gdml>
"""


def write(tmp_path, text, name="toy.gdml"):
    p = tmp_path / name
    p.write_text(text)
    return p


def _split_edge():
    """The band edge (nm) at the split energy the SBND reference runs used (the manifest's split_ev)."""
    return (wavelength_of(references.spec("charge", "sbnd", (REFERENCES,))["split_ev"]),)


def test_every_source_config_emits_at_hc_over_128_nm():
    """Every g4ref source config runs LAr's scintillation line, 128 nm, at h c / 128 nm to the configs' three decimals:
    9.686 eV, LArSoft's table knot (9.68626 eV); 9.69 eV lies 0.0037 eV past it."""
    from lumen.units import HC

    e = round(HC / 128.0, 3)
    cfgs = sorted((Path(REFERENCES).parent / "sources").glob("*.cfg"))
    assert len(cfgs) == 7, cfgs
    for cfg in cfgs:
        assert set(np.loadtxt(cfg, comments="#", ndmin=2)[:, 4]) == {e}, cfg.name


def _band_edges(m):
    """The edges between a value set's QE bands (nm): its wavelength axis's, without the open end bands' infinities."""
    return m.axis("wavelength").edges[1:-1]


@pytest.mark.parametrize("name", SETS)
def test_shipped_set_loads_each_number_sourced(name):
    """Each set loads with its provenance; each number is transcribed (provenance.fields) or a stated choice
    (provenance.choices), never both and never neither (lumen.testing.check_value_set)."""
    testing.check_value_set(f"lumen_tpc:{name}")


def test_sbnd_pulse_is_the_ideal_spe():
    """sbnd_pmt's pulse: the fcl's 10-90 % rise and fall times about the 55.1 ns transit time."""
    m = _load("sbnd_pmt")
    t = jnp.linspace(40.0, 100.0, 60001)
    h = np.asarray(m.pulse.shape({k: jnp.asarray(m.values[f"pulse/{k}"]) for k in m.pulse.fields()}, t))
    tt = np.asarray(t)
    rise = tt[(h >= 0.9) & (tt < 55.1)].min() - tt[(h >= 0.1) & (tt < 55.1)].min()
    fall = tt[(h >= 0.1) & (tt > 55.1)].max() - tt[(h >= 0.9) & (tt > 55.1)].max()
    np.testing.assert_allclose([rise, fall], [3.8, 13.7], atol=2e-3)


def test_sbnd_pmt_qe_is_sbndcode_s_two_numbers():
    """The SBND PMTs: sbndcode's two efficiencies per real photon split at larsim's PhotonHitConverter energy (the
    reference runs' split), as the X-ARAPUCA sets: on a coated tube the VUV and the visible one, on an uncoated tube
    none below the edge and its one number above. Per real photon: sbndcode divides them by ScintPreScale."""
    coated, bare = _load("sbnd_pmt"), _load("sbnd_pmt_uncoated")
    assert coated.values["qe"].tolist() == [0.0392, 0.026] and bare.values["qe"].tolist() == [0.0, 0.0357]
    assert _band_edges(coated) == _band_edges(bare) == _split_edge()
    assert "digi_pmt_sbnd.fcl:38" in coated.provenance["fields"]["qe"]
    assert "digi_pmt_sbnd.fcl:40" in bare.provenance["fields"]["qe"]
    assert all("PhotonHitConverter_module.cc" in m.provenance["fields"]["qe"] for m in (coated, bare))
    assert all("ScintPreScale" in m.provenance["fields"]["qe"] for m in (coated, bare))
    # sbndcode has no PMT cross-talk: the sets omit the field, so it is 0 and fixed (a set giving it frees it in [0, 1])
    assert all(float(m.values["charge/crosstalk"]) == 0.0 for m in (coated, bare))
    assert all(m.range("charge/crosstalk") == (0.0, 0.0) for m in (coated, bare))


def test_sbnd_sets_state_where_sbndcode_s_digitisation_differs():
    """Each SBND set's warning: sbndcode's sub-ns re-emission and box times (the sets keep the physical tables), and on
    the PMTs the non-linearity lumen does not model."""
    for name, table in (
        ("sbnd_pmt", "timeTPB"),
        ("sbnd_pmt_uncoated", "timeTPB"),
        ("sbnd_xarapuca_vuv", "TimeXArapucaVUV"),
        ("sbnd_xarapuca_vis", "timeTPB"),
    ):
        w = _load(name).provenance["warning"]
        assert f"({table}) with CLHEP::RandGeneral, whose fire() is in [0, 1)" in w, name
        assert ("mean 3.45 ns, to 20 ns" if table == "TimeXArapucaVUV" else "mean 30.24 ns, to 1000 ns") in w, name
        assert ("PMT non-linearity" in w) == name.startswith("sbnd_pmt"), name


def test_sbnd_xarapuca_sets_are_sbndcode_s():
    """The X-ARAPUCA sets: sbndcode's efficiencies per real photon split at that energy (a visible one reads no VUV),
    the VUV box's time table, and the visible bar's 8.5 ns decay followed by the TPB time; their time grids hold."""
    vuv, vis = _load("sbnd_xarapuca_vuv"), _load("sbnd_xarapuca_vis")
    assert vuv.values["qe"].tolist() == [0.01752, 0.00271] and vis.values["qe"].tolist() == [0.0, 0.01264]
    # sbndcode's SiPM cross-talk (DigiArapucaSBNDAlg AddSPE): one extra photoelectron's charge for 0.424 of them
    assert float(vuv.values["charge/crosstalk"]) == float(vis.values["charge/crosstalk"]) == 0.424
    assert _band_edges(vuv) == _band_edges(vis) == _split_edge()  # the one edge, between the VUV and visible bands
    assert vuv.tts.edges == tuple(float(x) for x in range(21)) and vuv.delay is None
    e, w = np.asarray(vis.tts.edges), np.asarray(vis.values["tts/pdf"])
    mean = np.sum(w * 0.5 * (e[1:] + e[:-1])) / np.sum(w)
    np.testing.assert_allclose(mean, 8.5, atol=0.02)  # an exponential of 8.5 ns, uniform within 1 ns bins
    assert vis.delay is not None and len(vis.delay.edges) == 1001
    for m in (vuv, vis):
        g = m.grid((-100.0, 1500.0))
        assert m.readout == "hits" and g.nt > 0 and g.dt <= 1.0
        h = _hist(m, n_sensors=2, gate=(-100.0, 1500.0))
        p = {k: np.asarray(v, np.float32) for k, v in m.defaults("pmt", 2).items()}
        np.testing.assert_allclose(
            np.asarray(rd.pe_density(h, p, dark=False).rate).sum(-1), np.asarray(rd.pe(h, p)), rtol=1e-4
        )


def test_sbnd_recipe_reads_each_sensor_type_and_the_physical_yield(tmp_path):
    """SBND: one modelled group per sbndcode PD type, split by the id map's type column; LAr scintillates as sbndcode's
    LArSoft: standard_properties under opticalproperties_sbnd.fcl at the physical ScintYield, in place of the GDML's
    keys (its yield carries ScintPreScale, its fast share 0.27 is not the muon's)"""
    import dataclasses

    from lumen.gdml import importer

    g = {x.name: x for x in larsoft.SBND.groups}
    assert list(g) == ["pmt_coated", "pmt_uncoated", "xarapuca_vuv", "xarapuca_vis"]
    assert all(x.where == {"type": n} and x.rule == "any_entry" for n, x in g.items())
    want = ["sbnd_pmt", "sbnd_pmt_uncoated", "sbnd_xarapuca_vuv", "sbnd_xarapuca_vis"]
    assert [x.values for x in g.values()] == [f"lumen_tpc:{w}" for w in want]
    df = importer.read_gdml(write(tmp_path, GDML))
    water = df.materials["Water"]
    gdml = {k: schema.Property(key=k, value=np.asarray(v)) for k, v in
            (("SCINTILLATIONYIELD", 720.0), ("SCINTILLATIONYIELD1", 0.27), ("SCINTILLATIONYIELD2", 0.73),
             ("SCINTILLATIONTIMECONSTANT2", 1300.0), ("RESOLUTIONSCALE", 1.0), ("YIELDRATIO", 0.27))}  # fmt: skip
    lar_ = dataclasses.replace(water, name="LAr", properties={**water.properties, **gdml})
    out = larsoft.sbnd_scintillation(dataclasses.replace(df, materials={**df.materials, "LAr": lar_}), {})
    p = out.materials["LAr"].properties
    assert float(p["SCINTILLATIONYIELD"].value) == 24000.0 and "MuonScintYield" in p["SCINTILLATIONYIELD"].note
    assert float(p["SCINTILLATIONYIELD1"].value) == 0.23 and "MuonScintYieldRatio" in p["SCINTILLATIONYIELD1"].note
    t2 = p["SCINTILLATIONTIMECONSTANT2"]
    assert float(t2.value) == 1300.0 and t2.origin == "recipe" and "opticalproperties_sbnd.fcl:26" in t2.note
    assert float(p["SCINTILLATIONTIMECONSTANT1"].value) == 6.0 and float(p["RESOLUTIONSCALE"].value) == 1.0
    assert "RINDEX" in p and "YIELDRATIO" not in p  # the GDML's tables kept, its Geant4 10 keys replaced


def test_microboone_lar_scintillates_as_its_geant4_jobs(tmp_path):
    """MicroBooNE: LAr carries LArSoft's tables and the scintillation of its Geant4 jobs (microboone_g4_services:
    ScintByParticleType true, the muon's 40000 /MeV and fast share 0.23), in Geant4 11 keys."""
    import dataclasses

    from lumen.gdml import importer

    df = importer.read_gdml(write(tmp_path, GDML))
    lar_ = dataclasses.replace(df.materials["Water"], name="LAr")
    out = larsoft.microboone_optics(dataclasses.replace(df, materials={**df.materials, "LAr": lar_}), {})
    p = out.materials["LAr"].properties
    assert float(p["SCINTILLATIONYIELD"].value) == 40000.0 and float(p["SCINTILLATIONYIELD1"].value) == 0.23
    assert {"RINDEX", "SCINTILLATIONCOMPONENT1", "SCINTILLATIONCOMPONENT2", "SCINTILLATIONTIMECONSTANT1",
            "SCINTILLATIONTIMECONSTANT2", "SCINTILLATIONYIELD2"} <= set(p)  # fmt: skip
    assert "services_microboone_simulation.fcl:91 (MuonScintYield)" in p["SCINTILLATIONYIELD"].note
    assert "services_microboone_simulation.fcl:92 (MuonScintYieldRatio)" in p["SCINTILLATIONYIELD1"].note


def test_every_shipped_timed_group_has_a_readout_gate():
    """Each recipe's groups whose value set declares a timed readout (hits, waveforms) carry their gate, so simulate
    never refuses one of these detectors for want of one; a ``pe`` readout (an untimed grid) needs none."""
    assert {"sbnd"} <= testing.check_readout_gates(DETECTORS)


def test_sbnd_s_gate_is_read_from_its_scintillation_record():
    """Five of SBND's slow time constants, from the record its scintillation is (no hand-typed number)."""
    from lumen_tpc.larsoft_scintillation import experiment, lar_scintillation

    slow = float(experiment("sbnd")["slow_time_constant"]["value"])
    assert (
        larsoft.SBND_GATE == (0.0, 5 * slow)
        and float(lar_scintillation("sbnd")["SCINTILLATIONTIMECONSTANT2"].value) == slow
    )


def test_the_g4ref_references_gate():
    """g4ref (Geant4 10.7.4; what g4ref changes in it: refs/README.md) on the overlap-free export gates, its run on
    the original GDML named beside it; no entry scales a parameter to pass."""
    gate = testing.check_references_gate(REFERENCES)
    assert gate["sbnd"] and gate["microboone"]
    m = (REFERENCES,)
    for n in ("sbnd", "microboone"):
        assert references.original(references.spec("charge", n, m)["reference"], m) == f"{n}-g4ref-original"


def test_sbnd_s_events_checks_gate_on_the_export_and_report_the_original():
    """SBND's events checks (scintillation, Cherenkov) read Geant4 events of one table run on the export, which gate,
    and the Cherenkov one on the original GDML (its CPA film), reported; the table holds 100 mu- of 800 MeV and 100 e-
    of 30 MeV, each row a gun event."""
    import json

    from lumen.compare import event, recipes

    m = (REFERENCES,)
    entries = {e["name"]: e for e in json.loads(Path(REFERENCES).read_text())["checks"]["events"]}
    assert set(entries) == {"sbnd_scint", "sbnd_cherenkov", "sbnd_cherenkov_original"}
    gate = {n: references.gated("events", references.spec("events", n, m), m) for n in entries}
    assert gate == {"sbnd_scint": True, "sbnd_cherenkov": True, "sbnd_cherenkov_original": False}
    for n, e in entries.items():
        assert e["detector"] == "sbnd" and set(e["lights"]) <= set(event.LIGHTS) and e["samples"] > 0, n
        r = recipes.recipe(e["reference"], m)
        assert r["tool"] == "g4ref" and r["detector"] == "sbnd" and "sources" not in r
        assert all(f"--{x}" in r["flags"] for x in e["lights"]), n  # g4ref makes the light the check compares
    assert recipes.recipe("sbnd-g4ref-events-export", m)["geometry"] == "export"
    assert recipes.recipe("sbnd-g4ref-events-original", m)["geometry"] == "original"
    rows = json.loads((Path(REFERENCES).parent / recipes.recipe("sbnd-g4ref-events-export", m)["events"]).read_text())
    rows = rows["rows"]
    kinds = {(r["particle"], r["mev"]): 0 for r in rows}
    for r in rows:
        kinds[(r["particle"], r["mev"])] += 1
        assert set(r) == {"name", "particle", "mev", "vertex_m", "direction", "seed"}
        assert abs(np.linalg.norm(r["direction"]) - 1) < 1e-6
    assert kinds == {("mu-", 800.0): 100, ("e-", 30.0): 100} and len({r["name"] for r in rows}) == 200


def test_the_examples_recipe_regenerates_lumen_tpc_0_2_0_s_two_events():
    """sbnd-g4ref-examples runs what made the events lumen-tpc 0.2.0 downloaded (g4ref-events-tpc-933e631d, their
    meta): SBND's original GDML (its 720 photons per MeV), a mu- of 800 MeV and an e- of 30 MeV from
    (-1006.5, 0, 2547) mm along z, seeds 3111009 and 3111011, Cherenkov and scintillation light with Geant4's own
    photon count and fast/slow split (--geant4-stock); built in lumen-sim it gives the same steps and hits, bit for bit
    (refs/README.md)."""
    import json

    from lumen.compare import recipes

    r = recipes.recipe("sbnd-g4ref-examples", (REFERENCES,))
    assert (r["tool"], r["detector"], r["geometry"]) == ("g4ref", "sbnd", "original")
    assert r["sensors"] == "^volOpDetSensitive"
    assert set(r["flags"]) == {"--cherenkov", "--scintillation", "--geant4-stock"}
    rows = json.loads((Path(REFERENCES).parent / r["events"]).read_text())["rows"]
    assert [(x["name"], x["particle"], x["mev"], x["vertex_m"], x["direction"], x["seed"]) for x in rows] == [
        ("sbnd_mu800", "mu-", 800.0, [-1.0065, 0.0, 2.547], [0.0, 0.0, 1.0], 3111009),
        ("sbnd_e30", "e-", 30.0, [-1.0065, 0.0, 2.547], [0.0, 0.0, 1.0], 3111011),
    ]


def test_no_reference_is_downloaded():
    """Every Geant4 reference the checks and notebooks compare against is built by a recipe in lumen-sim
    (refs/README.md); the one product is LArSoft's, which its user makes: the manifest lists nothing to fetch."""
    import json

    products = json.loads(Path(REFERENCES).read_text())["products"]
    assert set(products) == {"larsoft-sbnd-v10_26_00"}
    assert all(p.get("user_supplied") and "url" not in p for p in products.values())


def test_every_detector_s_mc_gate_entry_names_its_keys_and_sources():
    """The MC gate (lumen's base ref against the working tree, nothing stored) covers every detector (one whose inputs
    are given by path converts from them under LUMEN_DATA on both sides): each entry names the parameter keys it
    differentiates, and its photons come from the gradients entry of the same name."""
    import json

    m = json.loads(Path(REFERENCES).read_text())
    mc = {e["name"]: e for e in m["checks"]["mc"]}
    grads = {e["name"] for e in m["checks"]["gradients"]}
    assert set(mc) == set(DETECTORS)
    for name, e in mc.items():
        assert set(e) == {"name", "detector", "keys"} and e["keys"] and name in grads, e
    assert not any(p.startswith("mc-gate-") for p in m["products"])  # nothing stored


CPA_GDML = """<?xml version="1.0" encoding="UTF-8"?>
<gdml>
<define>
  <matrix name="WLA" coldim="2" values="0.05*eV 100000.0*mm 5.0675*eV 100000.0*mm 7.42*eV 0.001*mm 7.75*eV 1e-11*mm
    50.39*eV 1e-11*mm"/>
</define>
<materials>
  <element name="Ar" formula="Ar" Z="18"><atom value="39.95"/></element>
  <material name="LAr"><D value="1.39"/><fraction n="1" ref="Ar"/></material>
  <material name="vm2000"><D value="1.2"/><fraction n="1" ref="Ar"/></material>
  <material name="TPB"><D value="1.4"/><fraction n="1" ref="Ar"/><property name="WLSABSLENGTH" ref="WLA"/></material>
</materials>
<solids>
  <box name="W" x="4000" y="4000" z="4000" lunit="mm"/>
  <box name="boxCPA_FoilTPB" x="0.050823" y="932" z="1172" lunit="mm"/>
  <box name="boxCPAFoil" x="0.0508" y="932" z="1172" lunit="mm"/>
  <box name="boxCPATPB" x="0.000023" y="932" z="1172" lunit="mm"/>
  <opticalsurface name="Surface_vm2000" model="unified" finish="groundfrontpainted" type="dielectric_dielectric"
    value="0.8"/>
</solids>
<structure>
  <volume name="volCPAFoil"><materialref ref="vm2000"/><solidref ref="boxCPAFoil"/></volume>
  <volume name="volCPATPB"><materialref ref="TPB"/><solidref ref="boxCPATPB"/></volume>
  <volume name="volCPA_FoilTPB"><materialref ref="LAr"/><solidref ref="boxCPA_FoilTPB"/>
    <physvol name="volCPAFoil_PV"><volumeref ref="volCPAFoil"/><position name="pf" x="-0.0000115" unit="mm"/></physvol>
    <physvol name="volCPATPB_PV"><volumeref ref="volCPATPB"/><position name="pt" x="0.0254" unit="mm"/></physvol>
  </volume>
  <skinsurface name="refl_surfaces_vm2000" surfaceproperty="Surface_vm2000"><volumeref ref="volCPAFoil"/></skinsurface>
  <volume name="World"><materialref ref="LAr"/><solidref ref="W"/>
    <physvol name="cpa"><volumeref ref="volCPA_FoilTPB"/><position name="pc" x="1000" unit="mm"/>
      <rotation name="rc" y="180" unit="deg"/></physvol>
  </volume>
</structure>
<setup name="Default" version="1.0"><world ref="World"/></setup>
</gdml>
"""


def test_sbnd_s_cpa_foil_is_split_into_a_tpb_half_and_a_vm2000_half(tmp_path):
    """The 23 nm TPB box is dropped; the foil (50.8 um vm2000) becomes a 25.4 um TPB half on the film's side and a
    25.4 um vm2000 half keeping its skin, flush, inside the foil's old slab, as SBND's GDML places them. TPB's
    WLSABSLENGTH is the GDML's x 25.4 um / 23 nm, so the half absorbs as the film: the same d / L at every energy."""
    import dataclasses

    from lumen.gdml import importer

    src = importer.read_gdml(write(tmp_path, CPA_GDML))
    df = larsoft.sbnd_cpa_tpb(src, {})
    old, new = src.materials["TPB"].properties["WLSABSLENGTH"], df.materials["TPB"].properties["WLSABSLENGTH"]
    k = 25.4e-6 / 23e-9
    assert np.array_equal(new.energy, old.energy) and np.allclose(new.value, old.value * k, rtol=1e-12, atol=0)
    assert new.origin == "recipe" and "1104.35" in new.note
    e = np.array([7.42, 7.5, 7.6, 7.7, 7.74, 9.69])  # eV: the film's optical depth, kept by the half
    assert np.allclose(25.4e-6 / np.interp(e, new.energy, new.value), 23e-9 / np.interp(e, old.energy, old.value),
                       rtol=1e-9)  # fmt: skip
    assert any("WLSABSLENGTH x 1104.35" in r for r in df.report)
    with pytest.raises(ValueError, match="not 'volCPATPB'"):  # TPB elsewhere: its table cannot be scaled for the CPA
        other = dataclasses.replace(src.volumes["volCPAFoil"], name="volOther", material="TPB")
        larsoft.sbnd_cpa_tpb(dataclasses.replace(src, volumes={**src.volumes, "volOther": other}), {})
    assert "volCPATPB" not in df.volumes and "boxCPATPB" not in df.solids
    front, back = df.volumes["volCPAFoilTPB"], df.volumes["volCPAFoil"]
    assert (front.material, back.material) == ("TPB", "vm2000") and front.solid == back.solid
    assert df.solids[front.solid].params["x"] == pytest.approx(25.4e-6, rel=1e-12)
    pos = {p.volume: p.position[0] for p in df.placements if p.mother == "volCPA_FoilTPB"}
    assert pos["volCPAFoilTPB"] == pytest.approx(-11.5e-9 + 12.7e-6, abs=1e-15)  # the film's (+x) side
    assert pos["volCPAFoil"] == pytest.approx(-11.5e-9 - 12.7e-6, abs=1e-15)
    assert [k.surface for k in df.skins if k.volume == "volCPAFoil"] == ["Surface_vm2000"]
    assert any("volCPAFoil" in r and "dropped" in r for r in df.report)


def test_every_input_is_checked_by_one_rule(tmp_path):
    """Every file a conversion reads has a sha256 this package records (SBND's pds_mapping as its GDML, both shipped in
    gdml/ with SOURCES.json); another file is refused before anything reads it."""
    import lumen_tpc
    from lumen import inputs

    d = tmp_path / "gdml"
    d.mkdir()
    for f in ("sbnd_v02_00_full_simulation.gdml", "sbnd_pds_mapping.json"):
        (d / f).write_text("[]")
    gdml, mapping = d / "sbnd_v02_00_full_simulation.gdml", d / "sbnd_pds_mapping.json"
    with pytest.raises(inputs.InputError, match="records no sha256"):  # the shipped files' names, not where they ship
        with lumen_tpc.prepare(larsoft.SBND, gdml, {"pds_mapping": mapping}):
            pass
    with pytest.raises(inputs.InputError, match="records no sha256"):
        lumen_tpc.expected(tmp_path / "other.json")


def test_microboone_is_the_geometry_its_simulation_loads(tmp_path):
    """MicroBooNE's entry is the GDML its LArSoft jobs load (ubcore geometry_microboone.fcl: microboonev12.gdml), with
    its 32 PMTs as sensors; its 4 light-guide paddles hold no optical detector and are not sensors."""
    import lumen
    from lumen import inputs
    from lumen_tpc import GDML_DIR

    src = inputs.shipped(GDML_DIR)[DETECTORS["microboone"].gdml.name.removesuffix(".xz")]
    assert src["repo"] == "https://github.com/uboone/ubcore"
    assert src["path"] == "ubcore/Geometry/gdml/microboonev12.gdml"
    det = lumen.load(lumen.convert("lumen_tpc:microboone", out=tmp_path / "microboone.lumen"))
    names = det.sensor_table().name
    assert len(names) == 32 and not any("Paddle" in n for n in names)


def test_the_g4ref_optics_find_lar_whatever_its_attribute_order():
    """lumen_tpc.microboone_optics adds LArSoft's tables to the GDML's LAr whether its <material> writes name first
    (microboone.gdml) or formula first (microboonev12.gdml)."""
    import json

    from lumen_tpc import microboone_optics as mo

    tables = json.loads(mo.TABLES.read_text())
    for head in ('<material name="LAr" formula="LAr">', '<material formula="LAr" name="LAr">'):
        text = (
            f"<gdml><define></define><materials>{head}<D value='1.4'/></material></materials><solids></solids>"
            "<structure></structure></gdml>"
        )
        out = mo.enrich(text, tables)
        assert out.count('<property name="RINDEX" ref="LArRINDEX"/>') == 1, head
