# 12-10: 이미 배선된 판에서 U2(3.3V) 전원 고리 줄이기 + 스너버 자리 + C27(12V 10u) 넣기. 한 번만 돌림 (make_pcb.py 에는 이미 들어 있음)
# Usage: KiCad python fix_u2.py <board.kicad_pcb> <carrier.net>
import pcbnew, sys, re
MM, TO = pcbnew.FromMM, pcbnew.ToMM; O = 50.0; V = lambda x, y: pcbnew.VECTOR2I(MM(O + x), MM(O + y)); KFP = r'C:\Program Files\KiCad\10.0\share\kicad\footprints'
b = pcbnew.LoadBoard(sys.argv[1]); assert b.FindFootprintByReference('C25') is None
s = open(sys.argv[2], encoding='utf-8').read(); path = {}
for k in re.split(r'\n\t\t\(comp\n', s[s.index('(components'):s.index('(nets')])[1:]:
    path[re.search(r'\(ref "([^"]+)"\)', k)[1]] = re.search(r'\(tstamps "(/[^"]*)"\)', k)[1] + re.search(r'\n\t\t\t\(tstamps "([^"]+)"\)', k)[1]
sn = pcbnew.NETINFO_ITEM(b, 'Net-(C26-Pad1)'); b.Add(sn); net = lambda n: sn if n == 'Net-(C26-Pad1)' else b.FindNet(n)
SW, SN = 'Net-(U2-SW)', 'Net-(C26-Pad1)'
# 부품
def fab(f):
    r = f.Reference(); r.SetLayer(pcbnew.F_Fab); r.SetTextSize(pcbnew.VECTOR2I(MM(.5), MM(.5))); r.SetTextThickness(MM(.08)); r.SetPosition(f.GetPosition())
for r, val, lib, fpn, x, y, rot, nets, mpn, dnp in (
        ('C25', '100n 50V', 'Capacitor_SMD', 'C_0603_1608Metric', 55.0, 11.175, 90, ('+5V', 'GND'), 'Murata GRM188R71H104KA93D', 0),
        ('C26', '470p 50V', 'Capacitor_SMD', 'C_0603_1608Metric', 51.6, 14.3, 90, (SN, 'GND'), '', 1),
        ('R33', '4.7', 'Resistor_SMD', 'R_0603_1608Metric', 50.0, 14.3, 270, (SW, SN), '', 1),
        ('C27', '10u 25V', 'Capacitor_SMD', 'C_1206_3216Metric', 76.65, 4.95, 180, ('/12V_BK', 'GND'), 'Samsung CL31A106KBHNNNE (LCSC C13585 basic)', 0)):
    f = pcbnew.FootprintLoad(KFP + '/' + lib + '.pretty', fpn); f.SetReference(r); f.SetValue(val); f.SetFPID(pcbnew.LIB_ID(lib, fpn)); f.SetExcludedFromBOM(False); f.SetDNP(bool(dnp))
    if mpn: f.SetField('MPN', mpn); f.GetField('MPN').SetVisible(False)
    f.SetPosition(V(x, y)); f.SetOrientationDegrees(rot); fab(f)
    for p in f.Pads():
        p.SetNet(net(nets[int(p.GetNumber()) - 1]))
        if p.GetNetname() == 'GND': p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    b.Add(f)
c6 = b.FindFootprintByReference('C6'); c6.SetPosition(V(57.0, 11.4)); c6.SetOrientationDegrees(90); fab(c6)
def trk(nn, w, pts):
    for a, c in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b); t.SetStart(V(*a)); t.SetEnd(V(*c)); t.SetWidth(MM(w)); t.SetLayer(pcbnew.F_Cu); t.SetNet(net(nn)); t.SetLocked(True); b.Add(t)
def via(x, y):
    v = pcbnew.PCB_VIA(b); v.SetPosition(V(x, y)); v.SetWidth(MM(.6)); v.SetDrill(MM(.3)); v.SetNet(net('GND')); v.SetLocked(True); b.Add(v)
trk('+5V', 1.0, [(68.95, 11.0), (60.2, 11.0), (58.85, 12.35), (55.4, 12.35)]); trk('+5V', .6, [(55.4, 12.35), (55.0, 11.95), (53.14, 11.95)])
trk('+5V', 1.0, [(60.2, 11.0), (60.2, 3.0), (50.86, 3.0), (50.86, 7.86)])               # U4 · EN 으로 가는 5V: 전에는 칩 밑으로 지나가 GND 길을 막았음
trk('GND', .6, [(50.86, 11.0), (54.0, 11.0), (54.6, 10.4), (57.0, 10.45)]); trk('GND', .4, [(52.0, 11.0), (52.0, 13.1)])
trk(SW, .5, [(50.0, 11.95), (50.0, 13.475)]); trk(SN, .4, [(50.0, 15.125), (51.6, 15.075)])
trk('/12V_BK', 1.0, [(78.125, 5.2), (79.48, 5.2)]); trk('GND', 1.0, [(75.175, 4.95), (75.2, 7.4)])
for xy in ((52.0, 11.0), (55.6, 9.4), (57.0, 9.3), (58.4, 10.4), (73.9, 4.5), (73.9, 5.5)): via(*xy)
for g in b.GetFootprints(): g.SetPath(pcbnew.KIID_PATH(path[g.GetReference()]))
# 지울 것 (지우고 나면 pcbnew 파이썬이 풋프린트를 못 불러와서 맨 뒤에 둠)
kill = [('+5V', q) for q in ((68.95, 11, 54.6, 11), (54.6, 11, 54.6, 11.95), (54.6, 11.95, 53.14, 11.95), (53.14, 11.95, 52.95, 12.8), (52.95, 12.8, 52.95, 14.3), (51.45, 10.05, 53.14, 11.73), (53.14, 11.73, 53.14, 11.95))] + \
       [('GND', q) for q in ((51.05, 15.75, 51.05, 14.3), (51.05, 15.3, 51.05, 15.75), (51.05, 15.75, 51.05, 15.75))]
n = 0
for t in list(b.GetTracks()):
    q = [TO(v) - O for v in (t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y)]
    for nn, k in kill:
        if t.GetNetname() == nn and max(abs(u - v) for u, v in zip(q, k)) < .012: b.Remove(t); n += 1; break
assert n == len(kill), n
b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(sys.argv[1], b)
