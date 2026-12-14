# 제어 보드 V1 (NUCLEO-H755ZI-Q 받침판) PCB step 1 — 2026-12-09
# 판 · 자르기 · 구멍 · 부품 배치 · GND 존 · 넷클래스. 배선은 step 2 (Freerouting, route.sh)
# Run with KiCad python:  "C:\Program Files\KiCad\10.0\bin\python.exe" make_pcb.py
# 좌표: 판 왼쪽 위 = (0,0), 오른쪽 +x, 아래 +y (mm). 페이지 위치는 (OX, OY) 만큼 옮김
# Nucleo 좌표(사양서 5절, 원점 = Nucleo 왼쪽 아래, y 위로) -> 판:  X = NX + xn,  Y = NY - yn
import pcbnew, re, os, json, math
HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(os.path.dirname(HERE), 'KiCad')
PRJ = 'Nucleo_Carrier_V1'
NET = os.path.join(D, 'carrier.net')
PCB = os.path.join(D, PRJ + '.kicad_pcb')
KFP = r'C:\Program Files\KiCad\10.0\share\kicad\footprints'
MM, TO = pcbnew.FromMM, pcbnew.ToMM
OX, OY = 50.0, 50.0
BW, BH = 110.0, 135.0          # 12-09: 세로를 V3.5 와 같은 135 로. 받침판 좌표 + (88.5, 0) = V3.5 좌표 (위 · 아래 · 오른쪽 끝이 V3.5 와 맞음)
NX, NY = 1.0, 146.67           # Nucleo 왼쪽 아래 모서리 = 판 (1, 146.67) -> Nucleo 위 끝 Y 13.33 (전원 띠 위로 낮은 칩만 겹침), 아래는 판 밖으로 11.67 나감. 소켓 끝 132.7
nuc = lambda xn, yn: (NX + xn, NY - yn)

# ---------------- netlist ----------------
s = open(NET, encoding='utf-8').read()
ci, ni = s.index('(components'), s.index('(nets')
ce = s.find('(libparts', ci)
ce = ce if 0 < ce < ni else ni
comps = {}
for blk in re.split(r'\n\t\t\(comp\n', s[ci:ce])[1:]:
    g = lambda pat: (re.search(pat, blk) or [None, ''])[1]
    r = g(r'\(ref "([^"]+)"\)')
    comps[r] = dict(ref=r, value=g(r'\(value "([^"]*)"\)'), fp=g(r'\(footprint "([^"]*)"\)'), mpn=g(r'\(name "MPN"\) "([^"]*)"'),
                    fields=[(k, v) for k, v in re.findall(r'\(field\s*\(name "([^"]+)"\) "([^"]*)"\)', blk) if k not in ('Footprint', 'Datasheet', 'Description', 'MPN')],
                    spath=g(r'\(tstamps "(/[^"]*)"\)'), uuid=g(r'\n\t\t\t\(tstamps "([^"]+)"\)'))
pinnet = {}
for blk in re.split(r'\n\t\t\(net\n', s[ni:])[1:]:
    name = re.search(r'\(name "([^"]*)"\)', blk).group(1)
    for r, p in re.findall(r'\(ref "([^"]+)"\)\s*\(pin "([^"]+)"\)', blk):
        pinnet[(r, p)] = name
nn_ = lambda r, p: (pinnet.get((r, p)) or '').lstrip('/')
by_pin2 = {nn_(r, '2'): r for r in comps if r.startswith('R')}   # PWM R: pin 2 = connector side net
by_pin1 = {nn_(r, '1'): r for r in comps if r.startswith('R')}   # analog R: pin 1 = connector side net
cap_on = {nn_(r, '1'): r for r in comps if r.startswith('C')}

# ---------------- placement table: ref -> (x, y, rot) ; connectors at pad 1, SMD at centre ----------------
P = {}
# Nucleo morpho sockets (mirrored footprint: odd pins x, even pins x+2.54, pins downward)
P['J11'] = nuc(3.246, 101.599) + (0,)
P['J12'] = nuc(64.206, 101.574) + (0,)
# mounting: corners H1-H4, Nucleo holes H5-H9 (spec 5)
# H2 · H4 = V3.5 H2 (195,5) · H4 (195,131) 스페이서. H1 · H3 은 V3.5 위에 얹는 나일론 받침 (H3 은 왼쪽 아래가 J11 · 노치라 안으로: V3.5 (105,131.5), Q4 옆)
for h, xy in zip(['H1', 'H2', 'H3', 'H4'], [(3.5, 5), (106.5, 5), (16.5, 131.5), (106.5, 131)]):
    P[h] = xy + (0,)
