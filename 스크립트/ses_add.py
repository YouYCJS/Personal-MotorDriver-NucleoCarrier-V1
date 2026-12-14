# 받침판 V1 PCB step 2b (통합보드 ses_add.py 그대로): Freerouting SES 의 선 · 비아를 판에 넣고 존 채움
# Usage: KiCad python ses_add.py <board.kicad_pcb> <in.ses>
# (KiCad's own SES import replaces existing tracks; the SES only holds what Freerouting added, so add them directly.)
import pcbnew, sys, re, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sx import find_block
pcb, ses = sys.argv[1], sys.argv[2]
b = pcbnew.LoadBoard(pcb)
s = open(ses, encoding='utf-8').read()
res = float(re.search(r'\(resolution um (\d+)\)', s).group(1))
u = lambda v: int(round(float(v) / res * 1000))      # SES units -> nm
i = s.index('(network_out')
net_s = s[i:find_block(s, i)]
nt = nv = 0
for m in re.finditer(r'\(net ("?)([^"\n]+?)\1\s*\n', net_s):
    name = m.group(2).strip()
    blk = net_s[m.start():find_block(net_s, m.start())]
    net = b.FindNet(name)
    assert net is not None, name
    for v in re.finditer(r'\(via "Via\[\d-\d\]_(\d+):(\d+)_um" ([-\d.]+) ([-\d.]+)', blk):
        via = pcbnew.PCB_VIA(b)
        via.SetPosition(pcbnew.VECTOR2I(u(v.group(3)), -u(v.group(4))))
        via.SetWidth(int(v.group(1)) * 1000)
        via.SetDrill(int(v.group(2)) * 1000)
        via.SetNet(net)
        b.Add(via)
        nv += 1
    for w in re.finditer(r'\(path (\S+) ([\d.]+)((?:\s+[-\d.]+\s+[-\d.]+)+)\s*\)', blk):
        layer = b.GetLayerID(w.group(1))
        width = u(w.group(2))
        xy = w.group(3).split()
        pts = [(u(xy[k]), -u(xy[k + 1])) for k in range(0, len(xy), 2)]
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            t = pcbnew.PCB_TRACK(b)
            t.SetStart(pcbnew.VECTOR2I(x1, y1))
            t.SetEnd(pcbnew.VECTOR2I(x2, y2))
            t.SetWidth(width)
            t.SetLayer(layer)
            t.SetNet(net)
            b.Add(t)
            nt += 1
print('tracks', nt, 'vias', nv)
b.BuildConnectivity()
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(pcb, b)
