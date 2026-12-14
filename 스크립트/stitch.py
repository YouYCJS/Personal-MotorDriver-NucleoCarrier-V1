# 받침판 V1 PCB step 2c: GND 이음 비아 (앞 · 뒤 GND 존을 촘촘히 묶음) 후 존 다시 채움
# Usage: KiCad python stitch.py <board.kicad_pcb>   (ses_add.py 다음)
import pcbnew, sys, math
MM, TO = pcbnew.FromMM, pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1])
gnd = b.FindNet('GND')
VD, VH, CLR, STEP = 0.6, 0.3, 0.3, 5.0
bb = b.GetBoardEdgesBoundingBox()
X0, Y0, X1, Y1 = TO(bb.GetLeft()), TO(bb.GetTop()), TO(bb.GetRight()), TO(bb.GetBottom())
obst = []      # (x1, y1, x2, y2, same_net)
for f in b.GetFootprints():
    ref = f.GetReference()
    for p in f.Pads():
        r = p.GetBoundingBox()
        obst.append((TO(r.GetLeft()), TO(r.GetTop()), TO(r.GetRight()), TO(r.GetBottom()), p.GetNetname() == 'GND' and p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH))
    if ref in ('J11', 'J12', 'J7') or ref.startswith('H'):
        continue
    c = f.GetCourtyard(pcbnew.F_CrtYd)
    if c.OutlineCount():
        r = c.BBox()
        obst.append((TO(r.GetLeft()), TO(r.GetTop()), TO(r.GetRight()), TO(r.GetBottom()), False))
for d in b.GetDrawings():
    if d.GetLayer() == pcbnew.Edge_Cuts:
        r = d.GetBoundingBox()
        obst.append((TO(r.GetLeft()) - 0.5, TO(r.GetTop()) - 0.5, TO(r.GetRight()) + 0.5, TO(r.GetBottom()) + 0.5, False))
for z in b.Zones():                     # rule areas (keep-outs round the cut-outs) cover the cut-out too
    if z.GetIsRuleArea():
        r = z.GetBoundingBox()
        obst.append((TO(r.GetLeft()), TO(r.GetTop()), TO(r.GetRight()), TO(r.GetBottom()), False))
segs = []
for t in b.GetTracks():
    if t.GetClass() == 'PCB_VIA':
        p = t.GetPosition()
        segs.append(((TO(p.x), TO(p.y)), (TO(p.x), TO(p.y)), TO(t.GetWidth(pcbnew.F_Cu)) / 2, t.GetNetname() == 'GND'))
    else:
        segs.append(((TO(t.GetStart().x), TO(t.GetStart().y)), (TO(t.GetEnd().x), TO(t.GetEnd().y)), TO(t.GetWidth()) / 2, t.GetNetname() == 'GND'))


def sd(p, a, q):
    ax, ay = a; bx, by = q
    dx, dy = bx - ax, by - ay
    t = 0 if dx == dy == 0 else max(0, min(1, ((p[0] - ax) * dx + (p[1] - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy)


def ok(x, y):
    r = VD / 2
    for x1, y1, x2, y2, same in obst:
        if math.hypot(max(x1 - x, 0, x - x2), max(y1 - y, 0, y - y2)) < r + (0.2 if same else CLR):
            return False
    for a, q, hw, same in segs:
        if sd((x, y), a, q) < r + hw + (0.2 if same else CLR):
            return False
    return True


added = []
n = 0
y = Y0 + 1.5
while y <= Y1 - 1.5:
    x = X0 + 1.5
    while x <= X1 - 1.5:
        if ok(x, y):
            v = pcbnew.PCB_VIA(b)
            v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y)))
            v.SetWidth(MM(VD))
            v.SetDrill(MM(VH))
            v.SetNet(gnd)
            b.Add(v)
            added.append(v)
            segs.append(((x, y), (x, y), VD / 2, True))
            n += 1
        x += STEP
    y += STEP
b.BuildConnectivity()
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
# drop stitch vias that do not land in the GND fill on both sides (would dangle), then refill
gz = [z for z in b.Zones() if z.GetNetname() == 'GND' and not z.GetIsRuleArea()]
drop = []
for v in added:
    p = v.GetPosition()
    sides = sum(1 for z in gz for ly in (pcbnew.F_Cu, pcbnew.B_Cu) if z.IsOnLayer(ly) and z.GetFilledPolysList(ly).Contains(p))
    if sides < 2:
        drop.append(v)
for v in drop:
    b.Remove(v)
n -= len(drop)
print('dropped (one side only)', len(drop))
b.BuildConnectivity()
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(sys.argv[1], b)
print('stitch vias', n)