for h, xy in zip(['H5', 'H6', 'H7', 'H8', 'H9'], [(12.136, 29.209), (57.856, 29.209), (43.886, 53.339), (10.866, 105.409), (59.126, 104.139)]):
    P[h] = nuc(*xy) + (0,)
# top band (Y < 20, above the Nucleo): power
P.update({
    # USB 5V -> TPS2051C -> TPS2116 -> E5V (left, short way to CN11-6)
    'U3': (13, 11, 0), 'C8': (9, 11, 90), 'C9': (17, 11, 90),
    'U4': (25, 11, 0), 'L4': (19.35, 5.5, 0), 'U5': (16.0, 17.2, 180), 'R38': (9.25, 15.1, 270), 'R42': (10.85, 15.1, 270), 'R43': (12.45, 15.1, 270), 'C31': (9.55, 19.0, 270), 'C34': (12.1, 19.0, 270), 'Q1': (24.6, 15.7, 0), 'U6': (29.9, 20.1, 180), 'R40': (30.7, 17.54, 180), 'R41': (21.0, 17.5, 0), 'R39': (14.9, 4.0, 180), 'C32': (11.6, 4.0, 180), 'C29': (33.5, 18.6, 270), 'C30': (36.2, 18.6, 270), 'C33': (38.9, 18.6, 270), 'R37': (23.4, 6.5, 0), 'C10': (25.2, 4.5, 0), 'L5': (36.0, 3.2, 0), 'R3': (21, 15, 0), 'R4': (27.4, 14.5, 270), 'C11': (29, 6, 0), 'R34': (27.2, 9.2, 90), 'R35': (28.7, 9.2, 90), 'R36': (30.2, 9.2, 90), 'C12': (29.5, 15, 90),
    'C13': (35, 11, 90),
    # +5V -> TLV62569 -> +3V3  (12-09 다듬음: Cin 을 VIN 바로 아래, SW -> L2 직선, Cout 은 L2 바로 옆)
    'C7': (42, 12.48, 270), 'L2': (46, 11, 180), 'U2': (52, 11, 0), 'C6': (57.0, 11.4, 90), 'C25': (55.0, 11.175, 90), 'C26': (51.6, 14.3, 90), 'R33': (50.0, 14.3, 270), 'C27': (76.65, 3.95, 180), 'C28': (78.0, 8.5, 180), 'R1': (53.5, 6.5, 0), 'R2': (53.5, 4.8, 0),
    # 12V_C -> AP63205 -> +5V  (U1 180도: IN/GND 가 위쪽 -> Cin(C2) 바로 위, SW 왼쪽 -> L1 직선, BST 캡 아래)
    'C5': (63.4, 12.48, 270), 'C4': (66.2, 12.48, 270), 'L1': (71.2, 11, 180), 'U1': (78, 11, 180), 'C3': (75.6, 14.6, 90), 'C2': (76.65, 6.45, 180),
    'C1': (88.5, 4.4, 0), 'L3': (81.4, 3.95, 180), 'D2': (85.8, 12.0, 270),
    # power connectors (top right)
    # 12-09 2층 배치: 오른쪽 줄을 V3.5 순서(J3 · J103 · J15 · J2) 바로 위에 맞춤. 12V 입력 J1 은 맨 위(예전 J6 자리), J6 은 V3.5 J2 위로
    # 12-09 전원 커넥터 앵글형(5569, 입구 +x): J6 은 V3.5 J2 (192,103,-90) 와 똑같은 자리 · 방향 -> 받침판 (103.5, 103)
    'J1': (103.5, 15.8, 270), 'D1': (93.0, 20.5, 90), 'J6': (103.5, 104.5, 270),   # J5 와 부품자리 안 겹치게 V3.5 J2 보다 1.5 아래
})
# right edge: XH 10P horizontal (rot 90 -> pin 1 lowest, body/opening to +x), PH 5P, spare 2x8
XH = ['ACS_A', 'AL_LS', 'AL_HS', 'AR_LS', 'AR_HS', 'BL_LS', 'BL_HS', 'BR_LS', 'BR_HS', 'ACS_B']
for j, side, y1 in (('J3', 'S', 49), ('J4', 'R', 79)):   # 핀 1 = V3.5 J3 (y 49) · J103 (y 79) 와 같은 높이   # 12-09: 2층으로 쌓으면 V3.5 와 같은 쪽을 봐서 J3 위 · J4 아래가 맞음 (마주 놓을 때 맞바꿨던 것 되돌림)
    P[j] = (99.5, y1, 90)
    for k, sig in enumerate(XH):
        y = y1 - 2.5 * k
        n = 'X%s_%s' % (side, sig)
        if sig.startswith('ACS'):
            r = by_pin1[n]                       # 100R, pin 1 = connector side -> rot 180 puts pin 1 on the right
            P[r] = (92, y, 180)
            c = cap_on[nn_(r, '2')]
            P[c] = (88.5, y, 90)
        else:
            P[by_pin2[n]] = (92, y, 0)          # 51R, pin 1 = MCU side (left)
