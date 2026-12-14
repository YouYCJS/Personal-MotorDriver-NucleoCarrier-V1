"""USB <-> 12V 전환 2판 (12-10 저녁). sim_mux 보다 자세함: 케이블 인덕턴스, U3 앞뒤 콘덴서 따로, U4 앞 코일(L4 · L5) + 콘덴서에 직렬 저항, USB 접촉이 튀는 경우.
U4 는 켜지는 순간 바로 저항이 되는 이상 스위치(나쁜 쪽). TPS2116 · TPS2051C · AP63205 값은 데이터시트"""
import numpy as np
VR, VF = .042, .017
def sim(events, vusb=5., vbuck=5., iload=.5, istl=.1, vref=1., rt=47e3, rb=15e3, ron=.055, rsw=.11, tsw=8e-6, lc=.5e-6, rc=.1, cst=2e-6, c8=1e-6, c9=1e-6, c10=1e-6, r10=0., l4=0., c11=1e-6, r11=1., l5=0., r5x=0., dcr=.05,
        r_usb=.063, r_lim=.025, r_5=.035, r_e5=.052, c12=6e-6, c13=100e-6, esr=.5, cnuc=4.7e-6, c5=30e-6, leq=1e-6, buck=True, tend=1e-3, dt=2e-8, pre=4e-4, out_r=0., lp=0., dcp=.034, c28=0., r28=1., pr=2, rise=0., sup=None, ex=()):
    """ex = [(마디, C, 직렬 R)]: 울림 누르는 콘덴서
    sup = (기준 전압, 떨어질 때 지연, 다시 켤 때 지연): TPS3839K50 이 U4 를 고름 (되올림 폭 44mV). 없으면 R3/R4 나눔
    events: [(시각, USB 연결?)]. 마디 0 ST-LINK 쪽 5V, 1 U3 입력, 2 U3 출력(LIM), 3 U4 VIN1, 4 C10 속, 5 VOUT, 6 C13 속, 7 E5V, 8 벅 5V, 9 U4 VIN2, 10 C11 (R34 앞), 11 C12 앞, 12 VIN2 쪽 콘덴서 속"""
    n = 13 + len(ex); C = np.array([cst, c8, max(c9, 1e-9), 1e-9, c10, 1e-9, c13, cnuc, c5, 1e-9, max(c11, 1e-9), c12, c28 or 1e-12] + [q[1] for q in ex]); G0 = np.diag(C / dt)
    def R(G, a, b, r): g = 1 / max(r, 1e-3); G[a, a] += g; G[b, b] += g; G[a, b] -= g; G[b, a] -= g
    R(G0, 0, 1, r_usb); R(G0, 1, 2, rsw); R(G0, 3, 4, r10); R(G0, 5, 11, out_r); R(G0, 11, 6, esr); R(G0, 11, 7, r_e5); R(G0, 9, 12, r28); [R(G0, q[0], 13 + j, q[2]) for j, q in enumerate(ex)]; n5 = 9 if l5 else 10; R(G0, 9, 10, r11 if l5 else r5x)
    gl = [1 / ((l4 or 5e-9) / dt + r_lim + (dcr if l4 else 0)), 1 / ((l5 or 25e-9) / dt + r_5 + (dcr + r5x if l5 else 0)), 1 / (lc / dt + rc)]; LL = [(l4 or 5e-9), (l5 or 25e-9), lc]
    for (a, b), g in zip(((2, 3), (8, n5)), gl): R(G0, a, b, 1 / g)
    G0[8, 8] += dt / leq if buck else 1e-3; gp = 1 / (lp / dt + dcp) if lp else 0.; ip = 0.
    if lp: R(G0, 10, 9, 1 / gp)
    th = vref * (rt + rb) / rb; inv = {}
    def M(u, s):
        if (u, s) not in inv:
            G = G0.copy()
            if u: G[0, 0] += gl[2]
            if s == 1: R(G, 3, 5, ron)
            if s == 2: R(G, 9, 5, ron)
            inv[u, s] = np.linalg.inv(G)
        return inv[u, s]
    vb = vbuck if buck else 0.; d = (iload) * .2; v = np.array([vusb - .05, vusb - .07, vusb - .1, vusb - .12, vusb - .12, vusb - .15, vusb - .15, vusb - .18, vb, vb, vb, vusb - .15, vb] + [vusb - .1 if q[0] < 8 else vb for q in ex]); i4, i5, ic, il = iload, 0., iload + istl, 0.; sel = 1; tc = -1.; lo_ = hi_ = None; th = sup[0] if sup else th; blk = False; N = int(tend / dt); K = int(pre / dt); out = np.zeros((N, 11)); ev = sorted(events)
    for k in range(-K, N):
        t = k * dt; u = True; ton = -1.
        for te, st in ev:
            if t >= te: u = st; ton = te if st else -1.
        vs = 3. + (vusb - 3.) * min(1., (t - ton) / rise) if rise and ton > 0 else vusb      # rise: 3V 에서 천천히 오름 (U3 켜짐)
        if sup:
            want = sel
            if v[pr] < sup[0]: lo_ = t if lo_ is None else lo_
            elif v[pr] > sup[0] + .044: lo_ = None
            if v[pr] > sup[0] + .044: hi_ = t if hi_ is None else hi_
            elif v[pr] < sup[0]: hi_ = None
            if sel == 1 and lo_ is not None and t - lo_ >= sup[1]: want = 2
            if sel == 2 and hi_ is not None and t - hi_ >= sup[2]: want = 1
        else: want = 1 if v[pr] > th else 2
        if want != sel: sel = want; tc = t; blk = False
        vin = v[3] if sel == 1 else v[9]; dv = v[5] - vin; blk = dv > VF if blk else dv > VR; s = sel if (t - tc >= tsw or tc < 0) and not blk else 0
        h = C / dt * v; a4 = gl[0] * LL[0] / dt * i4; a5 = gl[1] * LL[1] / dt * i5; h[2] -= a4; h[3] += a4; h[8] -= a5; h[n5] += a5
        ap = gp * lp / dt * ip; h[10] -= ap; h[9] += ap
        if not u: ic = 0.
        else: ac = gl[2] * (vs + lc / dt * ic); h[0] += ac
        h[0] -= istl * (v[0] > 3); h[7] -= iload * (v[7] > 2.5)
        if buck: h[8] += il + dt / leq * vbuck
        v = M(u, s) @ h; i4 = gl[0] * (v[2] - v[3]) + a4; i5 = gl[1] * (v[8] - v[n5]) + a5; ip = gp * (v[10] - v[9]) + ap
        if u: ic = ac - gl[2] * v[0]
        if buck: il += dt / leq * (vbuck - v[8])
        if k >= 0: out[k] = t, v[7], v[8], ((v[3] if s == 1 else v[9]) - v[5]) / ron if s else 0., v[3], v[9], v[5], s, v[pr], v[1], v[2]
    return out, th
