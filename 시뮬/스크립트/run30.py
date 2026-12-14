"""부품 오차 · 사용 조건을 한꺼번에 섞어 30번. 라틴 방격(범위마다 30칸을 한 번씩) · 씨앗 고정이라 다시 돌려도 같은 조건. 사용: run30.py 이름 old|new (12-10 저녁 판: 전원 전환은 sim_pwr, USB 다시 꽂히는 시각 6가지, U4 핀 전압 6V, 닫힌 고리 값)"""
import sys, json, math, numpy as np; from concurrent.futures import ProcessPoolExecutor
N = 30; SD = int(sys.argv[3]) if len(sys.argv) > 3 else 0      # SD: 새 조건을 뽑을 때 더하는 수
RANGE = dict(vref=(.92, 1.08), r3=(.99, 1.01), r4=(.99, 1.01), iload=(.2, .5), esr13=(.1, 1.), c13=(80e-6, 120e-6), c12=(4e-6, 9e-6), cnuc=(3e-6, 10e-6), vbuck=(4.9, 5.1), ron=(.037, .060), leq=(.34e-6, 2.1e-6), rsw=(.097, .154), tsw=(6e-6, 12e-6), r34t=(.95, 1.05),
  vusb=(4.75, 5.25), v12=(11.4, 12.6), tr=(5e-9, 25e-9), kl=(.8, 1.25), coss=(.7, 1.4), rsn=(.95, 1.05), csn=(.9, 1.1), lc=(.3e-6, 2e-6), esr1=(.2, 1.5), c2=(7e-6, 18e-6), l3=(1.5e-6, 2.6e-6), fc=(.5, 1.), co=(.75, 1.1), i7=(0, .5), gnd=(.8, 1.25), te=(1e-9, 3e-9), spread=(0, 1), amb=(10, 45), h=(6, 10))
