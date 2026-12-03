#!/bin/sh
set -eu
if [ "$#" -ne 4 ]; then
    echo "Usage: run.sh REPO ROUTED_NETLIST TYPICAL_LIBERTY NEW_WORKDIR" >&2
    exit 2
fi
scripts=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
repo=$(realpath "$1")
netlist=$(realpath "$2")
liberty=$(realpath "$3")
work=$4
mkdir "$work"
cp "$repo"/src/project.v "$repo"/src/spi_ram_byte.v "$work"
cp "$netlist" "$work/tt_um_bovi_flipjump.nl.v"
ln -s "$liberty" "$work/cells.lib"
cp "$scripts/extract.ys" "$scripts/prove.ys" "$work/"
cd "$work"
sha256sum project.v spi_ram_byte.v tt_um_bovi_flipjump.nl.v cells.lib > inputs.sha256
yosys -Q -ql extract.log extract.ys
python3 "$scripts/build_miter.py"
yosys -Q -ql proof.log prove.ys
test -s read-cover.vcd
grep 'SAT proof finished\|SAT solving finished' proof.log