if __name__ == '__main__':
    W = dict(vref=.92, ron=.037, vbuck=5.05, vusb=5.25, rsw=.097); N = dict(r5x=.25, r_5=.025, l4=2.2e-6)
    U = dict(l4=2.2e-6, r10=1., c10=7e-6, r_5=.025, l5=2.2e-6)
    U = dict(l4=2.2e-6, r10=1., c10=7e-6, r_5=.04); P = dict(U, r5x=.333)
    for nm, kw in (('고치기 전', dict(r5x=.333, r_5=.041)), ('고친 판', dict(P, r_5=.049, lp=4.7e-6))):
        for cn, c in (('보통', {}), ('나쁜 쪽', W), ('나쁜쪽 ESR0.1', dict(W, esr=.1, cnuc=10e-6, c12=9e-6)), ('나쁜쪽 ESR1', dict(W, esr=1., cnuc=3e-6, c12=4e-6))):
            q = {**kw, **c}; o, th = sim([(1e-4, False)], **q); a = o[:, 0] > 1e-4; tb = o[np.argmax(o[:, 8] < th), 0]; br = []; vm = [o[:, 4:7].max(0)]
            for d in (2e-6, 9e-6, 2e-5, 6e-5, 2e-4):
                w, _ = sim([(1e-4, False), (tb + d, True)], **q, pre=2e-4, tend=tb + d + 1.5e-4); z = w[:, 0] > tb + d; i = abs(w[z, 3]); br.append('%.1f/%.2fus' % (i.max(), (i > 4).sum() * .02)); vm.append(w[:, 4:7].max(0))
            print('%-22s %-12s 뽑기 %.1fA E5V최저 %.2f | 튐 %s | VIN1 VIN2 VOUT 최고 %s' % (nm, cn, abs(o[a, 3]).max(), o[a, 1].min(), br, np.max(vm, 0).round(2)), flush=True)
