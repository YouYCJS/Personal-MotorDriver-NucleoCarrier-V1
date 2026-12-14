# V3.5 파워보드 + 받침판을 한 판 파일에 나란히 놓고 케이블을 VRML 로 그려 3D 그림용 파일을 만든다 (12-09)
# Usage: KiCad python make_link3d.py
import pcbnew, math, os
ROOT = 'C:/Users/hamst/Desktop/PCB/MotorDriver'
V35 = ROOT + '/KICADVER-RotorStator_V3.5/RotorStator_V3.5.kicad_pcb'
CAR = ROOT + '/제어보드_Nucleo_V1/KiCad/Nucleo_Carrier_V1.kicad_pcb'
OUT = ROOT + '/제어보드_Nucleo_V1/연결3D'
mm = pcbnew.FromMM
dst = pcbnew.LoadBoard(V35)
src = pcbnew.LoadBoard(CAR)
# 받침판: 중심(105,130) 기준 180도 돌린 뒤 (220,-91) 이동 -> x' = 430 - x, y' = 169 - y
C = pcbnew.VECTOR2I(mm(105), mm(130)); D = pcbnew.VECTOR2I(mm(220), mm(-91)); A180 = pcbnew.EDA_ANGLE(180, pcbnew.DEGREES_T)
def T(x, y): return (430 - x, 169 - y)
kiprj = ROOT + '/KICADVER-RotorStator_V3.5'
for f in dst.GetFootprints():
    for m in f.Models():
        m.m_Filename = m.m_Filename.replace('${KIPRJMOD}', kiprj)
items = list(src.GetFootprints()) + list(src.GetTracks()) + list(src.GetDrawings()) + list(src.Zones())
for it in items:
    try:
        d = it.Duplicate(False)
    except TypeError:
        d = it.Duplicate()
    d = d.Cast()                                  # Duplicate 는 BOARD_ITEM 으로 돌려줌
    dst.Add(d)
    d.Rotate(C, A180); d.Move(D)
    if isinstance(d, pcbnew.FOOTPRINT):
        for p in d.Pads(): p.SetNetCode(0, True)
        d.SetReference('C_' + d.GetReference())
    elif hasattr(d, 'SetNetCode'):
        d.SetNetCode(0, True)
# ---- 케이블 VRML ----
def pads(board, ref, tf=None):
    f = board.FindFootprintByReference(ref); r = {}
    for p in f.Pads():
        if p.GetNumber():
            x, y = pcbnew.ToMM(p.GetPosition().x), pcbnew.ToMM(p.GetPosition().y)
            r[p.GetNumber()] = tf(x, y) if tf else (x, y)
    return r
V = {r: pads(dst, r) for r in ('J2', 'J3', 'J103', 'J15')}
assert all(dst.FindFootprintByReference(r).GetFPIDAsString().startswith('Connector') for r in V)
assert dst.FindFootprintByReference('J3').GetPosition().x < pcbnew.FromMM(200), 'J3 must be the V3.5 one'
Cp = {r: pads(src, r, T) for r in ('J1', 'J3', 'J4', 'J5', 'J6')}
shapes = []
def color(rgb): return 'appearance Appearance { material Material { diffuseColor %.3f %.3f %.3f specularColor 0.2 0.2 0.2 shininess 0.3 } }' % rgb
def box(x0, x1, y0, y1, z0, z1, rgb):   # pcb mm 좌표 (y 아래로) -> VRML (y 위로, 단위 2.54mm)
    cx, cy, cz = (x0 + x1) / 2, -(y0 + y1) / 2, (z0 + z1) / 2
    shapes.append('Transform { translation %.4f %.4f %.4f children Shape { %s geometry Box { size %.4f %.4f %.4f } } }' % (
        cx / 2.54, cy / 2.54, cz / 2.54, color(rgb), abs(x1 - x0) / 2.54, abs(y1 - y0) / 2.54, abs(z1 - z0) / 2.54))
