#!/usr/bin/env bash
set -euo pipefail

outdir="${1:?usage: run.sh <output-directory> [netlist-directory]}"
netdir="${2:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}"

mkdir -p "$outdir"
cd "$outdir"

for netlist in "$netdir"/*.cir; do
    [ -e "$netlist" ] || continue
    name="$(basename "$netlist" .cir)"
    ngspice -b "$netlist" >"$name.log" 2>&1
    if [ ! -s "$name.dat" ]; then
        echo "ngspice produced no data for $name" >&2
        cat "$name.log" >&2
        exit 1
    fi
done