P['J5'] = (105, 93, 90)
for k, (n, cx) in enumerate((('XVBUS', 96.5), ('XTEMP1', 94.5), ('XTEMP2', 96.5))):
    y = 93 - 2 * k
    r = by_pin1[n]
    P[r] = (100, y, 180)
    P[cap_on[nn_(r, '2')]] = (cx, y, 90)
P[by_pin1['nTRIP']] = (100, 87, 0)
P['J7'] = (77, 123, 90)          # 12-09: 세로 135 에 안 들어가 가로로 눕힘. 핀 열 x 77..99.9, 홀수 y 123 · 짝수 y 120.46
for k, n in enumerate(('XAIN1', 'XAIN2', 'XAIN3', 'XAIN4')):   # analog in RC, J7 아래 (R 위 · C 아래)
    x = 86 + 3 * k
    r = by_pin1[n]
    P[r] = (x, 127.2, 270)
    P[cap_on[nn_(r, '2')]] = (x, 130.7, 270)

missing = sorted(set(comps) - set(P))
assert not missing, missing

# ---------------- board ----------------
b = pcbnew.BOARD()
b.SetCopperLayerCount(2)
ds = b.GetDesignSettings()
ds.m_TrackMinWidth = MM(0.2)
ds.m_MinClearance = MM(0.2)
ds.m_ViasMinSize = MM(0.6)
ds.m_MinThroughDrill = MM(0.3)
ds.m_CopperEdgeClearance = MM(0.3)
nets = {}


def net(name):
    if name not in nets:
        n = pcbnew.NETINFO_ITEM(b, name)
        b.Add(n)
        nets[name] = n
    return nets[name]


def seg(layer, x1, y1, x2, y2, w=0.1):
    sg = pcbnew.PCB_SHAPE(b)
    sg.SetShape(pcbnew.SHAPE_T_SEGMENT)
    sg.SetStart(pcbnew.VECTOR2I(MM(OX + x1), MM(OY + y1)))
    sg.SetEnd(pcbnew.VECTOR2I(MM(OX + x2), MM(OY + y2)))
    sg.SetLayer(layer)
    sg.SetWidth(MM(w))
    b.Add(sg)


def rect(layer, x1, y1, x2, y2, w=0.1):
    for (xa, ya), (xb, yb) in (((x1, y1), (x2, y1)), ((x2, y1), (x2, y2)), ((x2, y2), (x1, y2)), ((x1, y2), (x1, y1))):
        seg(layer, xa, ya, xb, yb, w)


def text(t, x, y, size=1.0, layer=pcbnew.F_SilkS, rot=0):
    tx = pcbnew.PCB_TEXT(b)
    tx.SetText(t)
    tx.SetPosition(pcbnew.VECTOR2I(MM(OX + x), MM(OY + y)))
    tx.SetLayer(layer)
    tx.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size)))
    tx.SetTextThickness(MM(size * 0.15))
    tx.SetTextAngleDegrees(rot)
    if layer == pcbnew.B_SilkS:
        tx.SetMirrored(True)
    b.Add(tx)


