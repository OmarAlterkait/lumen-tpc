"""Write ICARUS's three inputs (``lumen_tpc.icarus.INPUTS``) from public sources at pinned commits.

    python tools/icarus_inputs.py OUT_DIR [--sources DIR]

Downloads, at the commits below (or reads them from ``--sources``, a directory holding the same relative paths):

- SBNSoftware/icarusalg v10_31_00_02 (``ICARUSALG``): the GDML ``icarusalg/Geometry/gdml/
  icarus_refactored_nounderscore_20230918.gdml`` (the one ICARUS's Geant4 stage loads), written as published;
  ``fcl/services/opticalproperties_icarus.fcl`` (the scintillation constants, ScintPreScale, Cherenkov switch,
  reflective surfaces of ``icarus_opticalproperties``) and
  ``fcl/services/detectorproperties_icarus.fcl`` (SimpleBoundaryProcess false: the full optical simulation's surfaces);
- LArSoft/larsim (``LARSIM``) ``larsim/LegacyLArG4/MaterialPropertyLoader.cxx``: which materials get a skin surface
  and its model, finish and polish;
- SBNSoftware/icaruscode v10_31_00_02 (``ICARUSCODE``; its ups/product_deps pins icarusalg v10_31_00_02)
  ``icaruscode/PMT/Algorithms/pmtsimulation_icarus.fcl`` and ``PMTsimulationAlg.cxx``: the PMTs' detection efficiency.

and writes OUT_DIR/{icarus_refactored_nounderscore_20230918.gdml, icarus_optics.json, icarus_pmt.json}, each number
parsed from its source with its file and line. The optics JSON is the form ``lumen_tpc.icarus`` reads (``lar``: the
experiment's fcl over lardataalg's standard_properties; ``surfaces``; ``provenance``; ``runs``); the PMT JSON is a
``lumen-sensor-values/1`` set. Prints each file's sha256.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import urllib.request
from pathlib import Path

ICARUSALG = ("SBNSoftware/icarusalg", "v10_31_00_02", "692ba35c2cbaad8a7023fc6b58350a261b3a0808")
LARSIM = ("LArSoft/larsim", None, "0c42311b0925a0d1e1f4e734bcc53fe092d22689")
ICARUSCODE = ("SBNSoftware/icaruscode", "v10_31_00_02", "d740fc7bf9e3508229c72b5f3c49ad5f1c89694e")
GDML = "icarusalg/Geometry/gdml/icarus_refactored_nounderscore_20230918.gdml"
OPTICS_FCL = "fcl/services/opticalproperties_icarus.fcl"
DETPROP_FCL = "fcl/services/detectorproperties_icarus.fcl"
LOADER = "larsim/LegacyLArG4/MaterialPropertyLoader.cxx"
PMT_FCL = "icaruscode/PMT/Algorithms/pmtsimulation_icarus.fcl"
PMT_ALG = "icaruscode/PMT/Algorithms/PMTsimulationAlg.cxx"
TABLE = "icarus_opticalproperties"  # the table icarus_properties uses (larproperties_icarus.fcl)
# fcl key -> the record's entry (lumen_tpc.larsoft_scintillation): the scintillation constants an experiment overrides
SCALARS = {"ScintYield": "scint_yield", "ScintYieldRatio": "yield_ratio", "ScintByParticleType": "by_particle_type",
           "ScintFastTimeConst": "fast_time_constant", "ScintSlowTimeConst": "slow_time_constant"}  # fmt: skip
PARTICLES = ("Muon", "Pion", "Electron", "Kaon", "Proton", "Alpha")


def ref(repo) -> str:
    name, tag, commit = repo
    return f"{name} {tag} (commit {commit})" if tag else f"{name} {commit}"


def fetch(repo, path, sources) -> bytes:
    """Return a file of ``repo`` at its commit: from ``sources`` (the same relative path) or GitHub."""
    if sources:
        return (Path(sources) / repo[0] / path).read_bytes()
    url = f"https://raw.githubusercontent.com/{repo[0]}/{repo[2]}/{path}"
    with urllib.request.urlopen(url, timeout=120) as r:  # noqa: S310 -- a fixed https URL
        return r.read()


def fcl_tables(text: str) -> dict:
    """Return {table: {key: (value text, line)}} of an fcl prolog's top-level tables, ``@table::`` and ``@local::``
    resolved within the file (enough for opticalproperties_icarus.fcl: flat tables, one key per line, arrays)."""  # noqa: D205, D209
    tables, aliases, cur, depth, buf = {}, {}, None, 0, None
    lines = text.splitlines()
    for i, raw in enumerate(lines, 1):
        line = raw.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        if cur is None:
            m = re.match(r"^(\w+):\s*\{", line)
            if m:
                cur, depth = m.group(1), 1
                tables[cur] = {}
                continue
            m = re.match(r"^(\w+):\s*@local::(\w+)\s*$", line)
            if m:
                aliases[m.group(1)] = m.group(2)
            continue
        if buf is not None:  # an array continued
            buf[1].append(line)
            if line.count("]") and sum(x.count("[") - x.count("]") for x in buf[1]) <= 0:
                tables[cur][buf[0]] = (" ".join(buf[1]), buf[2])
                buf = None
            continue
        depth += line.count("{") - line.count("}")
        if depth <= 0:
            cur = None
            continue
        m = re.match(r"^\s*@table::(\w+)\s*$", line)
        if m:
            tables[cur] = dict(tables.get(m.group(1), {})) | tables[cur]  # another file's table: not read here
            continue
        m = re.match(r"^\s*(\w+):\s*(.*)$", line)
        if m:
            key, val = m.groups()
            if val.count("[") > val.count("]"):
                buf = (key, [val], i)
            else:
                tables[cur][key] = (val.strip(), i)
    for name, target in aliases.items():
        tables[name] = tables[target]
    return tables


def number(text):
    t = text.strip()
    return {"true": True, "false": False}[t] if t in ("true", "false") else float(t)


def array(text):
    return json.loads(re.sub(r"(\d)\.(?!\d)", r"\1.0", text))  # fcl's "7." is 7.0


def lar_record(tab, where) -> dict:
    """The experiment's fcl over standard_properties: every scintillation constant the table sets, with its line."""
    over = {}
    for key, entry in SCALARS.items():
        if key in tab:
            v, n = tab[key]
            over[entry] = dict(value=number(v), source=f"{where}:{n} ({key})")
    for p in PARTICLES:
        for key, field in ((f"{p}ScintYield", "yield_per_MeV"), (f"{p}ScintYieldRatio", "fast_fraction")):
            if key in tab:
                v, n = tab[key]
                over[f"per_particle.{p}.{field}"] = dict(value=number(v), source=f"{where}:{n} ({key})")
    return dict(source=where, table=TABLE, overrides=over,
                note=f"{TABLE}'s scintillation constants over standard_properties'")  # fmt: skip