def seg(p, q, r, rgb):
    a = (p[0], -p[1], p[2]); b = (q[0], -q[1], q[2])
    v = [b[i] - a[i] for i in range(3)]; L = math.sqrt(sum(c * c for c in v))
    if L < 1e-6: return
    m = [(a[i] + b[i]) / 2 for i in range(3)]
    u = [c / L for c in v]                       # 실린더 기본축 Y 를 u 로 돌리는 축 = Y x u
    ax = (u[2], 0.0, -u[0]); s = math.sqrt(ax[0] ** 2 + ax[2] ** 2); ang = math.acos(max(-1, min(1, u[1])))
    rot = (1, 0, 0, 0) if s < 1e-9 else (ax[0] / s, 0, ax[2] / s, ang)
    if s < 1e-9 and u[1] < 0: rot = (1, 0, 0, math.pi)
    shapes.append('Transform { translation %.4f %.4f %.4f rotation %.5f %.5f %.5f %.5f children Shape { %s geometry Cylinder { radius %.4f height %.4f } } }' % (
        m[0] / 2.54, m[1] / 2.54, m[2] / 2.54, rot[0], rot[1], rot[2], rot[3], color(rgb), r / 2.54, (L + r * 0.6) / 2.54))
def wire(A, dA, B, dB, L1, L2, rgb, r=0.5, n=40, mid=(0, 0, 0), sides=10):
    # 베지어 곡선을 따라 관(tube) 메시 하나 (KiCad VRML 은 Cylinder 를 안 그려서 IndexedFaceSet 으로)
    P1 = [A[i] + dA[i] * L1 + mid[i] for i in range(3)]; P2 = [B[i] + dB[i] * L2 + mid[i] for i in range(3)]
    pts = []
    for k in range(n + 1):
        t = k / n
        q = [(1 - t) ** 3 * A[i] + 3 * (1 - t) ** 2 * t * P1[i] + 3 * (1 - t) * t ** 2 * P2[i] + t ** 3 * B[i] for i in range(3)]
        pts.append((q[0], -q[1], q[2]))          # VRML: y 위로
    def sub(a, b): return [a[i] - b[i] for i in range(3)]
    def cross(a, b): return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
    def norm(a):
        l = math.sqrt(sum(c * c for c in a)) or 1.0
        return [c / l for c in a]
    verts = []; nprev = None
    for k, pt in enumerate(pts):
        tg = norm(sub(pts[min(k + 1, n)], pts[max(k - 1, 0)]))
        ref = nprev if nprev else ([0, 0, 1] if abs(tg[2]) < 0.9 else [1, 0, 0])
        d = sum(ref[i] * tg[i] for i in range(3))
        u = norm([ref[i] - d * tg[i] for i in range(3)]); v = norm(cross(tg, u)); nprev = u   # 평행 이동 틀(꼬임 없음)
        for j in range(sides):
            a = 2 * math.pi * j / sides
            verts.append([(pt[i] + r * (math.cos(a) * u[i] + math.sin(a) * v[i])) / 2.54 for i in range(3)])
    faces = []
    for k in range(n):
        for j in range(sides):
            a0 = k * sides + j; a1 = k * sides + (j + 1) % sides
            faces.append('%d,%d,%d,%d,-1' % (a0, a1, a1 + sides, a0 + sides))
    shapes.append('Shape { %s geometry IndexedFaceSet { solid FALSE creaseAngle 1.0 coord Coordinate { point [ %s ] } coordIndex [ %s ] } }' % (
        color(rgb), ', '.join('%.4f %.4f %.4f' % tuple(v) for v in verts), ' '.join(faces)))
RAIN = [(0.55, 0.3, 0.1), (0.85, 0.1, 0.1), (0.95, 0.5, 0.05), (0.95, 0.85, 0.1), (0.1, 0.65, 0.2), (0.1, 0.3, 0.85), (0.5, 0.2, 0.7), (0.5, 0.5, 0.5), (0.95, 0.95, 0.95), (0.12, 0.12, 0.12)]
WH = (0.93, 0.92, 0.85)
# XH 10P: V3.5 입구 +x, 받침판 입구 -x
for vref, cref, hz, label in (('J3', 'J3', 26.0, 'stator'), ('J103', 'J4', 12.0, 'rotor')):
    vy = [V[vref][str(k)][1] for k in range(1, 11)]; cy = [Cp[cref][str(k)][1] for k in range(1, 11)]
    vx = V[vref]['1'][0] + 9.7; cx = Cp[cref]['1'][0] - 9.7
    box(vx - 5, vx + 2, min(vy) - 2.2, max(vy) + 2.2, 0.6, 6.6, WH)
    box(cx - 2, cx + 5, min(cy) - 2.2, max(cy) + 2.2, 0.6, 6.6, WH)
    for k in range(10):
        A = (vx + 2, vy[k], 3.6); B = (cx - 2, cy[k], 3.6)
        wire(A, (1, 0, 0), B, (-1, 0, 0), 22, 22, RAIN[k], 0.55, mid=(0, 0, hz + 0.9 * k))
