# 12-10 남은 것 해결: L5(R34~R36 과 나란히), L4 + R37 + C10 10u(USB 쪽), C28(U1 바로 옆), U2 GND 새는 길 막기. 한 번만 돌림
# Usage: KiCad python fix_rest.py <board.kicad_pcb> <carrier.net>
import pcbnew, sys, re
MM, TO = pcbnew.FromMM, pcbnew.ToMM; O = 50.0; V = lambda x, y: pcbnew.VECTOR2I(MM(O + x), MM(O + y)); F, B = pcbnew.F_Cu, pcbnew.B_Cu; KFP = 'C:/Program Files/KiCad/10.0/share/kicad/footprints'
b = pcbnew.LoadBoard(sys.argv[1]); assert b.FindFootprintByReference('L5') is None
s = open(sys.argv[2], encoding='utf-8').read(); path = {}
for k in re.split(r'\n\t\t\(comp\n', s[s.index('(components'):s.index('(nets')])[1:]:
    path[re.search(r'\(ref "([^"]+)"\)', k)[1]] = re.search(r'\(tstamps "(/[^"]*)"\)', k)[1] + re.search(r'\n\t\t\t\(tstamps "([^"]+)"\)', k)[1]
new = {}
for n in ('/U4_VIN1', 'Net-(C10-Pad1)'): new[n] = pcbnew.NETINFO_ITEM(b, n); b.Add(new[n])
net = lambda n: new.get(n) or b.FindNet(n); T0 = list(b.GetTracks()); oldc10 = b.FindFootprintByReference('C10')
V1, V2, LIM, BK, C10N = '/U4_VIN1', '/U4_VIN2', '/USB_5V_LIM', '/12V_BK', 'Net-(C10-Pad1)'
for r, val, lib, name, mpn, x, y, rot, n1, n2 in (
    ('L4', '2.2u 3A', 'Inductor_SMD', 'L_Sunlord_SWPA4030S', 'Magnetsyc NR4030S2R2MT (LCSC C28642351)', 19.35, 5.5, 0, LIM, V1),
    ('R37', '1', 'Resistor_SMD', 'R_0603_1608Metric', 'UNI-ROYAL 0603WAF100KT5E (LCSC C22936 basic)', 23.4, 6.5, 0, V1, C10N),
    ('C10', '10u 10V', 'Capacitor_SMD', 'C_0805_2012Metric', 'Murata GRM21BR71A106KA73L', 25.2, 4.5, 0, C10N, 'GND'),
    ('L5', '4.7u 3A', 'Inductor_SMD', 'L_Sunlord_SWPA5040S', 'TAI-TECH HPC5040NF-4R7M (LCSC C357070)', 36.0, 3.2, 0, V2, '+5V'),
    ('C28', '100n 50V', 'Capacitor_SMD', 'C_0603_1608Metric', b.FindFootprintByReference('C25').GetFieldText('MPN'), 78.0, 8.5, 180, BK, 'GND')):
    f = pcbnew.FootprintLoad('%s/%s.pretty' % (KFP, lib), name); f.SetReference(r); f.SetValue(val); f.SetFPID(pcbnew.LIB_ID(lib, name)); f.SetExcludedFromBOM(False)
    f.SetField('MPN', mpn); f.GetField('MPN').SetVisible(False); f.SetPosition(V(x, y)); f.SetOrientationDegrees(rot)
    q = f.Reference(); q.SetLayer(pcbnew.F_Fab); q.SetTextSize(pcbnew.VECTOR2I(MM(.5), MM(.5))); q.SetTextThickness(MM(.08)); q.SetPosition(f.GetPosition())
    for p in f.Pads(): p.SetNet(net(n1 if p.GetNumber() == '1' else n2))
    b.Add(f)
for p in b.FindFootprintByReference('U4').Pads():
    if p.GetNetname() == LIM: p.SetNet(net(V1))
b.FindFootprintByReference('C2').SetPosition(V(76.65, 6.45)); b.FindFootprintByReference('C27').SetPosition(V(76.65, 3.95))
def trk(n, l, w, pts):
    for a, c in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b); t.SetStart(V(*a)); t.SetEnd(V(*c)); t.SetWidth(MM(w)); t.SetLayer(l); t.SetNet(net(n)); t.SetLocked(True); b.Add(t)
