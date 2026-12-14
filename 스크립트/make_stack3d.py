# V3.5 위에 받침판을 스페이서로 2층으로 올린 3D 그림용 판 파일 (12-09)
# 받침판은 STEP(적층3D/carrier.step, kicad-cli export step --user-origin 0x0mm)으로 V3.5 판의 가짜 부품에 붙여 높이를 준다
# 받침판 좌표 -> V3.5 좌표: (x + 38.5, y - 50)  [받침판 판 좌표 (x-50+88.5, y-50)] (12-09 세로 135)
# Usage: KiCad python make_stack3d.py
import pcbnew, math
ROOT = 'C:/Users/hamst/Desktop/PCB/MotorDriver'
V35 = ROOT + '/KICADVER-RotorStator_V3.5/RotorStator_V3.5.kicad_pcb'
CAR = ROOT + '/제어보드_Nucleo_V1/KiCad/Nucleo_Carrier_V1.kicad_pcb'
OUT = ROOT + '/제어보드_Nucleo_V1/적층3D'
GAP = 35.0            # V3.5 윗면 ~ 받침판 아랫면 (스페이서 길이)
TH = 1.6
ZC = GAP + TH         # 받침판 윗면 높이
BASE = -TH - 12.0     # V3.5 아래 받침 기둥 12mm 가정
DX, DY = 38.5, -50.0   # 12-09: 받침판 세로 135 로 V3.5 와 위 · 아래 끝 맞춤 (받침판 좌표 + (88.5, 0))
dst = pcbnew.LoadBoard(V35)
src = pcbnew.LoadBoard(CAR)
for f in dst.GetFootprints():
    for m in f.Models():
        m.m_Filename = m.m_Filename.replace('${KIPRJMOD}', ROOT + '/KICADVER-RotorStator_V3.5')
def pads(board, ref, tf=None):
    f = board.FindFootprintByReference(ref); r = {}
    for p in f.Pads():
        if p.GetNumber():
            x, y = pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
            r[p.GetNumber()] = (x + DX, y + DY) if tf else (x, y)
    return r
V = {r: pads(dst, r) for r in ('J2', 'J3', 'J103', 'J15')}
Cp = {r: pads(src, r, True) for r in ('J1', 'J3', 'J4', 'J5', 'J6')}
H = {}
for f in src.GetFootprints():
    if f.GetReference().startswith('H'):
        p = f.GetPosition(); H[f.GetReference()] = (pcbnew.ToMM(p.x) + DX, pcbnew.ToMM(p.y) + DY)
print('carrier H2', H['H2'], 'H4', H['H4'], '(V3.5 H2 = 195,5  H4 = 195,131)', 'H1', H['H1'], 'H3', H['H3'])
shapes = []
def color(rgb): return 'appearance Appearance { material Material { diffuseColor %.3f %.3f %.3f specularColor 0.25 0.25 0.25 shininess 0.3 } }' % rgb
def box(x0, x1, y0, y1, z0, z1, rgb):
    cx, cy, cz = (x0 + x1) / 2, -(y0 + y1) / 2, (z0 + z1) / 2
    shapes.append('Transform { translation %.4f %.4f %.4f children Shape { %s geometry Box { size %.4f %.4f %.4f } } }' % (
        cx / 2.54, cy / 2.54, cz / 2.54, color(rgb), abs(x1 - x0) / 2.54, abs(y1 - y0) / 2.54, abs(z1 - z0) / 2.54))
