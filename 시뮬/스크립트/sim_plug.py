"""12V 를 꽂는 순간 C2 전압, L3 유무 비교 (ngspice). C2 정격 25V"""
import numpy as np, ngs, json
out = {}
def run(L3, lc, esr, c1, c2, rise):
    ngs.run(f'''* plug
V1 s 0 PWL(0 0 1u 0 {1e-6 + rise} 12.6)
Rc s s1 0.05
Lc s1 p {lc}
Dz1 0 z1 tv
Dz2 p z1 tv2
.model tv D(bv=17.5 ibv=1m rs=0.3 cjo=500p)
.model tv2 D(rs=0.05 cjo=500p)
Rl p 0 100
D2 p a ds
.model ds D(is=2e-6 n=1.05 rs=0.05 cjo=300p)
R1 a a1 {esr}
C1 a1 0 {c1}
L3 a b1 {L3}
R3 b1 b 0.04
C2 b 0 {c2}
Rx b 0 5k
.options reltol=1e-4
.tran 20n 400u 0 20n
.end'''); return [ngs.vec(x) for x in ('time', 'v(p)', 'v(a)', 'v(b)')]
for nm, L, CS in (('L3 없음, C2', 5e-9, (5e-6, 9e-6)), ('L3 + C2', 2.2e-6, (5e-6, 9e-6)), ('지금: L3 + C2 + C27', 2.2e-6, (7e-6, 10e-6, 18e-6))):
    r = {}
    for lc in (.3e-6, 1e-6, 2e-6):
        for esr in (.2, .7, 1.5):
            for c2 in CS: t, p, a, b = run(L, lc, esr, 47e-6, c2, 1e-7); r['%.1fuH esr%.1f C2 %.0fu' % (lc * 1e6, esr, c2 * 1e6)] = round(float(b.max()), 1)
    out[nm] = r; print(nm, 'C2 최고', max(r.values()), r)
json.dump(out, open('../꽂는순간_결과.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
