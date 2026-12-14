"""전원 전환을 나쁜 값끼리 겹쳐 봄: 범위의 양 끝만 무작위로 고른 200가지 (씨앗 고정) + 다시 붙는 시각 8가지. 사용: corner.py old|new"""
import sys, json, numpy as np; from sim_pwr import sim; from concurrent.futures import ProcessPoolExecutor
E = dict(iload=(.2, .5), esr=(.1, 1.), c13=(80e-6, 120e-6), c12=(4e-6, 9e-6), cnuc=(3e-6, 10e-6), vbuck=(4.95, 5.05), ron=(.037, .06), leq=(.34e-6, 2.1e-6), rsw=(.097, .154), tsw=(6e-6, 12e-6), r5x=(.3167, .35), vusb=(4.75, 5.25), lc=(.2e-6, 1e-6), rc=(.05, .15), c10=(5e-6, 9e-6), l4=(1.76e-6, 2.64e-6), lp=(3.76e-6, 5.64e-6), dcp=(.03, .06), c9=(.6e-6, 1.1e-6), c8=(.6e-6, 1.1e-6))
CD = (.5, .95)      # 울림 누르는 콘덴서: 전압이 걸려 줄어든 값
def par(i):
    g = np.random.default_rng(5000 + i); return {k: v[g.integers(2)] for k, v in E.items()}, (4.271, 4.446)[g.integers(2)], (10e-6, 50e-6)[g.integers(2)], (.92, 1.08)[g.integers(2)], (.99, 1.01)[g.integers(2)]
def one(a):
    i, new = a; p, vit, tpd, vref, rr = par(i); p.update(r10=1., r_5=.049, r_usb=.062); p['c12'] += 66e-6 * CD[i // 4 % 2] if new else 0.      # C29 · C30 · C33 22uF 세 개
    p.update(dict(sup=(vit, tpd, 1.), pr=1, ex=((1, 4.7e-6 * CD[i % 2], 1.), (2, 10e-6 * CD[i // 2 % 2], 1.))) if new else dict(vref=vref, rt=47e3 * rr, rb=15e3 / rr)); R = []
    w, th = sim([(1e-4, False)], **p, tend=1.5e-3); q = w[:, 0] > 1e-4; R.append(w); tb = w[np.argmax(w[:, 8] < th), 0] + (tpd if new else 0)
    for d in (-3e-5, -5e-6, 2e-6, 5e-6, 9e-6, 2e-5, 6e-5, 2e-4): R.append(sim([(1e-4, False), (max(tb + d, 1.02e-4), True)], **p, pre=2e-4, tend=tb + max(d, 0) + 3e-4)[0])
    if new: R.append(sim([(1e-4, False), (6e-4, True)], **{**p, 'sup': (vit, tpd, 3e-4)}, pre=2e-4, tend=1.4e-3)[0])      # 0.2초 대신 0.3ms: 이미 가라앉은 뒤 USB 로 돌아감
    u = sim([], **{**p, 'buck': False}, tend=1e-3)[0]; e = u[u[:, 0] > 5e-4]
    return i, [min(w[w[:, 0] > 1e-4, 1].min() for w in R), max(abs(w[w[:, 0] > 1e-4, 3]).max() for w in R), max(w[:, 4:7].max() for w in R), max(w[:, 9:11].max() for w in R), float((abs(e[:, 3]) < 1e-9).any()), e[:, 1].min(), (e[:, 8] - th).min(), p['vusb'] - .1 * p['rc'] - ((p['c13'] + p['c12'] + p['cnuc']) * 5 / 1.7e-3 + p['iload']) * (p['rc'] + p['r_usb']) - vit - .044, int(np.argmax([w[:, 4:7].max() for w in R])), int(np.argmin([w[w[:, 0] > 1e-4, 1].min() for w in R]))]
if __name__ == '__main__':
    new = sys.argv[1] == 'new'
    with ProcessPoolExecutor(10) as ex: A = np.array([r for _, r in sorted(ex.map(one, [(i, new) for i in range(200)]))])
    o = {'E5V최저 (3.83 위)': (A[:, 0].min(), int((A[:, 0] <= 3.83).sum())), 'U4전류 (4A 아래)': (A[:, 1].max(), int((A[:, 1] >= 4).sum())), 'U4핀 (6V 아래)': (A[:, 2].max(), int((A[:, 2] >= 6).sum())), 'U3 입력·출력 (6V 아래)': (A[:, 3].max(), int((A[:, 3] >= 6).sum())), 'USB만 끊김': (A[:, 4].max(), int(A[:, 4].sum())), 'USB만 E5V최저': (A[:, 5].min(), int((A[:, 5] <= 3.83).sum())), 'USB만 기준까지 여유V': (A[:, 6].min(), int((A[:, 6] <= 0).sum())), **({'USB만 켤 때 돌입 여유V': (A[:, 7].min(), int((A[:, 7] <= 0).sum()))} if new else {})}
    for k, v in o.items(): print('%-26s 가장 나쁜 %.3f  벗어남 %d/200' % (k, *v))
    print('핀 최고가 난 경우', np.bincount(A[:, 8].astype(int)), 'E5V 최저가 난 경우', np.bincount(A[:, 9].astype(int))); json.dump({k: dict(가장나쁜=float(v[0]), 벗어남=v[1]) for k, v in o.items()}, open('../겹침200_%s.json' % sys.argv[1], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
