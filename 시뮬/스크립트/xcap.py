"""단면 2차원 정전용량: 나란한 두 선(0.25mm) + 아래 GND 면 1.6mm + 양옆 GND 채움. pF/mm"""
import numpy as np; from pcbgrid import cg
E0 = 8.854e-3  # pF/mm
def capm(gap, w=.25, h=.05, er=4.5, H=1.6, pour=.25, W=12., air=4.):
    nx, ny = int(W / h), int((H + air) / h); eps = np.ones((ny, nx)); eps[:int(H / h)] = er      # 칸 중심 유전율
    cond = np.zeros((ny, nx), int); cond[0] = 3; cond[-1] = 3; cond[:, 0] = 3; cond[:, -1] = 3
    y = int(round(H / h)); c = W / 2; X = (np.arange(nx) + .5) * h
    a = (X > c - gap / 2 - w) & (X < c - gap / 2); b = (X > c + gap / 2) & (X < c + gap / 2 + w)
    cond[y][a] = 1; cond[y][b] = 2; cond[y][(X < c - gap / 2 - w - pour) | (X > c + gap / 2 + w + pour)] = 3
    free = cond == 0; idx = -np.ones(cond.shape, int); idx[free] = np.arange(free.sum())
    def pairs():
        yield idx[:, :-1], idx[:, 1:], 2 * eps[:, :-1] * eps[:, 1:] / (eps[:, :-1] + eps[:, 1:]), cond[:, :-1], cond[:, 1:]
        yield idx[:-1], idx[1:], 2 * eps[:-1] * eps[1:] / (eps[:-1] + eps[1:]), cond[:-1], cond[1:]
    A, Bb, G = [], [], []; n = free.sum(); dg = np.zeros(n); rhs = np.zeros(n)
    for i, j, g, ci, cj in pairs():
        ok = (i >= 0) & (j >= 0); A.append(i[ok]); Bb.append(j[ok]); G.append(g[ok])
        for p, cc in ((i, cj), (j, ci)):
            k = (p >= 0) & (cc > 0); np.add.at(dg, p[k], g[k]); k1 = k & (cc == 1); np.add.at(rhs, p[k1], g[k1])
    v, _ = cg(*map(np.concatenate, (A, Bb, G)), rhs, dg); q = {1: 0., 2: 0., 3: 0.}
    val = np.zeros(cond.shape); val[free] = v; val[cond == 1] = 1
    for s0, s1 in (((slice(None), slice(None, -1)), (slice(None), slice(1, None))), ((slice(None, -1), slice(None)), (slice(1, None), slice(None)))):
        g = 2 * eps[s0] * eps[s1] / (eps[s0] + eps[s1]); f = g * (val[s0] - val[s1])
        for k in q: q[k] += f[(cond[s0] == k) & (cond[s1] != k)].sum() - f[(cond[s1] == k) & (cond[s0] != k)].sum()
    return -q[2] * E0, q[1] * E0        # 상호, 전체
if __name__ == '__main__':
    for g in (.2, .25, .3, .4, .6, 1.0): print('간격 %.2f  상호 %.4f  전체 %.4f pF/mm' % (g, *capm(g)), flush=True)
    print('격자 절반 검산', capm(.25, h=.025))
