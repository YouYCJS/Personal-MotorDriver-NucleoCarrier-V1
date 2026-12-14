#!/bin/bash
# 받침판 V1 PCB 전체: 회로도 -> 넷리스트 -> 배치 -> Freerouting -> 선 넣기 -> GND 비아 -> DRC
set -e
H="$(cd "$(dirname "$0")" && pwd)"; cd "$H/../KiCad"
K="/c/Program Files/KiCad/10.0/bin/kicad-cli.exe"; P="/c/Program Files/KiCad/10.0/bin/python.exe"
J=/c/Users/hamst/Documents/KiCad/10.0/3rdparty/plugins/app_freerouting_kicad-plugin/jar/freerouting-2.6.0.jar
python "$H/make_carrier.py"
"$K" sch export netlist -o carrier.net Nucleo_Carrier_V1.kicad_sch >/dev/null
"$P" "$H/make_pcb.py" | head -1
"$P" "$H/export_dsn.py" Nucleo_Carrier_V1.kicad_pcb carrier.dsn
java -jar "$(cygpath -w $J)" -de carrier.dsn -do carrier.ses -mp 40 --gui.enabled=false > fr.log 2>&1
grep -o "incomplete connections [0-9]* -> [0-9]*, clearance violations [0-9]* -> [0-9]*" fr.log | tail -1
"$P" "$H/ses_add.py" Nucleo_Carrier_V1.kicad_pcb carrier.ses
"$P" "$H/widen_usb.py" Nucleo_Carrier_V1.kicad_pcb
"$P" "$H/stitch.py" Nucleo_Carrier_V1.kicad_pcb
"$K" pcb drc --schematic-parity -o drc.rpt Nucleo_Carrier_V1.kicad_pcb | tail -1
grep "^\[" drc.rpt | sed 's/\].*/]/' | sort | uniq -c
