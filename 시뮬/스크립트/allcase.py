"""재점검: 나쁜 값끼리 겹친 조건마다 USB · 12V 의 모든 상황. 사용: allcase.py final4|final5 개수"""
import sys, json, numpy as np; from sim_full import sim; from concurrent.futures import ProcessPoolExecutor
E = dict(iload=(.2, .5), esr=(.1, 1.), c13=(80e-6, 120e-6), cnuc=(3e-6, 10e-6), vbuck=(4.95, 5.05), ron=(.037, .06), leq=(.34e-6, 2.1e-6), rsw=(.097, .154), tsw=(6e-6, 12e-6), r5x=(.3167, .35), vusb=(4.75, 5.25), lc=(.2e-6, 1e-6), rc=(.05, .15), cst=(1e-6, 5e-6), c10=(5e-6, 9e-6), l4=(1.76e-6, 2.64e-6), lp=(3.76e-6, 5.64e-6),
         dcp=(.03, .06), c9=(.6e-6, 1.1e-6), c8=(.6e-6, 1.1e-6), c32=(5e-6, 9.5e-6), vit=(4.271, 4.446), tpd=(1e-5, 5e-5), ios=(.65, 1.05), t3=(4e-4, 7e-4), tss=(1.2e-3, 2.2e-3), hy=(.003, .03), td=(6e-4, 1.6e-3))
CASE = ('12V+USB 뽑기', '12V+USB 연달아 튐', '12V+USB 다시 꽂기', 'USB만 처음 꽂기', 'USB만 0.1ms 끊김', 'USB만 0.3ms 끊김', 'USB만 1ms 끊김', 'USB만 5ms 끊김', 'USB만 연달아 튐', 'USB만 쓰다 12V 켜기', 'USB+12V 에서 12V 끊김', '12V만 켜기', '12V만 1ms 끊김', '12V만 8ms 끊김')
def one(a):
    ver, i = a; g = np.random.default_rng(70000 + i); p = {k: v[g.integers(2)] for k, v in E.items()}; k = g.integers(2, size=2); p['c12'] = (4e-6, 9e-6)[k[0]] + 66e-6 * (.5, .95)[k[1]]; q = int(g.integers(2))
    p.update(dict(mode='pr1', c31=4.7e-6 * (.5, .95)[q], r38=1.) if ver == 'final4' else dict(mode='gate', vit6=E['vit'][int(g.integers(2))], tpd6=E['tpd'][int(g.integers(2))], vref=(.92, 1.08)[int(g.integers(2))], c31=44e-6 * (.6, .95)[q], r38=.333, c13=p['c13'] * .47)); T = 1e-4      # final5: C13 47uF
    def bn(): n = int(g.integers(3, 13)) * 2; t = T + np.r_[0, np.cumsum(np.exp(g.uniform(np.log(1e-6), np.log(6e-5), n - 1)))]; return [(float(x), bool(j % 2)) for j, x in enumerate(t)]
    b1, b2 = bn(), bn(); U = dict(buck=False, trel=2.5e-3); c = [([(T, False)], dict(trel=1.)), (b1, dict(trel=1., tend=b1[-1][0] + 5e-4)), ([(T, False), (T + 6e-4, True)], dict(trel=1.5e-3, tend=4e-3)), ([(T, True)], dict(U, usb0=False, ok0=False, e0=0., pre=1e-5, tend=8e-3))]
    c += [([(T, False), (T + d, True)], dict(U, tend=T + d + 5e-3)) for d in (1e-4, 3e-4, 1e-3, 5e-3)] + [(b2, dict(U, tend=b2[-1][0] + 5e-3))]
    c += [([], dict(U, bev=[(T, True)], trel6=2e-3, tend=9e-3)), ([], dict(bev=[(T, False)], tend=3e-3)), ([], dict(usb0=False, ok0=False, buck=False, e0=0., bev=[(T, True)], trel6=2e-3, tend=1e-2))]
    c += [([], dict(usb0=False, ok0=False, bev=[(T, False), (T + d, True)], trel6=2e-3, tend=T + d + 8e-3)) for d in (1e-3, 8e-3)]; R = []
    for ev, kw in c:
        w, d = sim(ev, **{**p, 'tend': 1.2e-3, **kw}); z = w[w[:, 0] > T]; R.append([z[:, 1].min(), z[-1, 1], abs(z[:, 2]).max(), z[:, 3:6].max(), z[:, 7].max(), z[:, 6].max(), d['U5꺼짐'], d['전환']])
    return i, R
if __name__ == '__main__':
    ver, N = sys.argv[1], int(sys.argv[2])
    with ProcessPoolExecutor(10) as ex: A = np.array([r for _, r in sorted(ex.map(one, [(ver, i) for i in range(N)]))])
    out = {}
    for j, n in enumerate(CASE):
        a = A[:, j]; bad = dict(E5V=int((a[:, 0] <= 3.83).sum()) if j in (0, 1, 2, 9, 10) else 0, 다시안켜짐=int((a[:, 1] < 4.3).sum()), U4전류=int((a[:, 2] >= 4).sum()), U4핀=int((a[:, 3] >= 6).sum()), U3출력=int((a[:, 4] >= 6).sum()), U3입력=int((a[:, 5] >= 6.5).sum()))
        out[n] = dict(E5V최저=round(a[:, 0].min(), 3), E5V끝최저=round(a[:, 1].min(), 3), U4전류=round(a[:, 2].max(), 2), U4핀=round(a[:, 3].max(), 2), U3출력=round(a[:, 4].max(), 2), U3입력=round(a[:, 5].max(), 2), U5꺼짐최대=int(a[:, 6].max()), 전환최대=int(a[:, 7].max()), 벗어남={k: v for k, v in bad.items() if v}); print(n, out[n], flush=True)
    json.dump(dict(조건수=N, 결과=out), open('../모든상황_%s.json' % ver, 'w', encoding='utf-8'), ensure_ascii=False, indent=1); np.save(r'C:\Users\hamst\AppData\Local\Temp\claude\s\620056849571\scratchpad\all_%s.npy' % ver, A)
