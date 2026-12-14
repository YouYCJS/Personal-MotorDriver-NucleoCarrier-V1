# 12-10 30번 시뮬 뒤: U4 VIN2 앞에 1옴 x3 나란히(R34~R36, 0.33옴) = USB 뽑을 때 순간 전류 줄임, U2 칩 쪽 GND 비아 2개 빼기 = 뒷면 GND 를 흔드는 전류 줄임. 한 번만 돌림
# Usage: KiCad python fix_u4.py <board.kicad_pcb> <carrier.net>
import pcbnew, sys, re
MM, TO = pcbnew.FromMM, pcbnew.ToMM; O = 50.0; V = lambda x, y: pcbnew.VECTOR2I(MM(O + x), MM(O + y)); F, B = pcbnew.F_Cu, pcbnew.B_Cu; KFP = 'C:/Program Files/KiCad/10.0/share/kicad/footprints'
b = pcbnew.LoadBoard(sys.argv[1]); assert b.FindFootprintByReference('R34') is None
s = open(sys.argv[2], encoding='utf-8').read(); path = {}
for k in re.split(r'\n\t\t\(comp\n', s[s.index('(components'):s.index('(nets')])[1:]:
    path[re.search(r'\(ref "([^"]+)"\)', k)[1]] = re.search(r'\(tstamps "(/[^"]*)"\)', k)[1] + re.search(r'\n\t\t\t\(tstamps "([^"]+)"\)', k)[1]
VN = '/U4_VIN2'; vn = pcbnew.NETINFO_ITEM(b, VN); b.Add(vn); net = lambda n: vn if n == VN else b.FindNet(n); T0 = list(b.GetTracks())
for r, x in (('R34', 27.2), ('R35', 28.7), ('R36', 30.2)):
    f = pcbnew.FootprintLoad(KFP + '/Resistor_SMD.pretty', 'R_0603_1608Metric'); f.SetReference(r); f.SetValue('1'); f.SetFPID(pcbnew.LIB_ID('Resistor_SMD', 'R_0603_1608Metric')); f.SetExcludedFromBOM(False)
    f.SetField('MPN', 'UNI-ROYAL 0603WAF100KT5E (LCSC C22936 basic)'); f.GetField('MPN').SetVisible(False); f.SetPosition(V(x, 9.2)); f.SetOrientationDegrees(90)
    q = f.Reference(); q.SetLayer(pcbnew.F_Fab); q.SetTextSize(pcbnew.VECTOR2I(MM(.5), MM(.5))); q.SetTextThickness(MM(.08)); q.SetPosition(f.GetPosition())
    for p in f.Pads(): p.SetNet(net('+5V' if p.GetNumber() == '2' else VN))
    b.Add(f)
for p in b.FindFootprintByReference('U4').Pads():
    if p.GetNumber() == '6': p.SetNet(vn)
b.FindFootprintByReference('C13').Reference().SetPosition(V(30.65, 12.3))
def trk(n, l, w, pts):
    for a, c in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b); t.SetStart(V(*a)); t.SetEnd(V(*c)); t.SetWidth(MM(w)); t.SetLayer(l); t.SetNet(net(n)); t.SetLocked(True); b.Add(t)
def via(n, x, y, d=.6, h=.3):
    v = pcbnew.PCB_VIA(b); v.SetPosition(V(x, y)); v.SetWidth(MM(d)); v.SetDrill(MM(h)); v.SetNet(net(n)); v.SetLocked(True); b.Add(v)
via('+5V', 31.2, 7.86, .8, .4); trk('+5V', B, .5, [(50.86, 7.86), (31.2, 7.86)]); trk('+5V', F, .6, [(31.2, 7.86), (30.9, 8.16), (27.2, 8.16)]); trk('+5V', F, .5, [(28.22, 6.0), (28.22, 8.16)])
trk(VN, F, .6, [(30.2, 10.2), (27.2, 10.2)]); trk(VN, F, .4, [(27.2, 10.2), (27.2, 10.58), (26.53, 11.25)]); trk(VN, F, .25, [(26.53, 11.25), (25.74, 11.25)]); via('GND', 29.0, 11.9); via('GND', 33.2, 6.5); via('GND', 31.2, 5.9)
for g in b.GetFootprints(): g.SetPath(pcbnew.KIID_PATH(path[g.GetReference()]))
n = 0
for t in T0:
    q = [TO(v) - O for v in (t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y)]; at = lambda x, y: abs(q[0] - x) + abs(q[1] - y) < .06 or abs(q[2] - x) + abs(q[3] - y) < .06
    old = t.GetNetname() == 'GND' and t.GetClass() != 'PCB_VIA' and t.GetLayer() == F and 29.3 < min(q[0], q[2]) and max(q[0], q[2]) < 35.1 and 5.9 < min(q[1], q[3]) and max(q[1], q[3]) < 14.1
    if old or (t.GetNetname() == '+5V' and max(q[0], q[2]) < 30) or (t.GetNetname() == '+5V' and at(29.67, 7.86)) or (t.GetNetname() == 'GND' and (at(49.3, 10.0) or (t.GetClass() == 'PCB_VIA' and (at(52.0, 11.0) or at(29.78, 10.14))))): b.Remove(t); n += 1
print('뺀 것', n); b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(sys.argv[1], b)
