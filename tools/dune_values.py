"""Write DUNE's sensor value sets (``src/lumen_tpc/sensor_values/dune_*.json``).

    python tools/dune_values.py OPTICALDETECTORSERVICES_DUNE_FCL

OPTICALDETECTORSERVICES_DUNE_FCL: DUNE/duneopdet 303d07d2 duneopdet/OpticalDetector/opticaldetectorservices_dune.fcl.

The X-ARAPUCAs' (FD1, FD2) detection efficiency is DUNE's own simulation's, parsed from that file with its lines
(status "transcribed"): the QuantumEfficiency of dunefd_opdetresponse (the arapuca table it is set to), per real
photon (DUNEOpDetResponse divides it by ScintPreScale and applies the quotient to the prescaled photons,
``DUNEOPDETRESPONSE``), flat: its WavelengthCutLow and WavelengthCutHigh cut nothing lumen tracks (refused
otherwise). One value for FD1 and FD2: DUNE's standard Geant4 jobs of both (standard_g4_dune10kt_1x2x6.fcl,
standard_g4_dunevd10kt_1x8x14_3view_30deg.fcl) resolve this service unchanged. The published PDEs are context in the
provenance, not the value. ND-LAr's ArCLight has no LArSoft value: its efficiency is a published number (status
"unverified"). Every other number has a public source (recorded field by field); a number without one is left out
(the model's default: no TTS, no charge spread) and named in the set's warning. ArCLight's response off the VUV is
not published: flat. The delay table is the wavelength shifters' re-emission and light-guide decay, convolved; readout
``pe`` (photoelectrons, with that delay in their times).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import numpy as np

from lumen.sensors.value_sets import skeleton

OUT = Path(__file__).resolve().parents[1] / "src" / "lumen_tpc" / "sensor_values"

# the delay tables' bin edges, ns: 0.5 ns to 100 ns, 5 ns to 1 us, 50 ns to 8 us, then one bin to 12 us
EDGES = np.concatenate([np.arange(0, 100, 0.5), np.arange(100, 1000, 5.0), np.arange(1000, 8000, 50.0), [8000, 12000]])
FINE, T_MAX = 0.01, 60000.0  # ns: the convolutions' grid and its span

TPB = ((0.60, 2.0), (0.30, 49.0), (0.02, 309.0), (0.08, 3550.0))  # TPB re-emission: (share, ns), Segreto
TAU_EJ280 = 8.5  # ns, EJ-280 WLS plate (ArCLight)
TAU_PTP, TAU_BAR = 1.14, 1.2  # ns, X-ARAPUCA: pTP, EJ-286 bar (SBND's; the box transport time is not published)
DUNEOPDET = "DUNE/duneopdet@303d07d2a0431c7fdab9f485b57b7197d20b4188"
OPDET_FCL = "duneopdet/OpticalDetector/opticaldetectorservices_dune.fcl"
DUNEOPDETRESPONSE = (f"{DUNEOPDET} duneopdet/OpticalDetector/DUNEOpDetResponse_service.cc:69 (fQE = "
                     "QuantumEfficiency / ScintPreScale), :111-116 (a prescaled photon detected with fQE)")  # fmt: skip
CUT_NM = (200.0, 1000.0)  # a WavelengthCutLow at or below the first and a WavelengthCutHigh at or above the last cut
# nothing lumen tracks (LAr's tables span 1.19-11.19 eV, 111-1045 nm; Cherenkov light below 200 nm is in the VUV)
XA_CONTEXT = (
    "the published X-ARAPUCA PDEs, context only (not the value): FD1 (horizontal drift) 2.5 % baseline, 2.5-4.6 % "
    "with the optimised assembly, arXiv:2511.20400 Table 1; FD2 (vertical drift) 3.7-4.5 %, arXiv:2511.20400 Table 1 "
    "and arXiv:2312.03130 sec 1.3.4. The X-ARAPUCA window is a dichroic filter with its cut-off at 400 nm, which "
    "reflects longer wavelengths (arXiv:2511.20400 sec 2 and 2.1); DUNE's simulation applies no cut (Cherenkov light "
    "off), and neither does this set"
)

SOURCES = {
    "segreto": "TPB re-emission time profile: E. Segreto, Phys. Rev. C 91 (2015) 035503 (60 % 2 ns, 30 % 49 ns, "
    "2 % 309 ns, 8 % 3.55 us)",
    "ej280": "EJ-280 decay 8.5 ns: Eljen datasheet, as used by SBND, arXiv:2406.07514 sec 3.2",
    "sbnd_xa": "X-ARAPUCA pTP 1.14 ns and EJ-286 bar 1.2 ns (arXiv:2406.07514 sec 3.2), convolved: SBND's "
    "X-ARAPUCA, DERIVED FROM SBND, not measured for DUNE; the light's transport inside the box is not published "
    "(left out)",
    "daphne": "DAPHNE 62.5 MS/s: DUNE FD2 TDR arXiv:2312.03130, Table PD-Digi-Parameters; the 2x2/ND-LAr light readout "
    "62.5 MHz, arXiv:2509.07012 sec 2.6",
    "dark": "DarkNoiseRate 10 Hz: DUNE/duneopdet@303d07d2a0431c7fdab9f485b57b7197d20b4188 "
    "duneopdet/OpticalDetector/opticaldetectormodules_dune.fcl:24",
}


def _exp(tau):
    return lambda t: np.exp(-t / tau) / tau


def _delay(*densities) -> dict:
    """Return the delay table of the convolved densities, binned on EDGES (the last bin holds the mass past 8 us)."""
    t = np.arange(0.0, T_MAX, FINE)
    n = 2 * len(t)
    f = None
    for d in densities:
        g = d(t) * FINE
        f = g if f is None else np.fft.irfft(np.fft.rfft(f, n) * np.fft.rfft(g, n), n)[: len(t)]
    cdf = np.interp(EDGES, np.concatenate([t, [T_MAX]]), np.concatenate([[0.0], np.cumsum(f)]))
    pdf = np.diff(cdf)
    pdf[-1] += max(0.0, 1.0 - cdf[-1])
    pdf = pdf / pdf.sum()
    return {"form": "table", "edges_ns": [float(x) for x in EDGES], "pdf": [float(x) for x in pdf]}


def dune_qe(fcl) -> tuple[float, str]:
    """(QuantumEfficiency, its source) of dunefd_opdetresponse in duneopdet's opticaldetectorservices_dune.fcl: the
    table it is set to, that table's QuantumEfficiency and wavelength cuts, each with its line."""  # noqa: D205, D209
    lines = Path(fcl).read_text().splitlines()
    alias = [(i, m.group(1)) for i, ln in enumerate(lines, 1)
             if (m := re.match(r"\s*dunefd_opdetresponse\s*:\s*@local::(\w+)", ln.split("#")[0]))]  # fmt: skip
    if len(alias) != 1:
        raise ValueError(f"{fcl}: {len(alias)} lines set dunefd_opdetresponse (want 1)")
    (la, table), vals, depth, inside = alias[0], {}, 0, False  # the table's lines: from "table:" to its closing brace
    for i, ln in enumerate(lines, 1):
        code = ln.split("#")[0]
        if not inside:
            inside = re.match(rf"\s*{table}\s*:", code) is not None
            depth = code.count("{") - code.count("}") if inside else 0
            continue
        if depth == 1 and (m := re.match(r"\s*(QuantumEfficiency|WavelengthCutLow|WavelengthCutHigh)\s*:\s*"
                                         r"([-+0-9.eE]+)", code)):  # fmt: skip
            vals.setdefault(m.group(1), (float(m.group(2)), i))
        opened = depth > 0 or "{" in code
        depth += code.count("{") - code.count("}")
        if opened and depth <= 0:
            break
    if set(vals) != {"QuantumEfficiency", "WavelengthCutLow", "WavelengthCutHigh"}:
        raise ValueError(f"{fcl}: {table} gives {sorted(vals)}")
    (qe, lq), (lo, ll), (hi, lh) = vals["QuantumEfficiency"], vals["WavelengthCutLow"], vals["WavelengthCutHigh"]
    if lo > CUT_NM[0] or hi < CUT_NM[1]:
        raise ValueError(f"{fcl}: {table} cuts wavelengths ({lo}-{hi} nm); this set models no cut")
    src = (
        f"QuantumEfficiency {qe:g}, flat: DUNE's simulation's X-ARAPUCA efficiency, {DUNEOPDET} {OPDET_FCL}:{lq} "
        f"({table} QuantumEfficiency; :{la} dunefd_opdetresponse: @local::{table}), :{ll}-{lh} (WavelengthCutLow "
        f"{lo:g}, WavelengthCutHigh {hi:g} nm: no cut); per real photon, {DUNEOPDETRESPONSE}"
    )
    return qe, src


