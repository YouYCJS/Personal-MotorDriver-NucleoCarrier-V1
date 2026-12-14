# 12-10 U5 전압 감지 칩 + USB 쪽 울림 누르기(R38 · C31, R39 · C32) + E5V 22uF 세 개(C29 · C30 · C33). R3 47K -> 15K. 한 번만 돌림. 패드 넷은 carrier.net 에서 읽음
# Usage: KiCad python fix_sup.py <board.kicad_pcb> <carrier.net>
import pcbnew, sys, re
MM, TO = pcbnew.FromMM, pcbnew.ToMM; O = 50.0; V = lambda x, y: pcbnew.VECTOR2I(MM(O + x), MM(O + y)); F, B = pcbnew.F_Cu, pcbnew.B_Cu; KFP = 'C:/Program Files/KiCad/10.0/share/kicad/footprints'
b = pcbnew.LoadBoard(sys.argv[1]); assert b.FindFootprintByReference('U5') is None; s = open(sys.argv[2], encoding='utf-8').read(); C = {}; PN = {}
for k in re.split(r'\n\t\t\(comp\n', s[s.index('(components'):s.index('(nets')])[1:]:
    g = lambda x: re.search(x, k)[1]; m = re.search(r'\(field\s+\(name "MPN"\)\s+"([^"]*)"', k) or re.search(r'\(name "MPN"\)\s*\(value "([^"]*)"', k); C[g(r'\(ref "([^"]+)"\)')] = (g(r'\(value "([^"]*)"\)'), m[1] if m else '', g(r'\(tstamps "(/[^"]*)"\)') + g(r'\n\t\t\t\(tstamps "([^"]+)"\)'))
for k in re.split(r'\n\t\t\(net\n', s[s.index('(nets'):])[1:]:
    for a, p in zip(re.findall(r'\(ref "([^"]+)"\)', k), re.findall(r'\(pin "([^"]+)"\)', k)): PN[a, p] = re.search(r'\(name "([^"]+)"\)', k)[1]
new = {}
def net(n):
    q = new.get(n) or b.FindNet(n)
    if q is None: q = new[n] = pcbnew.NETINFO_ITEM(b, n); b.Add(q)
    return q
T0 = list(b.GetTracks())
for r, lib, name, x, y, rot in (('U5', 'Package_TO_SOT_SMD', 'SOT-23', 16.0, 17.2, 180), ('R38', 'Resistor_SMD', 'R_0603_1608Metric', 12.3, 14.9, 180), ('C31', 'Capacitor_SMD', 'C_0805_2012Metric', 11.47, 17.5, 270),
                             ('R39', 'Resistor_SMD', 'R_0603_1608Metric', 14.9, 4.0, 180), ('C32', 'Capacitor_SMD', 'C_0805_2012Metric', 11.6, 4.0, 180), ('C29', 'Capacitor_SMD', 'C_1206_3216Metric', 33.5, 18.6, 270), ('C30', 'Capacitor_SMD', 'C_1206_3216Metric', 36.2, 18.6, 270), ('C33', 'Capacitor_SMD', 'C_1206_3216Metric', 38.9, 18.6, 270)):
    f = pcbnew.FootprintLoad('%s/%s.pretty' % (KFP, lib), name); f.SetReference(r); f.SetValue(C[r][0]); f.SetFPID(pcbnew.LIB_ID(lib, name)); f.SetExcludedFromBOM(False); f.SetField('MPN', C[r][1]); f.GetField('MPN').SetVisible(False); f.SetPosition(V(x, y)); f.SetOrientationDegrees(rot)
    q = f.Reference(); q.SetLayer(pcbnew.F_Fab); q.SetTextSize(pcbnew.VECTOR2I(MM(.5), MM(.5))); q.SetTextThickness(MM(.08)); q.SetPosition(f.GetPosition())
    b.Add(f)
for f in b.GetFootprints():
    r = f.GetReference(); f.SetPath(pcbnew.KIID_PATH(C[r][2]))
    for p in f.Pads():
        n = PN.get((r, p.GetNumber()))
        if n and n != p.GetNetname(): print(r, p.GetNumber(), p.GetNetname(), '->', n); p.SetNet(net(n))
f = b.FindFootprintByReference('R3'); f.SetValue(C['R3'][0]); f.SetField('MPN', C['R3'][1]); f.GetField('MPN').SetVisible(False)
def trk(n, l, w, pts):
    for a, c in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b); t.SetStart(V(*a)); t.SetEnd(V(*c)); t.SetWidth(MM(w)); t.SetLayer(l); t.SetNet(net(n)); t.SetLocked(True); b.Add(t)
def via(n, x, y, d=.6, h=.3):
    v = pcbnew.PCB_VIA(b); v.SetPosition(V(x, y)); v.SetWidth(MM(d)); v.SetDrill(MM(h)); v.SetNet(net(n)); v.SetLocked(True); b.Add(v)
U, E = '/USB_5V', '/NUC_E5V'
via(U, 17.3, 13.99, .8, .4); trk(U, F, .5, [(17.3, 13.99), (16.39, 14.9), (13.125, 14.9)]); trk(U, F, .3, [(15.06, 14.9), (15.06, 17.2)]); trk(PN['R38', '2'], F, .5, [(11.475, 14.9), (11.47, 16.55)])
trk('/USB_OK', F, .25, [(16.94, 16.25), (18.92, 16.25), (20.17, 15.0)]); trk('GND', F, .4, [(16.94, 18.15), (18.3, 18.15)]); via('GND', 18.3, 18.15); trk('GND', F, .5, [(11.47, 18.45), (11.47, 20.0)]); via('GND', 11.47, 20.0)
trk('/USB_5V_LIM', F, .6, [(15.725, 4.0), (17.85, 4.0)]); trk(PN['R39', '2'], F, .6, [(14.075, 4.0), (12.55, 4.0)]); trk('GND', F, .5, [(10.65, 4.0), (10.65, 2.25), (11.45, 1.45)])
trk(E, F, .8, [(32.75, 15.95), (33.5, 16.7), (33.5, 17.125), (38.9, 17.125)]); trk('GND', F, .8, [(38.9, 20.075), (38.9, 21.5)]); via('GND', 38.9, 21.5)
trk('GND', F, .8, [(33.5, 20.075), (33.5, 21.5)]); via('GND', 33.5, 21.5); trk('GND', F, .8, [(36.2, 20.075), (36.45, 21.45)])      # (36.45, 21.45) 비아는 원래 있음
n = 0; near = lambda q, x, y: abs(q[0] - x) + abs(q[1] - y) < .06
for t in T0:
    q = [TO(v) - O for v in (t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y)]; v = t.GetClass() == 'PCB_VIA'; nm = t.GetNetname(); d = False
    if v and nm == 'GND': d = any(near(q, *o) for o in ((16.45, 16.45), (11.45, 16.45), (36.45, 16.45)))
    elif nm == 'GND' and t.GetLayer() == F: d = any(near(q, *o) or near(q[2:], *o) for o in ((16.07, 14.8), (19.76, 18.48), (20.84, 18.48)))
    elif nm == '/USB_5V_LIM': d = near(q, 17.0, 12.6) or near(q[2:], 17.0, 12.6) or near(q, 19.4, 15.0)
    if d: b.Remove(t); n += 1
print('뺀 것', n); b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(sys.argv[1], b)
