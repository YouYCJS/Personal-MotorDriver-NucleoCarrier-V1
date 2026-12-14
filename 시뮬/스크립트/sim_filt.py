"""L3-C2 거르개와 U1(일정 전력 부하)이 서로 흔들지 않는지: 부하가 1W -> 6.3W 로 튈 때 U1 입력 전압 + 임피던스 비교"""
import numpy as np, ngs, json
out = {}
for c2 in (7e-6, 18e-6):
    for esr in (.05, .2, .7, 1.5):
        w = 2 * np.pi * np.logspace(3, 6, 4000); s = 1j * w; zs = s * 1e-6 + .1; z1 = 1 / (s * 47e-6) + esr; a = 1 / (1 / zs + 1 / z1) + s * 2.2e-6 + .05; Z = np.abs(1 / (1 / a + s * c2)).max()
        ngs.run(f'''* f
V1 s 0 12
Rs s s1 0.1
Ls s1 a 1u
R1 a a1 {esr}
C1 a1 0 47u
L3 a b1 2.2u
R3 b1 b 0.05
C2 b 0 {c2}
Vp p 0 PULSE(1 6.3 200u 1u 1u 1 2)
Bp b 0 I=V(p)/max(V(b),4)
.options reltol=1e-5
.tran 50n 1500u 0 50n
.end'''); t, v = ngs.vec('time'), ngs.vec('v(b)'); q = t > 2e-4; e = t > 1.3e-3
        k = 'C2 %.1fuF ESR %.2f' % (c2 * 1e6, esr); out[k] = dict(최대임피던스_ohm=round(float(Z), 2), U1입력저항_ohm=round(12 ** 2 / 6.3, 1), 최저V=round(float(v[q].min()), 2), 최고V=round(float(v[q].max()), 2), 끝흔들림_mV=round(float(np.ptp(v[e])) * 1e3, 2)); print(k, out[k])
json.dump(out, open('../거르개안정_결과.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
