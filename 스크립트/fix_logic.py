# 12-10 재점검: U6(+5V 감지) · Q1 · R40 · R41 = 12V 가 정상일 때만 넘어감. R3 은 USB_5V_LIM 에서, R4 100K. U3 앞 C31 · C34 22uF + R38 · R42 · R43 1옴. 한 번만 돌림
# Usage: KiCad python fix_logic.py <board.kicad_pcb> <carrier.net>
import pcbnew, sys, re
MM, TO = pcbnew.FromMM, pcbnew.ToMM; O = 50.0; V = lambda x, y: pcbnew.VECTOR2I(MM(O + x), MM(O + y)); F, B = pcbnew.F_Cu, pcbnew.B_Cu; KFP = 'C:/Program Files/KiCad/10.0/share/kicad/footprints'
b = pcbnew.LoadBoard(sys.argv[1]); assert b.FindFootprintByReference('U6') is None; s = open(sys.argv[2], encoding='utf-8').read(); C = {}; PN = {}
for k in re.split(r'\n\t\t\(comp\n', s[s.index('(components'):s.index('(nets')])[1:]:
    g = lambda x: re.search(x, k)[1]; m = re.search(r'\(field\s+\(name "MPN"\)\s+"([^"]*)"', k) or re.search(r'\(name "MPN"\)\s*\(value "([^"]*)"', k); C[g(r'\(ref "([^"]+)"\)')] = (g(r'\(value "([^"]*)"\)'), m[1] if m else '', g(r'\(tstamps "(/[^"]*)"\)') + g(r'\n\t\t\t\(tstamps "([^"]+)"\)'))
for k in re.split(r'\n\t\t\(net\n', s[s.index('(nets'):])[1:]:
    for a, p in zip(re.findall(r'\(ref "([^"]+)"\)', k), re.findall(r'\(pin "([^"]+)"\)', k)): PN[a, p] = re.search(r'\(name "([^"]+)"\)', k)[1]
new = {}
def net(n):
    q = new.get(n) or b.FindNet(n)
    if q is None: q = new[n] = pcbnew.NETINFO_ITEM(b, n); b.Add(q)
    return q
T0 = list(b.GetTracks()); dead = []
new_fp = (('U6', 'Package_TO_SOT_SMD', 'SOT-23', 29.9, 20.1, 180), ('Q1', 'Package_TO_SOT_SMD', 'SOT-23', 24.6, 15.7, 0), ('R40', 'Resistor_SMD', 'R_0603_1608Metric', 30.7, 17.54, 180), ('R41', 'Resistor_SMD', 'R_0603_1608Metric', 21.0, 17.5, 0), ('R42', 'Resistor_SMD', 'R_0603_1608Metric', 10.85, 15.1, 270), ('R43', 'Resistor_SMD', 'R_0603_1608Metric', 12.45, 15.1, 270),
          ('C31', 'Capacitor_SMD', 'C_1206_3216Metric', 9.55, 19.0, 270), ('C34', 'Capacitor_SMD', 'C_1206_3216Metric', 12.1, 19.0, 270))
old31 = b.FindFootprintByReference('C31'); old31.SetReference('C31old'); L_ = [pcbnew.FootprintLoad('%s/%s.pretty' % (KFP, a[1]), a[2]) for a in new_fp]
for f, (r, lib, name, x, y, rot) in zip(L_, new_fp):
    f.SetReference(r); f.SetValue(C[r][0]); f.SetFPID(pcbnew.LIB_ID(lib, name)); f.SetExcludedFromBOM(False); f.SetField('MPN', C[r][1]); f.GetField('MPN').SetVisible(False); f.SetPosition(V(x, y)); f.SetOrientationDegrees(rot)
    q = f.Reference(); q.SetLayer(pcbnew.F_Fab); q.SetTextSize(pcbnew.VECTOR2I(MM(.5), MM(.5))); q.SetTextThickness(MM(.08)); q.SetPosition(f.GetPosition()); b.Add(f)
q = b.FindFootprintByReference('C12').Reference(); q.SetLayer(pcbnew.F_Fab); q.SetTextSize(pcbnew.VECTOR2I(MM(.5), MM(.5))); q.SetTextThickness(MM(.08)); q.SetPosition(b.FindFootprintByReference('C12').GetPosition())
for r, x, y, rot in (('R38', 9.25, 15.1, 270), ('R4', 27.4, 14.5, 270)): f = b.FindFootprintByReference(r); f.SetPosition(V(x, y)); f.SetOrientationDegrees(rot)
for f in b.GetFootprints():
    r = f.GetReference()
    if r == 'C31old': continue
    f.SetPath(pcbnew.KIID_PATH(C[r][2]))
    if f.GetValue() != C[r][0]: print('값', r, f.GetValue(), '->', C[r][0]); f.SetValue(C[r][0]); f.SetField('MPN', C[r][1]); f.GetField('MPN').SetVisible(False)
    for p in f.Pads():
        n = PN.get((r, p.GetNumber()))
        if n and n != p.GetNetname(): print(r, p.GetNumber(), p.GetNetname(), '->', n); p.SetNet(net(n))
