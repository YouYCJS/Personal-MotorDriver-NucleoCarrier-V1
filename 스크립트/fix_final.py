# 12-10 최종 점검: 나사 자리(반지름 3.5)에서 선 치우기 + 금지 구역, 저항 패드 옆 비아 띄우기, R3/R4 47k/15k. 한 번만 돌림
# Usage: KiCad python fix_final.py <board.kicad_pcb> <carrier.net>
import pcbnew, sys, re, math
MM, TO = pcbnew.FromMM, pcbnew.ToMM; O = 50.0; V = lambda x, y: pcbnew.VECTOR2I(MM(O + x), MM(O + y)); F, B = pcbnew.F_Cu, pcbnew.B_Cu
b = pcbnew.LoadBoard(sys.argv[1]); assert b.FindFootprintByReference('R3').GetValue() == '33K'
s = open(sys.argv[2], encoding='utf-8').read(); path = {}
for k in re.split(r'\n\t\t\(comp\n', s[s.index('(components'):s.index('(nets')])[1:]:
    path[re.search(r'\(ref "([^"]+)"\)', k)[1]] = re.search(r'\(tstamps "(/[^"]*)"\)', k)[1] + re.search(r'\n\t\t\t\(tstamps "([^"]+)"\)', k)[1]
T0 = list(b.GetTracks()); Q = lambda t: [TO(v) - O for v in (t.GetStart().x, t.GetStart().y, t.GetEnd().x, t.GetEnd().y)]
def find(net, q):
    r = [t for t in T0 if t.GetNetname() == net and min(max(abs(u - v) for u, v in zip(Q(t), w)) for w in (q, q[2:] + q[:2])) < .012]; assert len(r) == 1, (net, q, len(r)); return r[0]
def trk(net, layer, pts, w=.25):
    for a, c in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b); t.SetStart(V(*a)); t.SetEnd(V(*c)); t.SetWidth(MM(w)); t.SetLayer(layer); t.SetNet(b.FindNet(net)); b.Add(t)
kill = []
def re_(net, q, layer, pts, w=.25): kill.append(find(net, q)); trk(net, layer, pts, w)
# H5 · H6 (뒷면 IO_PD1 · IO_PD0, 앞면 PWM_SB_RL · RH)
re_('/IO_PD1', [15.725, 114.921, 5.516, 114.921], B, [(5.516, 114.921), (8.4, 114.921), (9.621, 113.7), (14.504, 113.7), (15.725, 114.921)])
re_('/IO_PD0', [14.039, 122.637, 8.863, 117.461], B, [(7.911, 117.461), (13.087, 122.637)]); re_('/IO_PD0', [8.863, 117.461, 5.516, 117.461], B, [(5.516, 117.461), (7.911, 117.461)])
re_('/IO_PD0', [75.46, 122.637, 14.039, 122.637], B, [(13.087, 122.637), (75.46, 122.637)])
re_('/IO_PD1', [76.652, 120.112, 20.916, 120.112], B, [(20.916, 120.112), (54.5, 120.112), (55.6, 121.212), (61.5, 121.212), (62.6, 120.112), (76.652, 120.112)])
re_('/PWM_SB_RH', [62.674, 96.431, 62.674, 125.508], F, [(62.674, 96.431), (62.674, 112.1), (63.052, 112.478), (63.052, 122.4), (62.674, 122.778), (62.674, 125.508)])
# H9 (앞면 I_SB · PWM_SB_RL · RH, 뒷면 USB_5V)
re_('/I_SB', [57.421, 77.899, 57.421, 29.537], F, [(57.421, 77.899), (57.421, 47.2), (56.4, 46.179), (56.4, 38.9), (57.421, 37.879), (57.421, 29.537)])
re_('/PWM_SB_RL', [62.222, 43.513, 62.222, 125.932], F, [(62.55, 36.4), (62.55, 37.9), (63.76, 39.11), (63.76, 43.3), (62.6, 46.0), (62.222, 46.378), (62.222, 112.5), (62.6, 112.878), (62.6, 122.0), (62.222, 122.378), (62.222, 125.932)])
for q in ([62.903, 42.832, 62.222, 43.513], [62.903, 40.076, 62.903, 42.832]): kill.append(find('/PWM_SB_RL', q))
re_('/PWM_SB_RL', [62.903, 40.076, 70.874, 32.105], B, [(70.874, 32.105), (66.579, 36.4), (62.55, 36.4)]); find('/PWM_SB_RL', [62.903, 40.076] * 2).SetPosition(V(62.55, 36.4))
re_('/PWM_SB_RH', [63.53, 32.258, 63.53, 95.575], F, [(63.53, 32.258), (63.53, 38.1), (64.25, 38.82), (64.25, 43.6), (64.02, 44.0), (64.02, 44.6), (63.53, 45.09), (63.53, 95.575)])
for t in T0:
    q = Q(t)
    if t.GetNetname() == '/USB_5V' and t.GetLayer() == B and t.GetClass() != 'PCB_VIA' and min(q[0], q[2]) > 43 and min(q[1], q[3]) < 43.95: kill.append(t)