# 판 외곽: 아래 끝에 Nucleo 아래면 CN15 · CN16 핀 노치 (왼쪽은 모서리까지 터서 얇은 조각 없앰)
NL = nuc(4.516, 12.699)[1] - 1.1; NR = nuc(65.476, 12.674)[1] - 1.1
OUTL = [(0, 0), (BW, 0), (BW, BH), (NX + 65.476 + 2.8, BH), (NX + 65.476 + 2.8, NR), (NX + 65.476 - 2.8, NR), (NX + 65.476 - 2.8, BH),
        (NX + 4.516 + 2.8, BH), (NX + 4.516 + 2.8, NL), (0, NL), (0, 0)]
for (xa, ya), (xb, yb) in zip(OUTL, OUTL[1:]):
    seg(pcbnew.Edge_Cuts, xa, ya, xb, yb)
CUTS = []
# cut-outs for the Nucleo bottom-side corner headers CN3/CN4 (vertical pairs) and CN15/CN16 (horizontal pairs), 10.16mm pins
for (xn, yn), (w, h) in (((3.246, 128.269), (3.0, 5.6)), ((66.746, 128.269), (3.0, 5.6)), ((4.516, 12.699), (5.6, 2.2)), ((65.476, 12.674), (5.6, 2.2))):
    x, y = nuc(xn, yn)
    if yn > 50:                               # 아래 두 개(CN15 · CN16)는 위 외곽 노치로 그림
        rect(pcbnew.Edge_Cuts, x - w / 2, y - h / 2, x + w / 2, y + h / 2)
    CUTS.append((x - w / 2, y - h / 2, x + w / 2, y + h / 2))
    ka = pcbnew.ZONE(b)                       # keep tracks / vias 0.6 off the cut-out (Freerouting ignores the 0.5 edge rule there)
    ka.SetIsRuleArea(True)
    ka.SetDoNotAllowTracks(True)
    ka.SetDoNotAllowVias(True)
    ka.SetDoNotAllowPads(False)
    ka.SetDoNotAllowZoneFills(False)
    ka.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET()
    ls.AddLayer(pcbnew.F_Cu)
    ls.AddLayer(pcbnew.B_Cu)
    ka.SetLayerSet(ls)
    ko = ka.Outline()
    ko.NewOutline()
    for kx, ky in ((x - w / 2 - 0.6, y - h / 2 - 0.6), (x + w / 2 + 0.6, y - h / 2 - 0.6), (x + w / 2 + 0.6, y + h / 2 + 0.6), (x - w / 2 - 0.6, y + h / 2 + 0.6)):
        ko.Append(MM(OX + kx), MM(OY + ky))
    b.Add(ka)
# 12-10: 나사 자리 반지름 3.5 안에는 선 · 비아 금지 (금속 스페이서 · 나사 머리가 누름)
for h in ['H%d' % i for i in range(1, 10)]:
    ka = pcbnew.ZONE(b); ka.SetIsRuleArea(True); ka.SetDoNotAllowTracks(True); ka.SetDoNotAllowVias(True)
    ka.SetDoNotAllowPads(False); ka.SetDoNotAllowZoneFills(False); ka.SetDoNotAllowFootprints(False)
    ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.B_Cu); ka.SetLayerSet(ls); ka.SetZoneName('SCREW_' + h)
    ko = ka.Outline(); ko.NewOutline()
    for k in range(32):
        ko.Append(MM(OX + P[h][0] + 3.5 * math.cos(k * math.pi / 16)), MM(OY + P[h][1] + 3.5 * math.sin(k * math.pi / 16)))
    b.Add(ka)
# Nucleo outline on the fab + silk layer
x0, y0 = nuc(0, 133.34)
x1, y1 = nuc(70.0, 0)
y1 = min(y1, BH - 0.2)                   # Nucleo 아래 끝은 판 밖: 판 끝까지만 그림
rect(pcbnew.F_Fab, x0, y0, x1, y1, 0.15)
for (xa, ya, xb, yb) in ((x0, y0, x0 + 6, y0), (x0, y0, x0, y0 + 6), (x1, y0 + 2, x1, y0 + 8)):     # 오른쪽 위 가로 표시는 전원부(L1 · C4)와 겹쳐 뺌
    seg(pcbnew.F_SilkS, xa, ya, xb, yb, 0.15)