rng = np.random.default_rng(20261210 + SD); SET = {k: a + (b - a) * (rng.permutation(N) + rng.random(N)) / N for k, (a, b) in RANGE.items()}
# 새 회로에 더 필요한 범위. 앞의 SET 조건이 안 바뀌게 씨앗을 따로 둠
R2 = dict(lcab=(.2e-6, 1e-6), rcab=(.05, .15), c10=(5e-6, 9e-6), l4=(1.76e-6, 2.64e-6), l5=(3.76e-6, 5.64e-6), dc5=(.03, .06), dc4=(.03, .045)); rn2 = np.random.default_rng(1210 + SD); SET.update({k: a + (b - a) * (rn2.permutation(N) + rn2.random(N)) / N for k, (a, b) in R2.items()})
R3 = dict(vit=(4.271, 4.446), tpd=(10e-6, 50e-6), cd1=(.5, .95), cd2=(.5, .95), cd3=(.5, .95)); rn3 = np.random.default_rng(1211 + SD); SET.update({k: a + (b - a) * (rn3.permutation(N) + rn3.random(N)) / N for k, (a, b) in R3.items()})      # 감지 칩 U5, 울림 누르는 콘덴서, C29 · C30 · C33
def one(a):
    i, new = a; p = {k: float(v[i]) for k, v in SET.items()}; import ngs, sim_sw_f as sw; from sim_pwr import sim; from sim_load import run as lr; o = {}
    m = dict(vref=p['vref'], rt=47e3 * p['r3'], rb=15e3 * p['r4'], iload=p['iload'], esr=p['esr13'], c13=p['c13'], c12=p['c12'], cnuc=p['cnuc'], ron=p['ron'], rsw=p['rsw'], tsw=p['tsw'], r5x=.3333 * p['r34t'], vusb=p['vusb'], vbuck=p['vbuck'], leq=p['leq'], c5=30e-6 * p['co'], lc=p['lcab'], rc=p['rcab'])
    m.update(dict(l4=p['l4'], dcr=p['dc4'], r10=1., c10=p['c10'], lp=p['l5'], dcp=p['dc5'], r_5=.049, r_usb=.062) if new else dict(r_5=.041, r_usb=.062, pr=3))
    if new: m.update(sup=(p['vit'], p['tpd'], 1.), pr=1, ex=((1, 44e-6 * p['cd1'], .333), (2, 10e-6 * p['cd2'], 1.)), c13=p['c13'] * .47, c12=p['c12'] + 66e-6 * p['cd3'])
    # 1 USB 뽑기 (12V 있음)
    w, th = sim([(1e-4, False)], **m, tend=3e-3); q = w[:, 0] > 1e-4; o['뽑기_E5V최저'] = w[q, 1].min(); o['뽑기_3V3최저'] = min(3.234, w[q, 1].min() - .45); o['뽑기_U4최대A'] = abs(w[q, 3]).max(); o['12V동작_E5V'] = w[-1, 1]; pin = [w[:, 4:7].max()]; tb = w[np.argmax(w[:, 8] < th), 0] + (p['tpd'] if new else 0); pu = [w[:, 9:11].max()]
    # 1b 다시 꽂기: 천천히(U3 켜짐 0.4~0.7ms) / 접촉이 튀어 순간에 5V. 전환 뒤 2us ~ 0.6ms 에 다시 붙음
    ri = 4e-4 + 3e-4 * ((i * 7) % N) / (N - 1); IA = []; EV = []; US = []
    w, _ = sim([(1e-4, False), (tb + 6e-4, True)], **({**m, 'sup': (p['vit'], p['tpd'], 2e-4)} if new else m), rise=ri, pre=2e-4, tend=tb + 6e-4 + ri + 4e-4); q = w[:, 0] > tb + 6e-4; o['꽂기천천히_U4A'] = abs(w[q, 3]).max(); o['꽂기천천히_E5V최저'] = w[q, 1].min(); pin.append(w[:, 4:7].max())
    for d in (2e-6, 5e-6, 9e-6, 2e-5, 6e-5, 2e-4, 6e-4): w, _ = sim([(1e-4, False), (tb + d, True)], **m, pre=2e-4, tend=tb + d + 2e-4); q = w[:, 0] > tb + d; IA.append(abs(w[q, 3]).max()); EV.append(w[q, 1].min()); US.append((abs(w[q, 3]) > 4).sum() * .02); pin.append(w[:, 4:7].max()); pu.append(w[:, 9:11].max())
    o['U3핀최고V'] = max(pu); o['꽂기순간_U4A'], o['꽂기순간_E5V최저'], o['꽂기순간_4A넘는us'], o['U4핀최고V'] = max(IA), min(EV), max(US), max(pin)
    # 2 USB 만
    w, _ = sim([], **{**m, 'buck': False}, tend=1.5e-3); e = w[w[:, 0] > 7e-4]; o['USB만_끊김'] = float((abs(e[:, 3]) < 1e-9).mean() > 0); o['USB만_E5V'] = e[:, 1].min()
    # 3 스위칭 파형
    u1 = dict(vin=p['v12'], vo=5, f=1.1e6, L=4.7e-6, rh=.125, rl=.068, lloop=(2.71e-9 if new else 3.57e-9) * p['kl'], cin=p['c2'], cout=30e-6 * p['co'], esl=.7e-9, iout=.61 + p['i7'], lin=p['l3']); u2 = dict(vin=p['vbuck'], vo=3.33, f=1.5e6, L=2.2e-6, rh=.1, rl=.06, lloop=(2.95e-9 if new else 2.81e-9) * p['kl'], cin=3e-6, cout=15e-6 * p['co'], esl=1.2e-9, iout=.3, sn=(4.7 * p['rsn'], 470e-12 * p['csn']))
    o['U1_SW최고'] = max([sw.peak(u1, p['tr'], 120e-12 * p['coss'])] + ([sw.peak({**u1, 'cin': 80e-9, 'lin': 2e-9}, p['tr'], 120e-12 * p['coss'])] if new else [])); o['U2_SW최고'] = sw.peak(u2, p['tr'], 80e-12 * p['coss'])
    # 4 12V 꽂기, 거르개 안정
    import sim_plug_f as pl; o['꽂기_C2최고'] = pl.plug(p['l3'], p['lc'], p['esr1'], p['c2'], p['v12'])
    s = 2j * np.pi * np.logspace(3, 6, 4000); za = 1 / (1 / (s * p['lc'] + .1) + 1 / (1 / (s * 47e-6) + p['esr1'])) + s * p['l3'] + .05; o['거르개_임피던스비'] = np.abs(1 / (1 / za + s * p['c2'])).max() / (p['v12'] ** 2 / 6.3)
    # 5 부하 급변 · 켜기
    st = lambda a, b: (lambda t, v: b if 2e-5 < t < 2.2e-4 else a)
    r = lr(p['v12'], 5, 4.7e-6, 30e-6 * p['co'], 50e3 * p['fc'], 2.5, st(.2, .61 + p['i7']), 5e-4); o['5V급변_최저'], o['5V급변_최고'] = r['최저V'], r['최고V']
    r = lr(5, 3.33, 2.2e-6, 15e-6 * p['co'], 1e5 * p['fc'], 3, st(.05, .3), 5e-4); o['3V3급변_최저'], o['3V3급변_최고'] = r['최저V'], r['최고V']
    o['켜기_5V최고'] = lr(p['v12'], 5, 4.7e-6, 36e-6 * p['co'], 50e3 * p['fc'], 2.5, lambda t, v: .6 if v > 3 else 0., 6e-3, ss=4e-3)['최고V']; o['켜기_U4돌입A'] = (m['c13'] + m['c12'] + p['cnuc']) * 5 / 1.7e-3 + p['iload']
    # 5b Nucleo 부하 급변: L5 || R34~R36 과 C13 이 U1 되먹임과 흔들리지 않는지 (0.1 <-> 0.5A, 마지막 0.1ms 흔들림)
    z = dict(i=.1, e=5., c=5., lo=9., hi=0., n=0, t=[]); R_ = .3333 * p['r34t']; Rs = p['ron'] + .049; dt = 2e-8
    def ld(t, v):
        d = 0. if z['n'] == 0 else dt; z['n'] += 1; il = .5 if 1e-3 < t < 2e-3 else .1
        if new: g = 1 / (R_ + Rs); iu = (v - z['e'] + R_ * z['i']) * g; z['i'] += (v - iu * Rs - z['e'] - z['i'] * p['dc5']) / p['l5'] * d
        else: iu = (v - z['e']) / (R_ + Rs)
        ic = (z['e'] - z['c']) / p['esr13']; z['e'] += (iu - ic - il) * d / (m['c12'] + p['cnuc']); z['c'] += ic * d / m['c13']
        if t > 9e-4: z['lo'] = min(z['lo'], z['e']); z['hi'] = max(z['hi'], z['e'])
        if t > 2.9e-3: z['t'].append(v)
        return iu + .11
    r = lr(p['v12'], p['vbuck'], 4.7e-6, 30e-6 * p['co'], 50e3 * p['fc'], 2.5, ld, 3e-3); o['Nuc급변_E5V최저'], o['Nuc급변_E5V최고'], o['Nuc급변_끝흔들림mV'] = z['lo'], z['hi'], (max(z['t']) - min(z['t'])) * 1e3
    # 6 강하 · 온도 (선형이라 풀어 둔 값에서 환산)
    o['J7_5V강하mV'] = 67.06 * (p['iload'] + p['i7']) / 1.; T = json.load(open('../온도_결과.json', encoding='utf-8')); o['판온도'] = p['amb'] + (19.9 + (10 - p['h']) / 4 * 4.3) * ((.61 + p['i7']) / 1.11)
    # 7 전자파
    import emi_f; emi_f.LP = json.load(open('../고리_결과.json' if new else '../남은것해결전/고리_결과_닫힌고리.json', encoding='utf-8')); o['전도여유dB'], o['방사여유dB'], o['방사여유_코어dB'] = emi_f.emi(p['te'], p['l3'], p['c2'], p['spread'], p['gnd'], .61 + p['i7'], p['v12'])
    return i, {k: float(v) for k, v in o.items()}, {k: p[k] for k in p}
