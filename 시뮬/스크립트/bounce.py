"""겹침 조건에서 USB 접촉이 연달아 튈 때(3~12번, 한 번에 1~60us, 끝은 붙음 · 떨어짐 반반) + 계산 간격 절반 검산. 씨앗 고정"""
import json, numpy as np; from corner import par, CD; from sim_pwr import sim; from concurrent.futures import ProcessPoolExecutor
def pr_(i):
    p, vit, tpd, _, _ = par(i); p.update(r10=1., r_5=.049, r_usb=.062, pr=1, sup=(vit, tpd, 1.), ex=((1, 4.7e-6 * CD[i % 2], 1.), (2, 10e-6 * CD[i // 2 % 2], 1.))); p['c12'] += 66e-6 * CD[i // 4 % 2]; return p
def mm(w): q = w[:, 0] > 1e-4; return [w[q, 1].min(), abs(w[q, 3]).max(), w[:, 4:7].max(), w[:, 9:11].max()]
def one(i):
    p = pr_(i); g = np.random.default_rng(9000 + i); n = int(g.integers(3, 13)) * 2 - int(g.integers(2)); t = 1e-4 + np.r_[0, np.cumsum(np.exp(g.uniform(np.log(1e-6), np.log(6e-5), n - 1)))]
    ev = [(float(a), bool(k % 2)) for k, a in enumerate(t)]; return mm(sim(ev, **p, pre=2e-4, tend=t[-1] + 6e-4)[0])
def half(i):
    p = pr_(i); ev = [(1e-4, False), (1.6e-4, True)]; return [mm(sim(e, **p, pre=2e-4, tend=8e-4, dt=d)[0]) for e in (ev[:1], ev) for d in (2e-8, 1e-8)]
if __name__ == '__main__':
    with ProcessPoolExecutor(10) as ex: A = np.array(list(ex.map(one, range(600)))); H = np.array(list(ex.map(half, range(24))))
    o = dict(E5V최저=A[:, 0].min(), U4전류=A[:, 1].max(), U4핀=A[:, 2].max(), U3핀=A[:, 3].max(), 벗어남=int(((A[:, 0] <= 3.83) | (A[:, 1] >= 4) | (A[:, 2] >= 6) | (A[:, 3] >= 6)).sum()))
    o['간격절반_차이최대'] = dict(zip(('E5V', 'U4전류', 'U4핀', 'U3핀'), np.abs(H[:, ::2] - H[:, 1::2]).max((0, 1)).round(3).tolist())); o = {k: float(v) if isinstance(v, np.floating) else v for k, v in o.items()}
    print(o); json.dump(o, open('../연달아튐_결과.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
