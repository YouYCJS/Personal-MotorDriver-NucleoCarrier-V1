"""고주파 전류 고리의 인덕턴스와 자기 모멘트 (PEEC). 앞면 · 뒷면 구리 + 부품 몸통을 같은 격자로, 비아 · 부품 다리는 세로 막대"""
from pcbgrid import *
MU = 4e-7 * math.pi
_x, _w = np.polynomial.legendre.leggauss(8); _x = _x / 2; _w = _w / 2
def ktab(n, h, dz):
    """한 변 h 정사각 얇은 판 두 장의 부분 인덕턴스 (전류 방향 같음), 칸 차이 0..n-1"""
    d = np.arange(n); X = (d[:, None, None] + _x[None, :, None] - _x[None, None, :]).reshape(n, -1); W = (_w[:, None] * _w[None]).ravel(); z2 = (dz / h) ** 2; K = np.zeros((n, n))
    with np.errstate(divide='ignore'):
        for i in range(n): K[i] = (W[:, None, None] / np.sqrt(X[i][:, None, None] ** 2 + X[None] ** 2 + z2) * W[None, None]).sum((0, 2))
    if dz == 0: K[0, 0] = 4 * (math.log(1 + 2 ** .5) - (2 ** .5 - 1) / 3)
    return MU / 4 / math.pi * h * 1e-3 * K
def vself(l, r): return MU / 2 / math.pi * l * (math.asinh(l / r) - math.sqrt(1 + (r / l) ** 2) + r / l + .25)
def vmut(l, d): return MU / 2 / math.pi * l * (math.asinh(l / d) - math.sqrt(1 + (d / l) ** 2) + d / l)
class Peec:
    """planes: [(z mm, 라벨 격자(0=없음))], verts: [(평면a, 평면b, iy, ix, 반지름 mm)]"""
    def __init__(s, planes, verts, h):
        s.h = h; s.z = [p[0] for p in planes]; G = np.array([p[1] for p in planes]); s.G = G; s.id = -np.ones(G.shape, int); s.id[G > 0] = np.arange((G > 0).sum()); s.n = (G > 0).sum(); a, b, P = [], [], []
        for ax in (0, 1):
            A = (slice(None), slice(None), slice(None, -1)) if ax == 0 else (slice(None), slice(None, -1)); B = (slice(None), slice(None), slice(1, None)) if ax == 0 else (slice(None), slice(1, None))
            k, i, j = np.nonzero((G[A] > 0) & (G[A] == G[B])); a.append(s.id[A][k, i, j]); b.append(s.id[B][k, i, j]); P.append(np.c_[np.full(len(k), ax), k, i, j])
        s.P = np.concatenate(P); vv = [v for v in verts if s.id[v[0], v[2], v[3]] >= 0 and s.id[v[1], v[2], v[3]] >= 0]; s.v = vv
        s.a = np.r_[np.concatenate(a), [s.id[v[0], v[2], v[3]] for v in vv]].astype(int); s.b = np.r_[np.concatenate(b), [s.id[v[1], v[2], v[3]] for v in vv]].astype(int)
        m, nh = len(s.a), len(s.P); L = np.zeros((m, m)); N = max(G.shape[1:])
        tab = {}
        for ax in (0, 1):
            for k1 in range(len(planes)):
                for k2 in range(len(planes)):
                    q1 = np.nonzero((s.P[:, 0] == ax) & (s.P[:, 1] == k1))[0]; q2 = np.nonzero((s.P[:, 0] == ax) & (s.P[:, 1] == k2))[0]
                    dz = abs(s.z[k1] - s.z[k2])
                    if dz not in tab: tab[dz] = ktab(N, h, dz)
                    L[np.ix_(q1, q2)] = tab[dz][abs(s.P[q1, 2][:, None] - s.P[q2, 2][None]), abs(s.P[q1, 3][:, None] - s.P[q2, 3][None])]
        for i, u in enumerate(vv):
            l = abs(s.z[u[0]] - s.z[u[1]]) * 1e-3
            for j, w in enumerate(vv):
                if {u[0], u[1]} != {w[0], w[1]}: continue
                L[nh + i, nh + j] = vself(l, u[4] * 1e-3) if i == j else vmut(l, math.hypot(u[2] - w[2], u[3] - w[3]) * h * 1e-3)
        s.L = L; s.nh = nh
    def solve(s, src, dst, f=1e8):
        """src 칸들로 1A 들어가 dst 칸들로 나옴 (칸들은 이상 도체로 묶음). 반환 L, R, 가지 전류"""
        w = 2 * math.pi * f; rsq = math.sqrt(math.pi * f * MU * RHO25 * 1.15); Z = 1j * w * s.L + np.diag(np.r_[np.full(s.nh, rsq), np.full(len(s.a) - s.nh, 1e-3)])
        m = len(s.a); mp = np.arange(s.n); mp[src] = src[0]; mp[dst] = dst[0]; u, mp = np.unique(mp, return_inverse=True); A = np.zeros((m, len(u))); A[np.arange(m), mp[s.a]] += 1; A[np.arange(m), mp[s.b]] -= 1
        Y = np.linalg.solve(Z, A); Yn = A.T @ Y; I = np.zeros(len(u), complex); I[mp[src[0]]] = 1; I[mp[dst[0]]] -= 1; ref = mp[dst[0]]; used = np.abs(Yn).sum(1) > 0
        c = s.comp(mp, len(u)); keep = (c == c[ref]) & (np.arange(len(u)) != ref); V = np.zeros(len(u), complex); V[keep] = np.linalg.solve(Yn[np.ix_(keep, keep)], I[keep]); cur = Y @ V; z = V[mp[src[0]]]
        s.V = V[mp]; return z.imag / w, z.real, cur
    def comp(s, mp, n):
        c = np.arange(n); a, b = mp[s.a], mp[s.b]
        while True:
            o = c.copy(); np.minimum.at(c, a, c[b]); np.minimum.at(c, b, c[a])
            if (c == o).all(): return c
    def moment(s, cur):
        """자기 모멘트 (A m^2 / A): 가지 전류의 1/2 r x I dl"""
        H = s.h * 1e-3; P = s.P; m = np.zeros(3, complex); ax = P[:, 0]; z = np.array(s.z)[P[:, 1]] * 1e-3; y = (P[:, 2] + .5 + .5 * (ax == 1)) * H; x = (P[:, 3] + .5 + .5 * (ax == 0)) * H; c = cur[:s.nh] * H; ix, iy = c * (ax == 0), c * (ax == 1)
        m[0] -= (z * iy).sum(); m[1] += (z * ix).sum(); m[2] += (x * iy - y * ix).sum()
        for v, i in zip(s.v, cur[s.nh:]): l = (s.z[v[1]] - s.z[v[0]]) * 1e-3 * i; X, Y = (v[3] + .5) * H, (v[2] + .5) * H; m[0] += Y * l; m[1] -= X * l
        return m / 2
