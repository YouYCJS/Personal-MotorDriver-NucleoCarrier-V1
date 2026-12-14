"""벅 두 개의 스위칭 파형 (KiCad ngspice). 스위치는 켜지는 시간 tr 동안 저항이 매끈하게 변하고 포화 전류(12A 가정)가 있는 모델"""
import numpy as np, json, ngs
def buck(vin, vo, f, L, rh, rl, lloop, cin, cout, esl, iout, tr, coss, isat=12., lin=20e-9, sn=None):
    T = 1 / f; D = vo / vin + iout * rh / vin; dt = 8e-9 + tr / 4; ton = D * T; n = 24
    return f'''* buck
V1 vs 0 {vin}
Rs vs a0 0.05
Ls a0 a {lin} ic={iout * vo / vin}
Rc1 {'a0' if lin > 1e-7 else 'a'} c1x 0.7
Cc1 c1x 0 47u ic={vin}
Ci a ci {cin} ic={vin}
Rci ci 0 3m
Lh a d {lloop}
Rlh a d 50
Bh d sw I=(1e-4+{isat}*V(gh)*V(gh))*tanh(V(d,sw)/({rh}*(1e-4+{isat}*V(gh)*V(gh))))
Bl sw 0 I=(1e-4+{isat}*V(gl)*V(gl))*tanh(V(sw)/({rl}*(1e-4+{isat}*V(gl)*V(gl))))
Dl 0 sw dm
Dh sw d dm
.model dm D(is=1e-12 n=1 rs=0.1 tt=1n cjo=30p)
Co sw 0 {coss}
Coh d sw {coss/2}
Vgh gh 0 PULSE(0 1 100n {tr} {tr} {ton-tr} {T})
Vgl gl 0 PULSE(1 0 {100e-9-dt-tr} {tr} {tr} {ton+2*dt} {T})
Lo sw o1 {L} ic={iout - (vin-vo)*D*T/L/2}
Ro o1 o 0.04
{'' if not sn else 'Rsn sw sn1 %g%cLsn sn1 sn2 1.5n%cCsn sn2 0 %g' % (sn[0], 10, 10, sn[1])}
Cw sw ow 8p
Rw ow o 50
Leo o c1 {esl}
Reo c1 c2 2m
Cou c2 0 {cout} ic={vo}
Il o 0 {iout}
.ic v(o)={vo} v(c2)={vo} v(a)={vin} v(a0)={vin} v(ci)=0 v(d)={vin}
.options reltol=1e-3 method=gear
.tran 0.1n {n*T} {(n-3)*T} 0.2n uic
.end'''
def per(x, r):
    """마지막 한 주기의 크기 (느린 흐름은 뺌)"""
    n = int(round(1 / r)); y = x[-n:]; return float(np.ptp(y - np.linspace(y[0], y[-1], n)))
out = {}; W = {}
U1 = dict(vin=12, vo=5, f=1.1e6, L=4.7e-6, rh=.125, rl=.068, lloop=2.71e-9, cin=10e-6, cout=30e-6, esl=.7e-9, iout=1.11, lin=2.2e-6); U2 = dict(vin=5, vo=3.33, f=1.5e6, L=2.2e-6, rh=.1, rl=.06, lloop=2.95e-9, cin=3e-6, cout=15e-6, esl=1.2e-9, iout=.3)
for tag, p, tr, co in (('U1 천천히 켬', U1, 25e-9, 120e-12), ('U1 빨리 켬', U1, 5e-9, 120e-12), ('U2 고치기전 천천히', {**U2, 'lloop': 4.9e-9}, 20e-9, 80e-12), ('U2 고치기전 빨리', {**U2, 'lloop': 4.9e-9}, 5e-9, 80e-12), ('U2 천천히 켬', U2, 20e-9, 80e-12), ('U2 빨리 켬', U2, 5e-9, 80e-12), ('U2 천천히+스너버', {**U2, 'sn': (4.7, 470e-12)}, 20e-9, 80e-12), ('U2 빨리+스너버', {**U2, 'sn': (4.7, 470e-12)}, 5e-9, 80e-12), ('U2 빨리+스너버 2.2옴 1n', {**U2, 'sn': (2.2, 1e-9)}, 5e-9, 80e-12)):
    log = ngs.run(buck(**p, tr=tr, coss=co)); t, sw, o, a, d = [ngs.vec(x) for x in ('time', 'v(sw)', 'v(o)', 'v(a)', 'v(d)')]; t = t - t[0]
    q = np.linspace(0, t[-1], 2000000); S = np.interp(q, t, sw); e = np.nonzero((S[:-1] < .9 * p['vin']) & (S[1:] >= .9 * p['vin']))[0][0]; s0 = np.nonzero(S[:e] < .1 * p['vin'])[0][-1]; rise = (q[e] - q[s0]) * 1e9
    if len(t) < 100: print('\n'.join(log[-12:]))
    g = np.linspace(0, t[-1], 400000); O = np.interp(g, t, o); k = 2000; lp = np.convolve(O, np.ones(k) / k, 'same')[k:-k]; n20 = max(1, int(17.5e-9 / (g[1]))); b20 = np.convolve(O, np.ones(n20) / n20, 'same')[k:-k]
    r = dict(SW상승_ns=round(float(rise), 1), SW최고=round(float(sw.max()), 1), SW최저=round(float(sw.min()), 1), 칩속VIN최고=round(float(d.max()), 1), 출력리플_20MHz_mVpp=round(per(b20, p['f'] * g[1]) * 1e3, 1), 출력튐_mVpp=round(float(np.ptp(np.convolve(O, np.ones(max(1, int(.9e-9 / g[1]))) / max(1, int(.9e-9 / g[1])), 'same')[k:-k])) * 1e3, 1), 출력평균=round(float(O.mean()), 2), 입력리플_mVpp=round(per(np.convolve(np.interp(g, t, a), np.ones(n20) / n20, 'same')[k:-k], p['f'] * g[1]) * 1e3, 1)); out[tag] = r; W[tag] = np.c_[t, sw, o, a]; print(tag, r, flush=True)
json.dump(out, open('../스위칭_결과.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1); np.savez_compressed(r'C:\Users\hamst\AppData\Local\Temp\claude\s\620056849571\scratchpad\sw.npz', **W)