# the numbers no DUNE source gives, each a stated choice of this package
CHOICES = {
    "efficiency": "1: no per-sensor scale beyond the detection efficiency in qe",
    "t_offset_ns": "0: no per-sensor time offset is published",
    "gain": "1: readout pe counts photoelectrons",
    "ranges": "t_offset [-10, 10] ns: the range a fit may move the per-sensor time offset in",
    "frontend/window_ns": "0: no integration window (each photoelectron its own pulse or hit)",
    "frontend/charge_step_pe": "0.25: the charge histogram's step, a quarter of a photoelectron",
    "frontend/charge_max_pe": "4: the charge histogram's top",
}


def _set(name, pde, pde_source, delay, delay_source, dark, warning, status="unverified", context=None) -> dict:
    fields = {"qe": pde_source, "delay": delay_source, "frontend/sampling_ns": SOURCES["daphne"]}
    choices = dict(CHOICES)
    if dark:
        fields["dark_rate_hz"] = SOURCES["dark"]
    else:
        choices["dark_rate_hz"] = "0: no dark rate is published"
    d = skeleton(name, pde_source, status, readout="pe", fields=fields, choices=choices, warning=warning,
                 **({"context": context} if context else {}))  # fmt: skip
    return d | {
        "qe": {"band_edges_nm": [], "values": [pde]}, "ce": None, "efficiency": 1.0, "t_offset_ns": 0.0,
        "tts": None, "delay": delay, "charge": None, "gain": 1.0, "threshold": None, "dark_rate_hz": dark,
        "ranges": {"t_offset": [-10.0, 10.0]},
        "frontend": {"sampling_ns": 16.0, "unit": "pe", "window_ns": 0.0, "charge_step_pe": 0.25, "charge_max_pe": 4.0},
    }  # fmt: skip


