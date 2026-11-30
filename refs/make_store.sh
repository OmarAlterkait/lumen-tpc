#!/bin/bash
# Build the reference store: every product lumen-tpc's checks read, reduced by tools/g4ref/reduce.py, read-only.
#
#   make_store.sh STORE G4REF_RUNS
#
# The g4ref products are the runs of the reference manifest's g4ref products (src/lumen_tpc/references.json: their
# producers' run blocks; lumen tools/g4ref/references.sh --runs) in G4REF_RUNS, reduced by
# lumen's tools/g4ref/make_store.sh --runs (microboone_optics.gdml: written by refs/microboone_optics.py, checked
# here); the product "gdml" downloads the GDMLs the detector files are converted from, from the commits its producer
# names, and checks their sha256.
# Prints each product's manifest entry.
set -euo pipefail
STORE=$1; RUNS=$2
HERE=${G4REF_TOOLS:?the tools/g4ref directory of lumen (reduce.py, make_store.sh)}
D=${LUMEN_SITE_DATA:?the directory holding lumen/g4ref}
export IMAGE=${IMAGE:?the container image the g4ref runs used} G4REF_SRC=${G4REF_SRC:?the g4ref source file the runs were built from}

PY=${LUMEN_PY:-python3}
TMP=$(mktemp -d -p "${STORE_TMP:-/tmp}"); trap 'rm -rf "$TMP"' EXIT
# the GDMLs the public detector files were converted from: downloaded from the commits the product's producer names
# (products.gdml.producer.sources), each checked against the manifest's sha256 before it is kept
MANIFEST="$(cd "$(dirname "$0")/.." && pwd)/src/lumen_tpc/references.json"
if [ ! -e "$STORE/gdml/MANIFEST.json" ]; then
  mkdir -p "$STORE/gdml"
  python3 - "$MANIFEST" << 'EOF' | while read -r name url sha; do
import json, sys
g = json.load(open(sys.argv[1]))["products"]["gdml"]
for name, s in g["producer"]["sources"].items():
    print(name, s["url"], g["files"][name].split(":", 1)[1])
EOF
    [ -e "$STORE/gdml/$name" ] && continue
    curl -fsSL -o "$TMP/$name" "$url"
    echo "$sha  $TMP/$name" | sha256sum -c --quiet || { echo "$name: not the bytes the manifest names ($url)"; exit 1; }
    install -m 0444 "$TMP/$name" "$STORE/gdml/$name"
  done
fi
# microboone_optics.gdml, which the microboone run reads, is refs/microboone_optics.py's output on the product gdml's
# microboone.gdml: refuse a run GDML that is not what the producer writes
$PY "$(dirname "$0")/microboone_optics.py" "$STORE/gdml/microboone.gdml" "$TMP/microboone_optics.gdml"
cmp "$TMP/microboone_optics.gdml" "$D/lumen/g4ref/geom/microboone_optics.gdml" ||
  { echo "lumen/g4ref/geom/microboone_optics.gdml is not refs/microboone_optics.py's output"; exit 1; }
# the g4ref products: lumen's tools/g4ref/make_store.sh over this package's manifest
bash "$HERE/make_store.sh" "$STORE" "$RUNS" --runs "$(cd "$(dirname "$0")/.." && pwd)/src/lumen_tpc/references.json"
(cd "$STORE/gdml" && sha256sum ./*)