# PH 5P: 둘 다 위로 꽂힘
vy = V['J15']; cy = Cp['J5']
box(min(p[0] for p in vy.values()) - 2, max(p[0] for p in vy.values()) + 2, vy['1'][1] - 2.4, vy['1'][1] + 2.4, 5.5, 11.5, WH)
box(cy['1'][0] - 2.4, cy['1'][0] + 2.4, min(p[1] for p in cy.values()) - 2, max(p[1] for p in cy.values()) + 2, 5.5, 11.5, WH)
for k in range(1, 6):
    A = (vy[str(k)][0], vy[str(k)][1], 11.5); B = (cy[str(k)][0], cy[str(k)][1], 11.5)
    wire(A, (0, 0, 1), B, (0, 0, 1), 45, 45, RAIN[k - 1] if k < 5 else (0.1, 0.1, 0.1), 0.45, mid=(0, 0, 0))
# Mini-Fit 4P: V3.5 J2 가로형(입구 +x), 받침판 J6 세로형(위). 받침판 J1/J6 헤더는 3D 모델이 없어 상자로
PW = {'1': (0.85, 0.08, 0.08), '2': (0.1, 0.1, 0.1), '3': (0.1, 0.1, 0.1), '4': (0.95, 0.55, 0.05)}
MF = (0.9, 0.88, 0.78)
for ref, cc in (('J6', Cp['J6']), ('J1', Cp['J1'])):
    xs = [p[0] for p in cc.values()]; ys = [p[1] for p in cc.values()]
    box(min(xs) - 3.2, max(xs) + 3.2, min(ys) - 3.2, max(ys) + 3.2, 0, 9.6, MF)          # 헤더
    box(min(xs) - 3.0, max(xs) + 3.0, min(ys) - 3.0, max(ys) + 3.0, 9.6, 21.0, MF)       # 꽂힌 플러그
vj = V['J2']; vx = max(p[0] for p in vj.values()) + 10.5
vys = sorted(set(round(p[1], 1) for k, p in vj.items() if k in '1234'))
box(vx - 3, vx + 9, min(vys) - 4, max(vys) + 4, 0.5, 12.5, MF)
for k in '1234':
    px, py = vj[k]
    z = 3.6 if abs(px - max(p[0] for kk, p in vj.items() if kk in '1234')) < 0.5 else 7.8
    A = (vx + 9, py, z); B = (Cp['J6'][k][0], Cp['J6'][k][1], 21.0)
    wire(A, (1, 0, 0), B, (0, 0, 1), 20, 18, PW[k], 1.0, mid=(0, 0, 4))
# 12V 입력선 (받침판 J1 -> 화면 밖 어댑터)
for k, rgb in (('1', (0.85, 0.08, 0.08)), ('2', (0.1, 0.1, 0.1))):
    p = Cp['J1'][k]
    wire((p[0], p[1], 21.0), (0, 0, 1), (p[0] - 25, p[1] + 75, 1.5), (0, -1, 0), 15, 30, rgb, 1.0)
open(OUT + '/cables.wrl', 'w').write('#VRML V2.0 utf8\n' + '\n'.join(shapes) + '\n')
fp = pcbnew.FOOTPRINT(dst); fp.SetReference('CABLES'); fp.Reference().SetVisible(False); fp.Value().SetVisible(False)
fp.SetPosition(pcbnew.VECTOR2I(0, 0))
m = pcbnew.FP_3DMODEL(); m.m_Filename = OUT + '/cables.wrl'; fp.Add3DModel(m); dst.Add(fp)
dst.Save(OUT + '/연결3D_V35_받침판.kicad_pcb')
print('ok shapes', len(shapes))