def loader_skins(text: str, where: str) -> dict:
    """Return {material: (type, model, finish, polish, line)} of the skin surfaces MaterialPropertyLoader makes."""
    out, mat = {}, None
    lines = text.splitlines()
    for i, line in enumerate(lines, 1):
        m = re.search(r'if \(Material == "([^"]+)"\)', line)
        if m:
            mat = m.group(1)
        m = re.search(
            r"new G4OpticalSurface\(\s*\"[^\"]*\",\s*(\w+),\s*(\w+),\s*(\w+)\)", " ".join(lines[i - 1 : i + 1])
        )
        if m and mat:
            polish = None
            for j in range(i, min(i + 6, len(lines))):
                p = re.search(r"SetPolish\(([\d.]+)\)", lines[j])
                if p:
                    polish = (float(p.group(1)), j + 1)
                    break
            out[mat] = dict(model=m.group(1), finish=m.group(2), type=m.group(3), polish=polish, line=i,
                            source=where)  # fmt: skip
            mat = None
    return out


def optics(texts, gdml: bytes) -> dict:
    """Return the optics input (module docstring)."""
    alg = f"{ref(ICARUSALG)} {OPTICS_FCL}"
    tab = fcl_tables(texts["optics"])[TABLE]
    det = {k: v for k, v in fcl_tables(texts["detprop"]).get("icarus_detproperties", {}).items()}
    if det.get("SimpleBoundaryProcess", ("true", 0))[0] != "false":
        raise SystemExit("detectorproperties_icarus.fcl: SimpleBoundaryProcess is not false: no skin surfaces")
    e, ne = tab["ReflectiveSurfaceEnergies"]
    names, nn = tab["ReflectiveSurfaceNames"]
    refl, nr = tab["ReflectiveSurfaceReflectances"]
    names, refl = array(names), array(refl)
    skins = loader_skins(texts["loader"], f"{ref(LARSIM)} {LOADER}")
    used = set(re.findall(rb'materialref ref="([^"]+)"', gdml))
    # the materials Geant4 gets a skin on: named in the fcl, skinned by the loader, placed in the GDML
    keep = [m for m in names if m in skins and m.encode() in used]
    specs = {(skins[m]["type"], skins[m]["model"], skins[m]["finish"], skins[m]["polish"][0]) for m in keep}
    if len(specs) != 1:
        raise SystemExit(f"the skinned materials {keep} have {len(specs)} surface models: the recipe takes one")
    typ, model, finish, polish = specs.pop()
    lines = ", ".join(f"{m}:{skins[m]['line']}" for m in keep)
    plines = ", ".join(str(skins[m]["polish"][1]) for m in keep)
    out_runs = {"lights": ["scintillation"] + (["cherenkov"] if tab["EnableCerenkovLight"][0] == "true" else []),
                "scale": {"materials/LAr/SCINTILLATIONYIELD": number(tab["ScintPreScale"][0])},
                "source": f"{alg}:{tab['ScintPreScale'][1]} ({TABLE}.ScintPreScale) and "
                          f":{tab['EnableCerenkovLight'][1]} (EnableCerenkovLight)"}  # fmt: skip
    return dict(
        lar=lar_record(tab, alg),
        surfaces=dict(
            energies_eV=array(e),
            reflectivity={m: refl[names.index(m)] for m in keep},
            type=typ,
            model=model,
            finish=finish,
            polish=polish,
        ),  # fmt: skip
        provenance=dict(
            reflective_surfaces=f"{alg}:{ne}, {nn}, {nr} (ReflectiveSurfaceEnergies, Names, Reflectances); the "
            f"materials LArSoft's loader gives a skin and the GDML places ({', '.join(keep)})",
            surface=f"{ref(LARSIM)} {LOADER} (G4OpticalSurface {lines}; SetPolish lines {plines}); "
            f"{ref(ICARUSALG)} {DETPROP_FCL}:{det['SimpleBoundaryProcess'][1]} (SimpleBoundaryProcess false)",
        ),
        runs={"larsoft": out_runs},
    )