text('NUCLEO-H755ZI-Q  (ST-LINK USB this end)', 36, 23.0, 1.2)
text('Nucleo JP2 = 5-6 (E5V)   cut SB21 SB26 SB27 SB29 SB48 SB52 SB63 SB84 SB100', 36, 122.0, 0.8)
text('V3.5 control board V1 - NUCLEO-H755ZI-Q carrier', 36, 124.8, 1.0)
text('2026-12-09   stack: H2/H4 = V3.5 H2/H4', 37, 127.4, 0.9)
text('CN11', 12.5, 45.1, 1.0)
text('CN12', 59.5, 45.1, 1.0)
text('STATOR -> V3.5 J3', 82.0, 37.75, 1.0, rot=90)
text('ROTOR -> V3.5 J103', 82.0, 67.75, 1.0, rot=90)
text('SENSE -> V3.5 J15', 82.0, 89.0, 1.0, rot=90)
text('51R / 100R+1nF', 86.5, 24.6, 0.8)
text('TO V3.5 J2', 93.6, 105.0, 0.9, rot=90)
text('12V IN', 98.0, 5.6, 0.9)
text('SPARE', 88.4, 117.6, 1.0)
text('AIN', 82.0, 129.0, 0.8)

# footprints
missing_fp = []
for r, c in sorted(comps.items()):
    lib, name = c['fp'].split(':')
    path = os.path.join(D, 'Carrier.pretty') if lib == 'Carrier' else os.path.join(KFP, lib + '.pretty')
    fp = pcbnew.FootprintLoad(path, name)
    if fp is None:
        missing_fp.append(c['fp'])
        continue
    fp.SetReference(r)
    fp.SetValue(c['value'])
    fp.SetFPID(pcbnew.LIB_ID(lib, name))
    fp.SetPath(pcbnew.KIID_PATH(c['spath'] + c['uuid']))
    if c['mpn']:
        fp.SetField('MPN', c['mpn'])
        fp.GetField('MPN').SetVisible(False)
    for k, v in c['fields']:
        fp.SetField(k, v)
        fp.GetField(k).SetVisible(False)
    fp.SetExcludedFromBOM(False)   # symbols are all in the BOM (mounting holes default to excluded)
    x, y, rot = P[r]
    fp.SetPosition(pcbnew.VECTOR2I(MM(OX + x), MM(OY + y)))
    fp.SetOrientationDegrees(rot)
    for pad in fp.Pads():
        nn = pinnet.get((r, pad.GetNumber()))
        if nn:
            pad.SetNet(net(nn))
    if r[0] in 'RC' and ((x > 85 and y > 22) or r in ('C1', 'C2', 'C3', 'C4', 'C5', 'C6', 'C7', 'R1', 'R2', 'R3', 'R4', 'C25', 'C26', 'C27', 'R33', 'R34', 'R35', 'R36')):      # dense 2.0/2.5mm columns: designators on the fab layer only
        f_ref = fp.Reference()
        f_ref.SetLayer(pcbnew.F_Fab)
        f_ref.SetTextSize(pcbnew.VECTOR2I(MM(0.5), MM(0.5)))
        f_ref.SetTextThickness(MM(0.08))
        f_ref.SetPosition(fp.GetPosition())
    if r in ('J7', 'J11', 'J12', 'C1', 'C2', 'C4', 'C5', 'C6', 'C7', 'C25', 'C26', 'C27', 'U1', 'U2', 'D1', 'J1', 'J6'):     # through-hole GND pins: solid to the pour (thermal spokes got starved by tracks)
        for pad in fp.Pads():
            if pad.GetNetname() == 'GND':
                pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    b.Add(fp)
assert not missing_fp, missing_fp

# ---- 전원부 손 배선 (잠금). 큰 전류 경로만: Freerouting 은 FB · EN 같은 나머지를 잇는다 ----
def trk(name, w, pts, layer=pcbnew.F_Cu):
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(pcbnew.VECTOR2I(MM(OX + xa), MM(OY + ya)))
        t.SetEnd(pcbnew.VECTOR2I(MM(OX + xb), MM(OY + yb)))
        t.SetWidth(MM(w))
        t.SetLayer(layer)
        t.SetNet(net(name))
        t.SetLocked(True)
        b.Add(t)