def tube(pts, r, rgb, sides=10, cap=False):
    pts = [(p[0], -p[1], p[2]) for p in pts]; n = len(pts) - 1
    def norm(a):
        l = math.sqrt(sum(c * c for c in a)) or 1.0
        return [c / l for c in a]
    def cross(a, b): return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
    verts = []; prev = None
    for k, pt in enumerate(pts):
        tg = norm([pts[min(k + 1, n)][i] - pts[max(k - 1, 0)][i] for i in range(3)])
        ref = prev if prev else ([0, 0, 1] if abs(tg[2]) < 0.9 else [1, 0, 0])
        d = sum(ref[i] * tg[i] for i in range(3)); u = norm([ref[i] - d * tg[i] for i in range(3)]); v = norm(cross(tg, u)); prev = u
        for j in range(sides):
            a = 2 * math.pi * j / sides
            verts.append([(pt[i] + r * (math.cos(a) * u[i] + math.sin(a) * v[i])) / 2.54 for i in range(3)])
    faces = ['%d,%d,%d,%d,-1' % (k * sides + j, k * sides + (j + 1) % sides, (k + 1) * sides + (j + 1) % sides, (k + 1) * sides + j) for k in range(n) for j in range(sides)]
    if cap:
        faces.append(','.join(str(j) for j in reversed(range(sides))) + ',-1')
        faces.append(','.join(str(n * sides + j) for j in range(sides)) + ',-1')
    shapes.append('Shape { %s geometry IndexedFaceSet { solid FALSE creaseAngle 0.8 coord Coordinate { point [ %s ] } coordIndex [ %s ] } }' % (
        color(rgb), ', '.join('%.4f %.4f %.4f' % tuple(v) for v in verts), ' '.join(faces)))
def spline(ctrl, per=14):     # Catmull-Rom 으로 제어점 사이를 부드럽게
    P = [ctrl[0]] + list(ctrl) + [ctrl[-1]]; out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for s in range(per):
            t = s / per; t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * (2 * p1[k] + (-p0[k] + p2[k]) * t + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2 + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3) for k in range(3)))
    out.append(tuple(ctrl[-1])); return out
RAIN = [(0.55, 0.3, 0.1), (0.85, 0.1, 0.1), (0.95, 0.5, 0.05), (0.95, 0.85, 0.1), (0.1, 0.65, 0.2), (0.1, 0.3, 0.85), (0.5, 0.2, 0.7), (0.5, 0.5, 0.5), (0.95, 0.95, 0.95), (0.12, 0.12, 0.12)]
WH = (0.93, 0.92, 0.85); MF = (0.9, 0.88, 0.78); STEEL = (0.78, 0.78, 0.8); NYL = (0.95, 0.95, 0.92)
# ---- 스페이서 (육각 대신 원기둥 5.5mm) ----
for x, y in ((195, 5), (195, 131)):                                  # V3.5 H2 · H4 ↔ 받침판 H2 · H4
    tube([(x, y, 0), (x, y, GAP)], 2.75, STEEL, 6, True)
for x, y in ((5, 5), (5, 131), (195, 5), (195, 131)):                # V3.5 아래 받침 기둥
    tube([(x, y, -TH), (x, y, BASE)], 2.75, STEEL, 6, True)
for h in ('H1', 'H3'):                                               # 왼쪽 두 곳: V3.5 위에 얹기만 하는 나일론 받침
    x, y = H[h]; tube([(x, y, 0), (x, y, GAP)], 2.75, NYL, 6, True)
# ---- XH 10P: 같은 쪽(+x)을 보므로 U 자로 접혀 올라감, 꼬임 없음 ----
for vref, cref, bulge in (('J3', 'J3', 212.0), ('J103', 'J4', 221.0)):
    vx = V[vref]['1'][0] + 9.7; cx = Cp[cref]['1'][0] + 9.7
    vys = [V[vref][str(k)][1] for k in range(1, 11)]; cys = [Cp[cref][str(k)][1] for k in range(1, 11)]
    box(vx - 5, vx + 2, min(vys) - 2.2, max(vys) + 2.2, 0.6, 6.6, WH)
    box(cx - 5, cx + 2, min(cys) - 2.2, max(cys) + 2.2, ZC + 0.6, ZC + 6.6, WH)
    for k in range(10):
        A = (vx + 2, vys[k], 3.6); B = (cx + 2, cys[k], ZC + 3.6); ym = (vys[k] + cys[k]) / 2
        tube(spline([A, (A[0] + 6, A[1], 3.6), (bulge, ym, ZC / 2 + 1.8), (B[0] + 6, B[1], ZC + 3.6), B]), 0.55, RAIN[k])
