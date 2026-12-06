"""lumen for liquid-argon TPC detectors (LArSoft: SBND, MicroBooNE, ICARUS; DUNE).

    import lumen
    path = lumen.convert("lumen_tpc:sbnd", out="sbnd.lumen")   # the recipe, its GDML and inputs (shipped), once
    det = lumen.load(path)

The recipes are ``lumen_tpc.larsoft`` (LArSoft's public optics tables: ``lumen_tpc.larsoft_optics``); the PMT
value sets are ``lumen_tpc:<set>`` (``sensor_values/<set>.json``); the reference manifest of the comparisons is
``REFERENCES`` (``python -m lumen.compare ... --package lumen_tpc``). SBND's and MicroBooNE's GDML have overlapping
siblings: lumen's ``lumen.compare.ownership.export`` writes their overlap-free GDML.
"""

from __future__ import annotations

from pathlib import Path

from lumen import DetectorEntry
from lumen.inputs import package
from lumen_tpc import dune, icarus, larsoft

# the release (pyproject.toml reads it): known without the installed metadata, as with a checkout on PYTHONPATH
__version__ = "0.2.4"
REFERENCES = Path(__file__).parent / "references.json"
GDML_DIR = Path(__file__).parent / "gdml"  # the shipped inputs, with their sources (SOURCES.json)
# name: lumen.DetectorEntry (the recipe, its GDML, the recipe's inputs). Every input ships here, each GDML as published
# (xz) and every other file as it is, with its source, sha256 and rebuild command in gdml/SOURCES.json; ``data`` is not
# read. ICARUS's recipe is made from its inputs (a lumen.MadeRecipe), after checking them.
DETECTORS: dict[str, DetectorEntry] = {
    "sbnd": DetectorEntry(
        recipe=larsoft.SBND,
        gdml=GDML_DIR / "sbnd_v02_00_full_simulation.gdml.xz",
        inputs={"pds_mapping": GDML_DIR / "sbnd_pds_mapping.json"},
    ),
    "microboone": DetectorEntry(recipe=larsoft.MICROBOONE, gdml=GDML_DIR / "microboonev12.gdml.xz"),
    "dune_fd1": DetectorEntry(recipe=dune.FD1, gdml=GDML_DIR / "dune10kt_v6_refactored_nowires.gdml.xz"),
    "dune_fd1_1x2x6": DetectorEntry(recipe=dune.FD1_1X2X6, gdml=GDML_DIR / "dune10kt_v6_refactored_1x2x6.gdml.xz"),
    "dune_fd2": DetectorEntry(recipe=dune.FD2, gdml=GDML_DIR / "dunevd10kt_3view_30deg_v6_refactored_nowires.gdml.xz"),
    "dune_ndlar": DetectorEntry(
        recipe=dune.NDLAR, gdml=GDML_DIR / "nd_hall_with_lar_tms_sand_TDR_Production_geometry_v_1.0.3.gdml.xz"
    ),
    "icarus": DetectorEntry(
        recipe=icarus.ICARUS,
        gdml=GDML_DIR / (icarus.INPUTS["gdml"]["file"] + ".xz"),
        inputs={k: GDML_DIR / icarus.INPUTS[k]["file"] for k in ("optics", "pmt")},
    ),
}


# the package's prepare (lumen.convert("lumen_tpc:NAME")) and the sha256 of each file a conversion reads: lumen's one
# input pipeline (lumen.inputs.package); a recipe made from its inputs (lumen.MadeRecipe) is made after the check
prepare, expected = package(REFERENCES, GDML_DIR)
