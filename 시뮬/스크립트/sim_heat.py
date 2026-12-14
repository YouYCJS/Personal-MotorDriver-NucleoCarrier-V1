"""판 온도: 두 층 구리 + FR4 를 한 장으로 보고 옆으로 퍼지는 열 + 양면 공기 냉각"""
from pcbgrid import *; import json
B = pcbnew.LoadBoard(r'..\..\KiCad\Nucleo_Carrier_V1.kicad_pcb'); f = 5; m, _ = raster(B, None, .1)
c = m.reshape(2, 1350 // f, f, 1100 // f, f).mean((2, 4)).sum(0); h = .1 * f * 1e-3; ny, nx = c.shape
kt = 390 * CU_T * c ** 1.5 + .3 * 1.6e-3            # W/K, 채움이 끊긴 칸은 덜 퍼지게
id = np.arange(nx * ny).reshape(ny, nx); hm = lambda a, b: 2 * a * b / (a + b)
a = np.r_[id[:, :-1].ravel(), id[:-1].ravel()]; b = np.r_[id[:, 1:].ravel(), id[1:].ravel()]; g = np.r_[hm(kt[:, :-1], kt[:, 1:]).ravel(), hm(kt[:-1], kt[1:]).ravel()]
# 부하 최대(Nucleo 0.5A + J7 0.5A + 3V3 0.15A), 효율 88% 로 잡음
P = {'U1': .55, 'L1': .2, 'D2': .527 * .45, 'U2': .05, 'L2': .02, 'L3': .527 ** 2 * .05, 'U4': .5 ** 2 * .06, 'L5': .5 ** 2 * .05}
out = {}
for hh in (10., 6.):
    q = np.zeros(nx * ny)
    for r, p in P.items():
        bb = B.FindFootprintByReference(r).GetBoundingBox(False); x0, x1, y0, y1 = [int(v / (.1 * f)) for v in (T(bb.GetLeft()) - OX, T(bb.GetRight()) - OX, T(bb.GetTop()) - OY, T(bb.GetBottom()) - OY)]
        s = id[y0:y1 + 1, x0:x1 + 1].ravel(); q[s] += p / len(s)
    t, k = cg(a, b, g, q, np.full(nx * ny, 2 * hh * h * h)); t = t.reshape(ny, nx); o = {}
    for r in P: c0 = B.FindFootprintByReference(r).GetPosition(); o[r] = round(float(t[int((T(c0.y) - OY) / .5), int((T(c0.x) - OX) / .5)]), 1)
    bal = 2 * hh * h * h * t.sum(); out['h=%g' % hh] = o; print('h', hh, '판 온도 상승', o, '최고', round(t.max(), 1), '열수지 %.3f / %.3f W' % (bal, sum(P.values())))
json.dump(out, open('../온도_결과.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1); np.save(r'C:\Users\hamst\AppData\Local\Temp\claude\s\620056849571\scratchpad\heat.npy', t)