def pmt(texts) -> dict:
    """Return the PMT value set: ICARUS's QE per real photon on every PMT (module docstring)."""
    fcl, alg = texts["pmt"], texts["pmt_alg"]
    qe_lines = [i for i, x in enumerate(fcl.splitlines(), 1) if re.match(r"\s*QE:\s*@local::icarus_opticalproperties"
                                                                         r"\.ScintPreScale", x)]  # fmt: skip
    div = [i for i, x in enumerate(alg.splitlines(), 1) if "fParams.QEbase / fParams.larProp->ScintPreScale()" in x]
    if not qe_lines or not div:
        raise SystemExit("pmtsimulation_icarus.fcl / PMTsimulationAlg.cxx: the QE is not ScintPreScale as expected")
    tab = fcl_tables(texts["optics"])[TABLE]
    qe, nqe = number(tab["ScintPreScale"][0]), tab["ScintPreScale"][1]
    src = (f"{ref(ICARUSCODE)} (https://github.com/{ICARUSCODE[0]}/tree/{ICARUSCODE[2]}): {PMT_FCL}, {PMT_ALG}; "
           f"{ref(ICARUSALG)} (https://github.com/{ICARUSALG[0]}/tree/{ICARUSALG[2]}): {OPTICS_FCL}")  # fmt: skip
    return {
        "schema": "lumen-sensor-values/1",
        "model": "lumen:sensor",
        "name": "icarus_pmt",
        "readout": "pe",
        "provenance": {
            "source": src,
            "status": "transcribed",
            "fields": {
                "qe": f"{PMT_FCL}:{', '.join(map(str, qe_lines))}: QE = icarus_opticalproperties.ScintPreScale "
                f"({OPTICS_FCL}:{nqe}), one value on every PMT; per real photon: PMTsimulationAlg divides it by "
                f"ScintPreScale before applying it to the tracked photons ({PMT_ALG}:{div[0]})",
            },
            "choices": {
                "efficiency": "1: no per-sensor scale beyond the detection efficiency in qe",
                "t_offset_ns": "0: readout pe has no time",
                "gain": "1: readout pe counts photoelectrons",
                "dark_rate_hz": "0: readout pe counts photoelectrons from light only",
                "frontend/sampling_ns": "1: unused by readout pe",
                "frontend/window_ns": "0: no integration window (each photoelectron its own pulse or hit)",
                "frontend/charge_step_pe": "0.25: the charge histogram's step, a quarter of a photoelectron",
                "frontend/charge_max_pe": "4: the charge histogram's top",
                "readout tunes": "not applied: the run-2 DistanceSurvival and TailSuppression of "
                f"{PMT_FCL} (data tunes of the readout, by emission distance and pulse tail), not the PMT's",
            },
        },
        "qe": {"band_edges_nm": [], "values": [qe]},
        "ce": None,
        "efficiency": 1.0,
        "t_offset_ns": 0.0,
        "tts": None,
        "charge": None,
        "gain": 1.0,
        "threshold": None,
        "dark_rate_hz": 0.0,
        "frontend": {"sampling_ns": 1.0, "unit": "pe", "window_ns": 0.0, "charge_step_pe": 0.25, "charge_max_pe": 4.0},
    }


def main(argv=None) -> int:
    """Write the three inputs (module docstring)."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("out")
    ap.add_argument("--sources", help="a directory holding <owner>/<repo>/<path> of every file, instead of GitHub")
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    gdml = fetch(ICARUSALG, GDML, a.sources)
    texts = {k: fetch(r, p, a.sources).decode() for k, (r, p) in dict(
        optics=(ICARUSALG, OPTICS_FCL), detprop=(ICARUSALG, DETPROP_FCL), loader=(LARSIM, LOADER),
        pmt=(ICARUSCODE, PMT_FCL), pmt_alg=(ICARUSCODE, PMT_ALG)).items()}  # fmt: skip
    files = {
        Path(GDML).name: gdml,
        "icarus_optics.json": (json.dumps(optics(texts, gdml), indent=1) + "\n").encode(),
        "icarus_pmt.json": (json.dumps(pmt(texts), indent=1) + "\n").encode(),
    }
    for name, data in files.items():
        (out / name).write_bytes(data)
        print(f"{hashlib.sha256(data).hexdigest()}  {name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
