#!/usr/bin/env bash
# Invoked from a detached process; writes completion status even on build failure.
set -e
project_dir="$1"
algorithm="$2"
work_dir="$3"
result_file="$4"
trap 'build_exit=$?; printf "%s\n" "$build_exit" > "$result_file"' EXIT
source /home/2026.1/Vivado/settings64.sh
cd "$work_dir"
vivado -mode batch -nojournal -nolog -source "$project_dir/fpga/build.tcl" -tclargs "$algorithm" "$work_dir"
