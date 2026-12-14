# 12-10: 이미 배선된 판에 L3(12V 노이즈 거르개)만 넣기. 나머지 배선은 그대로. 한 번만 돌림 (판을 새로 만들 때는 make_pcb.py 에 이미 들어 있음)
# Usage: KiCad python add_l3.py <board.kicad_pcb> <carrier.net>
import pcbnew, sys, re, json
MM, TO = pcbnew.FromMM, pcbnew.ToMM; O = 50.0; V = lambda x, y: pcbnew.VECTOR2I(MM(O + x), MM(O + y))
b = pcbnew.LoadBoard(sys.argv[1]); assert b.FindFootprintByReference('L3') is None
s = open(sys.argv[2], encoding='utf-8').read(); cs = s[s.index('(components'):s.index('(nets')]; path = {}
for k in re.split(r'\n\t\t\(comp\n', cs)[1:]:
    path[re.search(r'\(ref "([^"]+)"\)', k)[1]] = re.search(r'\(tstamps "(/[^"]*)"\)', k)[1] + re.search(r'\n\t\t\t\(tstamps "([^"]+)"\)', k)[1]
nc = b.FindNet('/12V_C'); nb = pcbnew.NETINFO_ITEM(b, '/12V_BK'); b.Add(nb)
f = pcbnew.FootprintLoad(r'C:\Program Files\KiCad\10.0\share\kicad\footprints\Inductor_SMD.pretty', 'L_Sunlord_SWPA4030S')
f.SetReference('L3'); f.SetValue('2.2u 3A'); f.SetFPID(pcbnew.LIB_ID('Inductor_SMD', 'L_Sunlord_SWPA4030S')); f.SetField('MPN', 'Magnetsyc NR4030S2R2MT (LCSC C28642351)'); f.GetField('MPN').SetVisible(False)
f.SetExcludedFromBOM(False); f.SetPosition(V(81.4, 3.95)); f.SetOrientationDegrees(180)
for p in f.Pads(): p.SetNet(nc if p.GetNumber() == '1' else nb)
b.Add(f)
for r, n in (('C2', '1'), ('U1', '2'), ('U1', '3')):
    for p in b.FindFootprintByReference(r).Pads():
        if p.GetNumber() == n: assert p.GetNetname() == '/12V_C'; p.SetNet(nb)
for t in list(b.GetTracks()):
    if t.GetNetname() != '/12V_C': continue
    q = [round(TO(v) - O, 2) for v in (t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y)]
    if q == [85.8, 7.4, 79.48, 7.4]: b.Remove(t)
    elif max(q[0], q[2]) < 80: t.SetNet(nb)
def trk(n, pts):
    for a, c in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b); t.SetStart(V(*a)); t.SetEnd(V(*c)); t.SetWidth(MM(1.0)); t.SetLayer(pcbnew.F_Cu); t.SetNet(n); t.SetLocked(True); b.Add(t)
trk(nc, [(85.8, 4.4), (82.59, 4.4)]); trk(nb, [(80.21, 4.4), (79.48, 5.2), (79.48, 7.4)])
for g in b.GetFootprints(): g.SetPath(pcbnew.KIID_PATH(path[g.GetReference()]))      # 회로도를 새로 만들면 부품 고유번호가 바뀜
b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(sys.argv[1], b)