def trk(n, l, w, pts):
    for a, c in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b); t.SetStart(V(*a)); t.SetEnd(V(*c)); t.SetWidth(MM(w)); t.SetLayer(l); t.SetNet(net(n)); t.SetLocked(True); b.Add(t)
def via(n, x, y, d=.6, h=.3):
    v = pcbnew.PCB_VIA(b); v.SetPosition(V(x, y)); v.SetWidth(MM(d)); v.SetDrill(MM(h)); v.SetNet(net(n)); v.SetLocked(True); b.Add(v)
U, P1, OK, LM = '/USB_5V', '/U4_PR1', '/USB_OK', '/USB_5V_LIM'
# U3 앞 울림 누르기
trk(U, F, .8, [(17.3, 13.99), (17.015, 14.275), (9.25, 14.275)]); trk(U, F, .3, [(15.06, 14.275), (15.06, 17.2)]); n31 = PN['C31', '1']; trk(n31, F, .6, [(9.25, 15.925), (12.45, 15.925)])
for x in (9.55, 12.1): trk(n31, F, .8, [(x, 15.925), (x, 17.525)]); trk('GND', F, .8, [(x, 20.475), (x, 22.0)]); via('GND', x, 22.0)
# PR1
trk(LM, F, .25, [(17.0, 11.77), (17.0, 12.6), (19.4, 15.0), (20.175, 15.0)]); trk(P1, F, .25, [(21.825, 15.0), (24.26, 12.565), (24.26, 11.75)]); trk(P1, F, .25, [(24.26, 12.565), (25.37, 13.675), (25.5375, 13.675), (27.4, 13.675)]); trk(P1, F, .25, [(25.5375, 13.675), (25.5375, 15.7)])
trk('GND', F, .3, [(27.4, 15.325), (27.4, 16.4)]); via('GND', 27.4, 16.4)
trk(OK, F, .25, [(16.94, 16.25), (21.6, 16.25), (22.0, 16.65), (23.66, 16.65)]); trk(OK, F, .25, [(20.175, 16.25), (20.175, 17.5)])
# U6 - R40 - Q1
qb, o6 = PN['Q1', '1'], PN['U6', '2']; trk(qb, F, .25, [(23.3, 14.75), (23.3, 15.7)]); via(qb, 23.3, 15.7); trk(qb, B, .25, [(23.3, 15.7), (26.075, 18.475), (28.75, 18.475)]); via(qb, 28.75, 18.475); trk(qb, F, .25, [(28.75, 18.475), (29.685, 17.54), (29.875, 17.54)])
trk(o6, F, .25, [(30.8375, 19.15), (31.525, 18.4625), (31.525, 17.54)]); trk('+5V', B, .3, [(31.2, 7.86), (32.0, 8.66), (32.0, 19.4), (31.4, 20.0), (27.6, 20.0)]); via('+5V', 27.6, 20.0); trk('+5V', F, .3, [(27.6, 20.0), (28.96, 20.1)]); trk('GND', F, .4, [(30.8375, 21.05), (31.45, 21.45)])
n = 0; near = lambda q, x, y: abs(q[0] - x) + abs(q[1] - y) < .06
for t in T0:
    q = [TO(v) - O for v in (t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y)]; v = t.GetClass() == 'PCB_VIA'; nm = t.GetNetname(); d = False; e = lambda x, y: near(q, x, y) or near(q[2:], x, y)
    if nm in ('Net-(U4-PR1)', '/USB_OK', 'Net-(C31-Pad1)') : d = True
    elif v and nm == 'GND': d = any(near(q, *o) for o in ((11.47, 20.0), (11.45, 21.45)))
    elif nm == 'GND' and t.GetLayer() == F: d = e(11.47, 20.0) or e(11.47, 18.45)
    elif nm == U and t.GetLayer() == F and not v: d = e(16.39, 14.9) or e(13.125, 14.9) or e(15.06, 14.9)
    if d: b.Remove(t); n += 1
b.Remove(old31); print('뺀 것', n); b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(sys.argv[1], b)
