"""PCB 구리를 격자로 잘라 직류 전압 강하를 푸는 도구 (KiCad 10 python + numpy + PIL)"""
import pcbnew, numpy as np, math
from PIL import Image, ImageDraw
T, OX, OY, BW, BH = pcbnew.ToMM, 50.0, 50.0, 110.0, 135.0
CU_T = 35e-6; RHO25 = 1.72e-8
def rs(temp): return RHO25 * (1 + 0.00393 * (temp - 25)) / CU_T      # ohm/sq
SS = 5                                   # 잘게 그린 뒤 칸 가운데만 뽑음 (PIL 이 테두리를 1칸 굵게 그리는 오차를 줄임)
LAY = [pcbnew.F_Cu, pcbnew.B_Cu]

def draw(polyset, d, h):
    for i in range(polyset.OutlineCount()):
        f = lambda c: [((T(c.CPoint(k).x) - OX) / h * SS - .5, (T(c.CPoint(k).y) - OY) / h * SS - .5) for k in range(c.PointCount())]
        o = f(polyset.Outline(i))
        if len(o) > 2: d.polygon(o, fill=1)
        for j in range(polyset.HoleCount(i)): d.polygon(f(polyset.Hole(i, j)), fill=0)

def raster(board, net, h):
    """넷의 구리 → 층별 bool 격자, 비아/도금구멍 목록"""
    nx, ny = int(round(BW / h)), int(round(BH / h)); out = []; holes = []
    for L in LAY:
        im = Image.new('1', (nx * SS, ny * SS)); d = ImageDraw.Draw(im)
        for z in board.Zones():
            if not z.GetIsRuleArea() and z.IsOnLayer(L) and (net is None or z.GetNetname() == net): draw(z.GetFilledPolysList(L), d, h)
        for it in list(board.GetTracks()) + [p for f in board.GetFootprints() for p in f.Pads()]:
            if (net is not None and it.GetNetname() != net) or not it.IsOnLayer(L): continue
            ps = pcbnew.SHAPE_POLY_SET(); it.TransformShapeToPolygon(ps, L, 0, pcbnew.FromMM(0.005), pcbnew.ERROR_INSIDE); draw(ps, d, h)
        out.append(np.array(im, bool)[SS // 2::SS, SS // 2::SS])
    for t in board.GetTracks():
        if t.GetClass() == 'PCB_VIA' and (net is None or t.GetNetname() == net): holes.append((T(t.GetPosition().x) - OX, T(t.GetPosition().y) - OY, T(t.GetDrillValue())))
    for f in board.GetFootprints():
        for p in f.Pads():
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and (net is None or p.GetNetname() == net):
                holes.append((T(p.GetPosition().x) - OX, T(p.GetPosition().y) - OY, T(p.GetDrillSize().x)))
    return np.array(out), holes

def padmask(board, ref, num, h, shape):
    p = [p for p in board.FindFootprintByReference(ref).Pads() if p.GetNumber() == num][0]
    m = np.zeros(shape, bool)
    for k, L in enumerate(LAY):
        if p.IsOnLayer(L):
            im = Image.new('1', (shape[2] * SS, shape[1] * SS)); ps = pcbnew.SHAPE_POLY_SET()
            p.TransformShapeToPolygon(ps, L, 0, pcbnew.FromMM(0.005), pcbnew.ERROR_INSIDE); draw(ps, ImageDraw.Draw(im), h); m[k] = np.array(im, bool)[SS // 2::SS, SS // 2::SS]
    return m

def cg(a, b, g, rhs, diag_extra=None, tol=1e-7, itmax=60000):
    n = len(rhs); D = np.bincount(a, g, n) + np.bincount(b, g, n)
    if diag_extra is not None: D = D + diag_extra
    D[D == 0] = 1; x = np.zeros(n); r = rhs.copy(); z = r / D; p = z.copy(); rz = r @ z; nb = np.linalg.norm(rhs)
    for k in range(itmax):
        q = g * (p[a] - p[b]); Ap = np.bincount(a, q, n) - np.bincount(b, q, n)
        if diag_extra is not None: Ap += diag_extra * p
        al = rz / (p @ Ap); x += al * p; r -= al * Ap
        if np.linalg.norm(r) < tol * nb: break
        z = r / D; rn = r @ z; p = z + rn / rz * p; rz = rn
    return x, k

class Net:
    def __init__(s, board, net, h, temp=60, mask=None, holes=None):
        s.b, s.h, s.net = board, h, net
        s.m, s.holes = raster(board, net, h) if mask is None else (mask, holes or [])
        s.id = -np.ones(s.m.shape, int); s.id[s.m] = np.arange(s.m.sum()); G = 1 / rs(temp); a, b, g = [], [], []
        for A, B in ((s.id[:, :, :-1], s.id[:, :, 1:]), (s.id[:, :-1], s.id[:, 1:])):
            ok = (A >= 0) & (B >= 0); a.append(A[ok]); b.append(B[ok]); g.append(np.full(ok.sum(), G))
        s.ne = len(a[0]), len(a[1])
        yy, xx = np.mgrid[:s.m.shape[1], :s.m.shape[2]]
        for x, y, dr in s.holes:                          # 도금 벽 20um, 길이 1.6mm
            r = max(dr / 2, h); i0, i1 = max(0, int((y - r) / h) - 1), int((y + r) / h) + 2; j0, j1 = max(0, int((x - r) / h) - 1), int((x + r) / h) + 2
            c = ((xx[i0:i1, j0:j1] + .5) * h - x) ** 2 + ((yy[i0:i1, j0:j1] + .5) * h - y) ** 2 <= r * r
            A, B = s.id[0, i0:i1, j0:j1], s.id[1, i0:i1, j0:j1]; ok = c & (A >= 0) & (B >= 0)
            if ok.sum():
                R = rs(temp) * CU_T * 1.6e-3 / (math.pi * dr * 1e-3 * 20e-6); a.append(A[ok]); b.append(B[ok]); g.append(np.full(ok.sum(), 1 / R / ok.sum()))
        s.a, s.bb, s.g = map(np.concatenate, (a, b, g))
    def pad(s, t):
        ids = [s.id[padmask(s.b, r, n, s.h, s.m.shape) & s.m] for r, n in (q.split('.') for q in t.split('+'))]; return np.concatenate(ids)
    def solve(s, src, loads):
        """src 패드에서 loads {패드: A} 로. 반환: 패드별 강하(V), 손실(W), 최대 전류밀도(A/mm)"""
        I = np.zeros(s.m.sum()); tot = sum(loads.values())
        P = {k: s.pad(k) for k in [src, *loads]}
        assert all(len(v) for v in P.values()), {k: len(v) for k, v in P.items()}
        I[P[src]] += tot / len(P[src])
        for k, i in loads.items(): np.add.at(I, P[k], -i / len(P[k]))
        v, it = cg(s.a, s.bb, s.g, I); v -= v[P[src]].mean(); s.v = v
        q = s.g * (v[s.a] - v[s.bb]); loss = float((q * (v[s.a] - v[s.bb])).sum())
        n = len(v); n1 = s.ne[0]; n2 = n1 + s.ne[1]
        jx = (np.bincount(s.a[:n1], q[:n1], n) + np.bincount(s.bb[:n1], q[:n1], n)) / 2 / s.h
        jy = (np.bincount(s.a[n1:n2], q[n1:n2], n) + np.bincount(s.bb[n1:n2], q[n1:n2], n)) / 2 / s.h
        s.J = np.hypot(jx, jy); s.I = I
        return {k: -float(v[P[k]].mean()) for k in loads}, loss, float(np.percentile(s.J, 99.5)), it
    def grid(s, val, fill=np.nan):
        o = np.full(s.m.shape, fill); o[s.m] = val; return o
