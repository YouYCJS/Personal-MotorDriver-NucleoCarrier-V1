# 받침판 V1 PCB step 2a: Specctra DSN for Freerouting. GND 존은 DSN 에서 빼서 GND 도 선으로 잇게 함 (2층이라 존만 믿으면 섬이 생김)
# Usage: KiCad python export_dsn.py <board.kicad_pcb> <out.dsn>
import pcbnew, sys, re
b = pcbnew.LoadBoard(sys.argv[1])
for t in b.GetTracks():
    t.SetLocked(True)
pcbnew.ExportSpecctraDSN(b, sys.argv[2])
s = open(sys.argv[2], encoding='utf-8').read()
n = 0
while True:
    i = s.find('(plane GND ')
    if i < 0:
        break
    d, j = 0, i
    while True:
        c = s[j]
        d += (c == '(') - (c == ')')
        j += 1
        if d == 0:
            break
    s = s[:i] + s[j:]
    n += 1
open(sys.argv[2], 'w', encoding='utf-8').write(s)
print('removed GND planes', n, '| classes:', re.findall(r'\(class (\S+)', s)[:5], re.findall(r'\(width ([\d.]+)\)', s)[:5])