def via(name, x, y, d=0.6, h=0.3):
    v = pcbnew.PCB_VIA(b)
    v.SetPosition(pcbnew.VECTOR2I(MM(OX + x), MM(OY + y)))
    v.SetWidth(MM(d))
    v.SetDrill(MM(h))
    v.SetNet(net(name))
    v.SetLocked(True)
    b.Add(v)


N12, N12C, N12B, N5, N33 = '+12V', '/12V_C', '/12V_BK', '+5V', '+3V3'
# 12V: J1 -> D2 (SS34) 손 배선, D1(TVS) · J6 pin1 (V3.5) 은 자동
trk(N12, 1.0, [(103.5, 15.8), (103.5, 12.0), (94, 12.0), (94, 14), (85.8, 14)])     # 12-09: J1 앵글형, 1번 핀에서 2번(GND) 위로 돌아 D2. J6 · D1 까지는 자동 배선
# 12V_C: D2 -> C1 (47u) -> L3 (2.2u, 12-10) -> 12V_BK: C2 (Cin) -> U1 IN, EN tied to IN
trk(N12C, 1.0, [(85.8, 10.0), (85.8, 4.4)])
trk(N12C, 1.0, [(85.8, 4.4), (82.59, 4.4)])
trk(N12B, 1.0, [(79.9, 3.95), (78.12, 3.95), (78.12, 6.45)])
trk(N12B, 0.8, [(78.12, 6.45), (78.775, 7.4), (78.775, 8.5)])     # 12-10: C28 이 U1 핀 바로 위
trk(N12B, 0.6, [(78.775, 8.5), (79.14, 10.05)])
trk(N12B, 0.3, [(79.14, 10.05), (79.14, 11.0)])
# U1 GND -> C2 GND, vias
trk('GND', 0.6, [(76.86, 10.05), (77.225, 8.5), (75.17, 6.45)])
for xy in ((75.2, 8.8), (90.4, 7.0), (92.0, 7.0), (64.8, 15.3), (63.4, 15.3), (55.6, 9.4), (57.0, 9.3), (58.4, 10.4), (73.9, 4.5), (73.9, 5.5), (42.0, 15.3),
           ):
    via('GND', *xy)
# SW: U1 pin5 -> L1 pin1, BST cap C3 (BST <-> SW)
trk('Net-(U1-SW)', 0.6, [(76.86, 11.0), (75.6, 11.0)])
trk('Net-(U1-SW)', 1.2, [(75.6, 11.0), (73.45, 11.0)])
trk('Net-(U1-SW)', 0.3, [(75.6, 15.37), (73.45, 15.37), (73.45, 11.9)])
trk('Net-(U1-BST)', 0.3, [(76.86, 11.95), (75.6, 13.2), (75.6, 13.83)])
# +5V: L1 -> C4, C5 -> U2 VIN (+ C6 Cin)
# 12-10: U2 GND 핀 -> 칩 밑 -> C25 · C6 GND 를 앞면에서 바로 이음. U4 · EN 으로 가는 5V 는 위로 돌아감
trk(N5, 1.0, [(68.95, 11.0), (60.2, 11.0), (58.85, 12.35), (55.4, 12.35)])
trk(N5, 0.6, [(55.4, 12.35), (55.0, 11.95), (53.14, 11.95)])
trk(N5, 1.0, [(60.2, 11.0), (60.2, 3.0), (50.86, 3.0), (50.86, 7.86)])
trk(N5, 0.5, [(50.86, 7.86), (50.86, 10.05)])
via(N5, 50.86, 7.86, 0.8, 0.4)
trk('GND', 0.6, [(50.86, 11.0), (54.0, 11.0), (54.6, 10.4), (57.0, 10.45)])
trk('GND', 0.4, [(52.0, 11.0), (52.0, 13.1)])
# 스너버 R33 + C26, 12V_BK C27
trk('Net-(U2-SW)', 0.5, [(50.0, 11.95), (50.0, 13.475)])
trk('Net-(C26-Pad1)', 0.4, [(50.0, 15.125), (51.6, 15.075)])
trk('GND', 1.0, [(75.17, 3.95), (75.17, 6.45)])
# U2 GND 핀은 칩 밑 -> C25 · C6 으로만: 왼쪽과 C26 쪽 앞면 GND 구리를 막아 스위칭 전류가 뒷면 GND 로 새지 않게
for x0, y0, x1, y1 in ((48.6, 10.4, 50.2, 11.5), (50.9, 12.6, 52.8, 14.4)):
    z = pcbnew.ZONE(b); z.SetIsRuleArea(True); z.SetDoNotAllowZoneFills(True); z.SetDoNotAllowTracks(False); z.SetDoNotAllowVias(False); z.SetDoNotAllowPads(False); z.SetDoNotAllowFootprints(False); z.SetLayer(pcbnew.F_Cu); o = z.Outline(); o.NewOutline()
    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)): o.Append(MM(OX + x), MM(OY + y))
    b.Add(z)