if __name__ == '__main__':
    # 검산 1: 네모 고리 10x10mm, 폭 1mm  /  검산 2: 폭 2mm 선이 넓은 면 위 1.6mm, 길이 차로 단위 길이 L
    for h in (.5, .25):
        n = int(12 / h); g = np.zeros((n, n), int); i0, i1, w = int(1 / h), int(11 / h), int(1 / h); g[i0:i1, i0:i1] = 1; g[i0 + w:i1 - w, i0 + w:i1 - w] = 0; c = int(6 / h); g[i0:i0 + w, c] = 0
        p = Peec([(0., g)], [], h); A = p.id[0, i0:i0 + w, c - 1]; B = p.id[0, i0:i0 + w, c + 1]; L, R, cur = p.solve(A, B); D = .009
        th = 2 * MU * D / math.pi * (math.log(D / (.25 * (1e-3 + 0))) - .774) ; print('고리 h=%.2f  L %.2f nH (어림식 %.2f)  모멘트 %.1f mm2 (가운데선 넓이 81)' % (h, L * 1e9, th * 1e9, abs(p.moment(cur)[2]) * 1e6))
    res = {}
    for ln in (10, 16):
        h = .5; nx, ny = int((ln + 4) / h), int(16 / h); t = np.zeros((ny, nx), int); b = np.ones((ny, nx), int); t[ny // 2 - 2:ny // 2 + 2, 4:nx - 4] = 2
        p = Peec([(0., t), (-1.6, b)], [], h); src = p.id[0, ny // 2 - 2:ny // 2 + 2, 4]; end = p.id[0, ny // 2 - 2:ny // 2 + 2, nx - 5]; 
        v = [(0, 1, y, nx - 5, .25) for y in range(ny // 2 - 2, ny // 2 + 2)]; t2 = np.where(t == 2, 1, 0); p = Peec([(0., t2), (-1.6, b)], v, h); src = p.id[0, ny // 2 - 2:ny // 2 + 2, 4]; dst = p.id[1, ny // 2 - 2:ny // 2 + 2, 4]; res[ln] = p.solve(src, dst)[0]
    u = 2 / 1.6; print('면 위 선 %.3f nH/mm (Hammerstad %.3f)' % ((res[16] - res[10]) * 1e9 / 6, 60 * math.log(8 / u + u / 4) / 3e8 * 1e6))