COMMON_GAPS = "not published, left out: the single-photoelectron time spread and charge spread"
XA_GAPS = ("not in DUNE's simulation: the efficiency's wavelength dependence (flat, as DUNE applies it: the physical "
           "run's Cherenkov light is counted at it at every wavelength, though the window's dichroic filter reflects "
           "above 400 nm); " + COMMON_GAPS + "; the SiPM cross-talk; the box transport time")  # fmt: skip
ARC_GAPS = ("not published: the PDE's wavelength dependence (flat: Cherenkov light outside the VUV is counted at "
            "it); " + COMMON_GAPS)  # fmt: skip


def sets(opdet_fcl) -> dict:
    """Return the value sets by name (``opdet_fcl``: duneopdet's opticaldetectorservices_dune.fcl)."""
    xa = _delay(_exp(TAU_PTP), _exp(TAU_BAR))
    xa_src = SOURCES["sbnd_xa"]
    qe, qe_src = dune_qe(opdet_fcl)
    fd = {"FD1": "FD1 (horizontal drift; standard_g4_dune10kt_1x2x6.fcl resolves it)",
          "FD2": "FD2 (vertical drift; standard_g4_dunevd10kt_1x8x14_3view_30deg.fcl resolves it unchanged, single- "
                 "and double-sided modules alike)"}  # fmt: skip
    return {
        f"dune_{k.lower()}_xarapuca": _set(f"dune_{k.lower()}_xarapuca", qe, f"{qe_src}; {v}", xa, xa_src, 10.0,
                                           XA_GAPS, status="transcribed", context=XA_CONTEXT)
        for k, v in fd.items()
    } | {  # fmt: skip
        "dune_ndlar_arclight": _set(
            "dune_ndlar_arclight", 0.0019,
            "PDE 0.19 % (+- 0.02 %): the 2x2 demonstrator's ArCLight, L. Calivers, PhD thesis, University of Bern "
            "(2025), boristheses.unibe.ch/6310 (the abstract's number; per photon on the tile face)",
            _delay(lambda t: sum(a * _exp(tau)(t) for a, tau in TPB), _exp(TAU_EJ280)),
            f"{SOURCES['segreto']}, convolved with {SOURCES['ej280']}; the plate's transport time is not published "
            "(left out)", 0.0, ARC_GAPS + "; the dark rate; the plate's transport time"),
    }  # fmt: skip


def main() -> None:
    """Write the sets."""
    if len(sys.argv) != 2:
        sys.exit(__doc__.split("\n\n")[1])
    for name, d in sets(sys.argv[1]).items():
        (OUT / f"{name}.json").write_text(json.dumps(d, indent=1) + "\n")
        print(name, "written")


if __name__ == "__main__":
    main()