kill.append(find('/USB_5V', [12.57, 9.259, 43.279, 39.969]))
trk('/USB_5V', B, [(12.57, 9.259), (41.711, 38.4), (61.6, 38.4), (66.476, 43.276)], .8); trk('/USB_5V', B, [(66.476, 43.276), (66.476, 44.204)], .4)
# 저항 패드에 바짝 붙은 비아 (납이 구멍으로 새지 않게)
for (x, y), (u, v) in (((90.57, 39.605), (90.42, 39.755)), ((90.57, 34.605), (90.42, 34.605)), ((90.57, 32.105), (90.42, 32.105)), ((91.77, 47.095), (91.87, 47.095)), ((91.739, 37.119), (91.8, 37.119))):
    for t in T0:
        q = Q(t); n = abs(q[0] - x) + abs(q[1] - y) < .02, abs(q[2] - x) + abs(q[3] - y) < .02
        if t.GetClass() == 'PCB_VIA':
            if n[0]: t.SetPosition(V(u, v))
        else:
            if n[0]: t.SetStart(V(u, v))
            if n[1]: t.SetEnd(V(u, v))
# GND 이음 비아 가운데 나사 자리 안이거나 새 길과 만나는 것 빼기
for x, y in ((6.45, 6.45), (46.45, 96.45), (56.45, 116.45), (61.45, 116.45), (106.45, 1.45), (56.45, 41.45), (56.45, 46.45), (56.45, 121.45), (61.45, 121.45), (11.45, 121.45)): kill.append(find('GND', [x, y, x, y]))
# 금지 구역
for f in b.GetFootprints():
    if f.GetReference()[0] != 'H': continue
    c = f.GetPosition(); z = pcbnew.ZONE(b); z.SetIsRuleArea(True); z.SetDoNotAllowTracks(True); z.SetDoNotAllowVias(True); z.SetDoNotAllowPads(False); z.SetDoNotAllowZoneFills(False); z.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET(); ls.AddLayer(F); ls.AddLayer(B); z.SetLayerSet(ls); z.SetZoneName('SCREW_' + f.GetReference()); o = z.Outline(); o.NewOutline()
    for k in range(32): o.Append(int(c.x + MM(3.5) * math.cos(k * math.pi / 16)), int(c.y + MM(3.5) * math.sin(k * math.pi / 16)))
    b.Add(z)
for r, v, m in (('R3', '47K', 'UNI-ROYAL 0603WAF4702T5E (LCSC C25819 basic)'), ('R4', '15K', 'UNI-ROYAL 0603WAF1502T5E (LCSC C22809 basic)')):
    f = b.FindFootprintByReference(r); f.SetValue(v); f.SetField('MPN', m)
for g in b.GetFootprints(): g.SetPath(pcbnew.KIID_PATH(path[g.GetReference()]))
for t in {id(t): t for t in kill}.values(): b.Remove(t)
b.BuildConnectivity(); pcbnew.ZONE_FILLER(b).Fill(b.Zones()); pcbnew.SaveBoard(sys.argv[1], b)
