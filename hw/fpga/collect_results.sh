#!/bin/bash
# Summarize the runs of run_vivado.sh into results_summary.txt (one line per
# variant and size) and pack the reports into vivado_reports.tar.gz.
#   ./collect_results.sh [OUT=vivado_out]
OUT=${1:-vivado_out}
used() { # "Used" column of a row of report_utilization (first match)
  grep -m1 -E "^\| *$2 *\|" "$1" | awk -F'|' '{gsub(/ /,"",$3); print $3}'; }
{
  echo "# $(vivado -version 2>/dev/null | head -1)"
  echo "# part xcku5p-ffvb676-2-e, out of context; fmax = 1000/(period - WNS), median of 4 runs (directives in run_vivado.sh)"
  printf "%-7s %8s %7s %6s %6s %5s %10s  %s\n" variant buckets LUT FF BRAM DSP fmax_med "fmax of the 4 runs"
  for name in vigil vigilb; do
    for aw in 9 10 11 12 13; do
      r0=$OUT/${name}_a${aw}_r0
      if [ ! -f "$r0/util.rpt" ]; then echo "$name a$aw: missing"; continue; fi
      f=$(grep -h -o 'fmax_mhz [0-9.]*' $OUT/${name}_a${aw}_r*/result.txt | awk '{print $2}' | sort -n | tr '\n' ' ')
      med=$(echo $f | awk '{n=split($0,a," "); if (n==4) print (a[2]+a[3])/2; else print "n=" n}')
      printf "%-7s %8d %7s %6s %6s %5s %10s  %s\n" $name $((2 << aw)) \
        "$(used $r0/util.rpt 'CLB LUTs\*?')" "$(used $r0/util.rpt 'CLB Registers')" \
        "$(used $r0/util.rpt 'Block RAM Tile')" "$(used $r0/util.rpt 'DSPs')" "$med" "$f"
    done
  done
} | tee results_summary.txt
tar czf vivado_reports.tar.gz $OUT/*/result.txt $OUT/*/util.rpt $OUT/*/timing.rpt results_summary.txt 2>/dev/null
echo "wrote results_summary.txt and vivado_reports.tar.gz"
