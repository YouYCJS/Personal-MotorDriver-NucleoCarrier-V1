"""sim_plug.py 의 꽂기 회로"""
import ngs
def run(L3, lc, esr, c1, c2, rise, v=12.6):
    ngs.run(f'''* plug
V1 s 0 PWL(0 0 1u 0 {1e-6 + rise} {v})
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
def plug(l3, lc, esr, c2, v): return float(run(l3, lc, esr, 47e-6, c2, 1e-7, v)[3].max())
