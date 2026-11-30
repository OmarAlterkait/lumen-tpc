#!/bin/bash
# Inside fnal-dev-sl7 with /cvmfs: one task of the LArSoft SBND LightSource reference.
# env: WD (task dir), SRC (g4ref sources.cfg), NPH (photons per source event), K (events per source), SEED

echo "host $(hostname) $(cat /etc/redhat-release) date $(date -Is) NPH=$NPH K=$K SEED=$SEED"
source /cvmfs/sbnd.opensciencegrid.org/products/sbnd/setup_sbnd.sh > /dev/null 2>&1
setup sbndcode v10_26_00 -q e26:prof || exit 2
S=$(cd $(dirname $0) && pwd); export FHICL_FILE_PATH=$S:$FHICL_FILE_PATH; mkdir -p $WD; cd $WD
# steering: header line, then per source: x y z (cm) T sx sy sz sT P(eV) sP N
{ echo "# x y z T sigx sigy sigz sigT P sigP N  (LightSource file mode)"
  grep -v '^#' $SRC | awk -v n=$NPH 'NF>=5{printf "%.4f %.4f %.4f 0 0 0 0 0 %s 0 %d\n", $1/10, $2/10, $3/10, $5, n}'; } > steering.txt
NS=$(grep -vc '^#' steering.txt)
cat > gen.fcl <<EOT
#include "ls_gen.fcl"
physics.producers.generator.Seed: $SEED
source.firstRun: 1
source.firstSubRun: $SEED
EOT
cat > g4.fcl <<EOT
#include "ls_g4.fcl"
physics.producers.largeant.seed: $(( SEED % 900000000 + 1 ))
EOT
/usr/bin/time -v lar -c gen.fcl -n $(( NS * K )) -o gen.root > gen.log 2>&1; echo "gen rc $?"; grep -E "Elapsed|User time" gen.log
/usr/bin/time -v lar -c g4.fcl -s gen.root > g4.log 2>&1; echo "g4 rc $?"; grep -E "Elapsed|User time|Maximum resident" g4.log
grep -ciE "polariz" g4.log; grep -iE "polariz" g4.log | head -2
gzip -f DumpSimPhotons.log; rm -f gen.root
ls -la