def via(n, x, y, d=.6, h=.3):
    v = pcbnew.PCB_VIA(b); v.SetPosition(V(x, y)); v.SetWidth(MM(d)); v.SetDrill(MM(h)); v.SetNet(net(n)); v.SetLocked(True); b.Add(v)
# U1: C28 가 핀 바로 위, C2 · C27 은 그 위로
trk(BK, F, 1.0, [(79.9, 3.95), (78.12, 3.95), (78.12, 6.45)]); trk(BK, F, .8, [(78.12, 6.45), (78.775, 7.4), (78.775, 8.5)]); trk(BK, F, .6, [(78.775, 8.5), (79.14, 10.05)]); trk(BK, F, .3, [(79.14, 10.05), (79.14, 11.0)])
trk('GND', F, 1.0, [(75.17, 3.95), (75.17, 6.45)]); trk('GND', F, .6, [(75.17, 6.45), (77.225, 8.5), (76.86, 10.05)])
# USB 쪽
trk(LIM, F, .8, [(17.83, 8.39), (17.85, 5.5)]); trk(LIM, F, .25, [(17.0, 11.77), (17.0, 12.6), (19.4, 15.0), (20.17, 15.0)]); trk(V1, F, .8, [(20.85, 5.5), (20.85, 9.11), (22.34, 10.6)]); trk(V1, F, .6, [(20.85, 6.5), (22.58, 6.5)]); trk(C10N, F, .6, [(24.23, 6.5), (24.25, 4.5)]); trk('GND', F, .6, [(26.15, 4.5), (26.45, 6.45)])
# L5: +5V 는 오른쪽, U4 쪽은 뒷면으로
via('+5V', 39.6, 7.86, .8, .4); trk('+5V', F, 1.0, [(39.6, 7.86), (39.6, 4.95), (37.85, 3.2)]); trk(V2, F, 1.0, [(34.15, 3.2), (30.0, 3.2)]); via(V2, 30.0, 3.2, .8, .4); trk(V2, B, .8, [(30.0, 3.2), (30.0, 11.05)]); via(V2, 30.0, 11.05, .8, .4); trk(V2, F, .6, [(30.0, 11.05), (30.0, 10.2)])
# U2 GND 핀은 칩 밑 -> C25 · C6 으로만: 왼쪽과 C26 쪽 앞면 GND 구리를 막아 스위칭 전류가 뒷면 GND 로 새지 않게
for x0, y0, x1, y1 in ((48.6, 10.4, 50.2, 11.5), (50.9, 12.6, 52.8, 14.4)):
    z = pcbnew.ZONE(b); z.SetIsRuleArea(True); z.SetDoNotAllowZoneFills(True); z.SetDoNotAllowTracks(False); z.SetDoNotAllowVias(False); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False); z.SetLayer(pcbnew.F_Cu); o = z.Outline(); o.NewOutline()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)): o.Append(MM(O + x), MM(O + y))
    b.Add(z)
for g in b.GetFootprints(): g.SetPath(pcbnew.KIID_PATH(path[g.GetReference()]))
n = 0; near = lambda q, x, y: abs(q[0] - x) + abs(q[1] - y) < .06
for t in T0:
    q = [TO(v) - O for v in (t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y)]; v = t.GetClass() == 'PCB_VIA'; nm, l = t.GetNetname(), t.GetLayer(); x0, x1, y0, y1 = min(q[0], q[2]), max(q[0], q[2]), min(q[1], q[3]), max(q[1], q[3]); d = nm == BK
    if nm == LIM:
        d = (near(q, 20.22, 8.49) or near(q[2:], 20.22, 8.49) or near(q, 20.22, 6.0) or near(q, 20.17, 14.89) or near(q, 20.17, 15.0) or near(q, 23.23, 11.83))
        if not d and x0 > 20.1: t.SetNet(net(V1))
    if nm == 'GND' and v: d = near(q, 75.2, 7.4)
    if nm == 'GND' and not v: d = (l == F and 75 < x0 and x1 < 77 and y1 < 10.2) or (l == F and 21.7 < x0 and x1 < 24.3 and y1 < 9.6) or (l == B and 25 < x0 and x1 < 37.5 and 10 < y0 and y1 < 10.8)
    if d: b.Remove(t); n += 1
b.Remove(oldc10); print('뺀 것', n); b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(sys.argv[1], b)