# ---- PH 5P: V3.5 J15 는 받침판 아래라 옆으로 빼서 받침판 끝을 돌아 위에서 꽂음 (12-09 받침판 J5 를 J15 바로 위로 옮김) ----
pv = V['J15']; pc = Cp['J5']
box(min(p[0] for p in pv.values()) - 2, max(p[0] for p in pv.values()) + 2, pv['1'][1] - 2.4, pv['1'][1] + 2.4, 5.5, 11.5, WH)
box(pc['1'][0] - 2.4, pc['1'][0] + 2.4, min(p[1] for p in pc.values()) - 2, max(p[1] for p in pc.values()) + 2, ZC + 5.5, ZC + 11.5, WH)
for k in range(1, 6):
    A = (pv[str(k)][0], pv[str(k)][1], 11.5); B = (pc[str(k)][0], pc[str(k)][1], ZC + 11.5)
    rgb = RAIN[k - 1] if k < 5 else (0.1, 0.1, 0.1)
    tube(spline([A, (A[0], A[1], 16), (204 + 0.6 * k, A[1] + 2, 17), (209 + 0.6 * k, (A[1] + B[1]) / 2, ZC / 2 + 8), (205 + 0.6 * k, B[1], ZC + 18),
                 (B[0] + 2, B[1], ZC + 18), B]), 0.45, rgb)
# ---- Mini-Fit (12-09 받침판 J1 · J6 도 앵글형 5569, 입구 +x): 헤더 · 플러그 상자, 케이블은 XH 처럼 U 자 ----
PW = {'1': (0.85, 0.08, 0.08), '2': (0.1, 0.1, 0.1), '3': (0.1, 0.1, 0.1), '4': (0.95, 0.55, 0.05)}
MF2 = (0.82, 0.8, 0.7)
def minifit(pads, z0, header):
    num = {k: v for k, v in pads.items() if k in '1234'}
    xs = [v[0] for v in num.values()]; ys = [v[1] for v in num.values()]; px = max(xs)
    if header:                                                         # 받침판 쪽은 3D 모델이 없어 헤더도 상자로
        box(min(xs) - 2.5, px + 10.5, min(ys) - 4.8, max(ys) + 4.8, z0, z0 + 12.6, MF)
    box(px + 7.5, px + 19.5, min(ys) - 4.0, max(ys) + 4.0, z0 + 0.5, z0 + 12.5, MF2)
    return {k: (px + 19.5, v[1], z0 + (3.6 if abs(v[0] - px) < 0.5 else 7.8)) for k, v in num.items()}
ev = minifit(V['J2'], 0, False); ec = minifit(Cp['J6'], ZC, True)
for k, A in ev.items():
    B = ec[k]; i = int(k)
    tube(spline([A, (A[0] + 7, A[1], A[2]), (A[0] + 15 + 1.2 * i, (A[1] + B[1]) / 2, ZC / 2 + 4), (B[0] + 7, B[1], B[2]), B]), 1.0, PW[k])
e1 = minifit(Cp['J1'], ZC, True)                                    # 12V 입력선 -> 화면 밖 어댑터
for k, rgb in (('1', (0.85, 0.08, 0.08)), ('2', (0.1, 0.1, 0.1))):
    A = e1[k]
    tube(spline([A, (A[0] + 15, A[1], A[2]), (A[0] + 45, A[1] - 8, A[2] - 4), (A[0] + 80, A[1] - 20, A[2] - 14)]), 1.0, rgb)
open(OUT + '/stack_extra.wrl', 'w').write('#VRML V2.0 utf8\n' + '\n'.join(shapes) + '\n')
# ---- 가짜 부품 두 개: 받침판 STEP (높이 GAP), 스페이서 · 케이블 VRML ----
fp = pcbnew.FOOTPRINT(dst); fp.SetReference('STACK'); fp.Reference().SetVisible(False); fp.Value().SetVisible(False)
fp.SetPosition(pcbnew.VECTOR2I(0, 0))
m = pcbnew.FP_3DMODEL(); m.m_Filename = OUT + '/carrier.step'; m.m_Offset = pcbnew.VECTOR3D(DX, -DY, GAP); fp.Add3DModel(m)
m2 = pcbnew.FP_3DMODEL(); m2.m_Filename = OUT + '/stack_extra.wrl'; fp.Add3DModel(m2)
dst.Add(fp)
dst.Save(OUT + '/적층3D_V35_받침판.kicad_pcb')
print('ok shapes', len(shapes))