LIM = {'꽂기천천히_U4A': ('<', 4.), '꽂기천천히_E5V최저': ('>', 3.83), '꽂기순간_U4A': ('<', 4.), '꽂기순간_E5V최저': ('>', 3.83), '꽂기순간_4A넘는us': ('<', .005), '뽑기_E5V최저': ('>', 3.83), '뽑기_U4최대A': ('<', 4.), '뽑기_3V3최저': ('>', 3.135), 'U4핀최고V': ('<', 6.), 'U3핀최고V': ('<', 6.), 'Nuc급변_E5V최저': ('>', 4.5), 'Nuc급변_E5V최고': ('<', 5.25), 'Nuc급변_끝흔들림mV': ('<', 5.), '12V동작_E5V': ('>', 4.75), 'USB만_끊김': ('<', .5), 'USB만_E5V': ('>', 3.83), 'U1_SW최고': ('<', 40.), 'U2_SW최고': ('<', 9.), '꽂기_C2최고': ('<', 25.), '거르개_임피던스비': ('<', .5), '5V급변_최저': ('>', 4.75), '5V급변_최고': ('<', 5.25), '3V3급변_최저': ('>', 3.135), '3V3급변_최고': ('<', 3.465), '켜기_5V최고': ('<', 5.25), '켜기_U4돌입A': ('<', 2.5), 'J7_5V강하mV': ('<', 100.), '판온도': ('<', 85.), '전도여유dB': ('>', 0.), '방사여유dB': ('>', 0.), '방사여유_코어dB': ('>', 0.)}
if __name__ == '__main__':
    tag, new = sys.argv[1], sys.argv[2] == 'new'
    with ProcessPoolExecutor(10) as ex: R = sorted(ex.map(one, [(i, new) for i in range(N)]), key=lambda x: x[0])
    print(tag, new); S = {}
    for k, (d, l) in LIM.items():
        v = np.array([r[1][k] for r in R]); bad = (v >= l) if d == '<' else (v <= l); S[k] = dict(기준=d + str(l), 최소=round(v.min(), 3), 가운데=round(float(np.median(v)), 3), 최대=round(v.max(), 3), 벗어남=int(bad.sum()), 회차=[int(i) + 1 for i in np.nonzero(bad)[0]]); print('%-14s %-8s %8.2f %8.2f %8.2f  벗어남 %d' % (k, d + str(l), v.min(), np.median(v), v.max(), bad.sum()), S[k]['회차'])
    json.dump(dict(요약=S, 각회=[dict(회=r[0] + 1, 조건=r[2], 결과=r[1]) for r in R]), open('../30번_%s.json' % tag, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, default=float)
