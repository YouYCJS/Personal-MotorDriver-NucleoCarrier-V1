"""sim_sw.py 의 벅 회로 + SW 최고 전압"""
import ngs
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
def peak(p, tr, co):
    log = ngs.run(buck(**p, tr=tr, coss=co)); v = ngs.vec('v(sw)'); assert len(v) > 100, log[-5:]; return float(v.max())