# U2: GND pin -> via, SW -> L2, L2 -> C7 (+3V3)
trk('Net-(U2-SW)', 0.6, [(50.86, 11.95), (47.19, 11.95)])
trk(N33, 1.0, [(44.81, 11.0), (42.0, 11.0)])

# GND pour, both sides
for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
    z = pcbnew.ZONE(b)
    z.SetLayer(layer)
    z.SetNet(net('GND'))
    z.SetLocalClearance(MM(0.3))
    z.SetMinThickness(MM(0.25))
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(MM(0.3))
    z.SetThermalReliefSpokeWidth(MM(0.5))
    o = z.Outline()
    o.NewOutline()
    for x, y in OUTL[:-1]:                   # 판 외곽 그대로 (노치 포함), 존 자체 여유 0.3 이 끝 여유를 만듦
        o.Append(MM(OX + x), MM(OY + y))
    z.SetZoneName('GND_' + ('F' if layer == pcbnew.F_Cu else 'B'))
    z.SetAssignedPriority(0)
    b.Add(z)

b.BuildConnectivity()
pcbnew.SaveBoard(PCB, b)

# net classes into the .kicad_pro (SaveBoard writes only Default)
# 12-10: 라벨 넷은 이름이 '/' 로 시작함. '/' 없이 적어서 규칙이 안 먹고 0.25mm 로 깔렸던 것 고침
POWER = ['+12V', '/12V_C', '/12V_BK', '+5V', '+3V3', '/NUC_E5V', '/USB_5V', '/USB_5V_LIM', '/U4_VIN1', '/U4_VIN2', 'GND', 'Net-(U1-SW)', 'Net-(U2-SW)', 'Net-(D1-A2)']
PRO = PCB.replace('.kicad_pcb', '.kicad_pro')
pro = json.load(open(PRO, encoding='utf-8'))
nset = pro['net_settings']
dflt = [c for c in nset['classes'] if c['name'] == 'Default'][0]
dflt.update({'clearance': 0.2, 'track_width': 0.25, 'via_diameter': 0.6, 'via_drill': 0.3})
pw = json.loads(json.dumps(dflt))
pw.update({'name': 'Power', 'clearance': 0.2, 'track_width': 0.5, 'via_diameter': 0.8, 'via_drill': 0.4, 'priority': 1})
nset['classes'] = [dflt, pw]
nset['netclass_patterns'] = [{'netclass': 'Power', 'pattern': p} for p in POWER]
json.dump(pro, open(PRO, 'w', encoding='utf-8'), indent=2)

# courtyard overlap check (front side)
fps = list(b.GetFootprints())
cy = {}
for f in fps:
    sh = f.GetCourtyard(pcbnew.F_CrtYd)
    if sh.OutlineCount():
        bb = sh.BBox()
        cy[f.GetReference()] = (TO(bb.GetLeft()) - OX, TO(bb.GetTop()) - OY, TO(bb.GetRight()) - OX, TO(bb.GetBottom()) - OY)
bad = []
ks = sorted(cy)
for i, a in enumerate(ks):
    for c in ks[i + 1:]:
        A, B = cy[a], cy[c]
        if A[0] < B[2] and B[0] < A[2] and A[1] < B[3] and B[1] < A[3]:
            bad.append((a, c))
out = [(r, [round(v, 1) for v in cy[r]]) for r in ks if cy[r][0] < 0 or cy[r][1] < 0 or cy[r][2] > BW or cy[r][3] > BH]
print('footprints', len(fps), 'nets', len(nets), '| courtyard overlaps (bbox):', bad, '| outside board:', out)
for r in ('J3', 'J4', 'J5', 'J6', 'J1', 'J7', 'J11', 'J12'):
    print(r, [round(v, 2) for v in cy[r]])
