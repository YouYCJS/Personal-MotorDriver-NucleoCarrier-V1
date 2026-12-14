"""USB <-> 12V 전환 3판: sim_pwr 에 U3 전류 제한 · 저전압 차단 · 천천히 켜기, U4 천천히 켜기(출력 1V 아래에서만), U5, MODE 연결 두 가지를 더함. 값은 TPS2116 · TPS2051C · TPS3839 데이터시트
mode 'pr1' = MODE 를 VIN1 에 (U5 가 낮으면 VIN2 만), 'auto' = MODE 를 PR1 과 묶음 (U5 가 낮으면 둘 중 높은 쪽. 진리표 MODE 0.35V 아래 · PR1 낮음)
mode 'gate' = MODE 는 VIN1. PR1 은 U3 출력에서 R3 15k / R4 100k 로 올리고, U5 가 낮고 U6(+5V 감지)이 높을 때만 트랜지스터가 내림 -> 12V 쪽이 정상일 때만 넘어감. bev = [(시각, 12V 있음?)]
마디: 0 ST-LINK 5V, 1 U3 입력, 2 U3 출력, 3 VIN1, 4 C10 속, 5 VOUT, 6 C13 속, 7 E5V, 8 벅 5V, 9 VIN2, 10 R38 속, 11 R39 속"""
import numpy as np
def sim(events, mode='pr1', vusb=5., vbuck=5., buck=True, iload=.5, istl=.1, ron=.055, rsw=.11, tsw=8e-6, lc=.5e-6, rc=.1, cst=2e-6, c8=1e-6, c9=1e-6, c10=7e-6, r10=1., l4=2.2e-6, dcr=.05, r5x=.333, lp=4.7e-6, dcp=.034,
        r_usb=.062, r_lim=.025, r_5=.049, r_e5=.052, c12=56e-6, c13=100e-6, esr=.5, cnuc=4.7e-6, c5=30e-6, leq=1e-6, c31=3.5e-6, r38=1., c32=7e-6, vit=4.38, tpd=2e-5, trel=.2, ios=.85, t3=5.5e-4, tss=1.7e-3, hy=.01,
        usb0=True, e0=None, ok0=True, tend=1e-3, dt=4e-8, pre=3e-4, vload=2.5, bev=(), vit6=4.38, tpd6=2e-5, trel6=.2, ok6=None, tbr=4e-3, i5=.3, vref=1., td=1e-3):
    n = 12; C = np.array([cst, c8, c9, 2e-8, c10, 2e-8, c13, cnuc, c5, 2e-8, c31, c32]); C[5] += c12; G0 = np.diag(C / dt)
    def R(G, a, b, r): g = 1 / max(r, 1e-3); G[a, a] += g; G[b, b] += g; G[a, b] -= g; G[b, a] -= g
    R(G0, 0, 1, r_usb); R(G0, 3, 4, r10); R(G0, 5, 6, esr); R(G0, 5, 7, r_e5); R(G0, 1, 10, r38); R(G0, 2, 11, 1.)
    g4 = 1 / (l4 / dt + r_lim + dcr); R(G0, 2, 3, 1 / g4); gc = 1 / (lc / dt + rc)
    # 벅 5V - r_5 - (R34~R36 || L5) - VIN2. r_5 를 R 과 L 앞에 함께 두는 대신 각각에 넣어 근사 (전류가 작은 항)
    R(G0, 8, 9, r5x + r_5); gp = 1 / (lp / dt + dcp + r_5); R(G0, 8, 9, 1 / gp); G0[8, 8] += 1e-3; inv = {}; bon = bool(buck); tb = -9.; vs0 = vbuck; k6 = bool(buck) if ok6 is None else ok6; lo6 = hi6 = None
    def M(u, a, b, bon):      # a: U3 off/on/lim/ramp, b: U4 0 · 1 · 2 (켜짐) · 11 · 12 (천천히 켜기)
        if (u, a, b, bon) not in inv:
            G = G0.copy()
            if bon: G[8, 8] += dt / leq
            if u: G[0, 0] += gc
            if a == 'on': R(G, 1, 2, rsw)
            if a == 'ramp': G[2, 2] += 1 / rsw; G[1, 2] -= 1 / rsw
            if b in (1, 2): R(G, 3 if b == 1 else 9, 5, ron)
            if b > 10: q = 3 if b == 11 else 9; G[5, 5] += 1 / ron; G[q, 5] -= 1 / ron
            inv[u, a, b, bon] = np.linalg.inv(G)
        return inv[u, a, b, bon]
    U = vusb - .1 if usb0 else 0.; vb = vbuck if buck else 0.; e = e0 if e0 is not None else (U if usb0 and ok0 else vb); v = np.array([U, U, U, U, U, e, e, e, vb, vb, U, U]); i4 = ic = ip = il = 0.
    ok = ok0; lo = hi = None; a = 'on' if U > 3.6 else 'off'; tr3 = 0.; over = None; sel = 1 if ok and usb0 else (1 if mode == 'auto' and v[3] > v[9] else 2); tc = -1.; blk = False; ss = None; b_prev = 0 if e0 is not None or not ok0 else sel; N = int(tend / dt); K = int(pre / dt); o = []; nsw = 0; rst = 0; pw = -9. if max(U, vb) > 1.6 else None; uv = 0
    if not ok0: hi = -pre if usb0 else None
    for k in range(-K, N):
        t = k * dt; u = usb0
        for te, s_ in events:
            if t >= te: u = s_
        for te, s_ in bev:
            if t >= te > t - dt: bon = s_; il = 0.; tb = t; vs0 = v[8]
        vbt = min(vbuck, 5. * (t - tb) / tbr)      # 켤 때 4ms 동안 오름. 남은 전압보다 낮을 때는 벅이 쉼
        drv = bon and vbt >= min(v[8], vbuck) - .02 if bev and t - tb < tbr + 1e-3 else bon
        # U6 (+5V)
        if v[8] < vit6: lo6 = t if lo6 is None else lo6; hi6 = None
        elif v[8] > vit6 + .044: lo6 = None; hi6 = t if hi6 is None else hi6
        if k6 and lo6 is not None and t - lo6 >= tpd6: k6 = False; hi6 = None
        if not k6 and hi6 is not None and t - hi6 >= trel6: k6 = True
        # U5
        if v[1] < vit: lo = t if lo is None else lo; hi = None
        elif v[1] > vit + .044: lo = None; hi = t if hi is None else hi
        if ok and lo is not None and t - lo >= tpd: ok = False; rst += 1; hi = None
        if not ok and hi is not None and t - hi >= trel: ok = True
        # U4 고르기
        want = (1 if v[3] > 1.15 * vref and (ok or not k6) else 2) if mode == 'gate' else 1 if ok else 2 if mode == 'pr1' else (1 if v[3] > v[9] + (hy if sel == 2 else -hy) else 2)
        if want != sel: sel = want; tc = t; blk = False; ss = None; nsw += t > 0
        top = max(v[3], v[9])      # td: 칩 전원이 처음 1.6V 를 넘은 뒤 켜기 전 기다림 (데이터시트 5V 1ms, 1.8V 1.4ms)
        if top < 1.5 and pw is not None: pw = None; uv += t > 0 and v[5] > .2
        if top > 1.6 and pw is None: pw = t
        vin = v[3] if sel == 1 else v[9]; dv = v[5] - vin; blk = dv > (.017 if blk else .042); b = 0
        if (t - tc >= tsw or tc < 0) and pw is not None and t - pw >= td and vin > (1.5 if b_prev else 1.6) and not blk:
            if b_prev == 0 and ss is None and v[5] < 1.: ss = (t, v[5])
            if ss: vr = ss[1] + 5. * (t - ss[0]) / tss; b = sel + 10; ss = ss if vr < vin else None; b = b if ss else sel
            else: b = sel
        if b == 0 and (vin <= 1.6): ss = None
        b_prev = b
        # U3
        if a == 'off' and v[1] > 3.75: a = 'ramp'; tr3 = t; v3r0 = v[2]
        if a != 'off' and v[1] < 3.6: a = 'off'
        if a == 'ramp':
            v3 = v3r0 + 5. * (t - tr3) / t3
            if v3 >= v[1]: a = 'on'
        i3 = (v[1] - v[2]) / rsw if a == 'on' else (v3 - v[2]) / rsw if a == 'ramp' else 0.; aa = a
        if a in ('on', 'ramp'):
            if i3 > ios: over = t if over is None else over
            else: over = None
            if over is not None and (t - over >= 2e-6 or a == 'ramp'): aa = 'lim'
            if a == 'ramp' and i3 < 0: aa = 'off'
        h = C / dt * v; a4 = g4 * l4 / dt * i4; h[2] -= a4; h[3] += a4; ap = gp * lp / dt * ip; h[8] -= ap; h[9] += ap
        if u: ac = gc * (vusb + lc / dt * ic); h[0] += ac
        else: ic = 0.
        if aa == 'lim': h[1] -= ios; h[2] += ios
        if aa == 'ramp': h[2] += v3 / rsw; h[1] -= v3 / rsw
        if b > 10: h[5] += vr / ron; h[3 if b == 11 else 9] -= vr / ron
        h[0] -= istl * (v[0] > 3); h[7] -= iload * min(1., max(0., (v[7] - vload + .3) / .3)) + .002 * (v[7] > .3)
        h[8] -= i5 * (v[8] > 2.5) * bool(bev)
        if drv: h[8] += il + dt / leq * vbt
        v = M(u, aa, b, drv) @ h; i4 = g4 * (v[2] - v[3]) + a4; ip = gp * (v[8] - v[9]) + ap
        if u: ic = ac - gc * v[0]
        il = max(0., il + dt / leq * (vbt - v[8])) if drv else 0.
        i = 0. if b == 0 else ((v[3] if b == 1 else v[9]) - v[5]) / ron if b < 10 else (vr - v[5]) / ron
        if k >= 0: o.append((t, v[7], i, v[3], v[9], v[5], v[1], v[2], sel, ok, b))
    return np.array(o, float), dict(전환=nsw, U5꺼짐=rst, 저전압=uv)
def show(nm, w, d, t0=0.): q = w[w[:, 0] >= t0]; print('%-44s E5V 최저 %.2f 끝 %.2f | U4 최대 %.2fA (4A 넘은 %.1fus) | 핀 최고 %.2f | USB 쪽 최저 %.2f | %s' % (nm, q[:, 1].min(), q[-1, 1], abs(q[:, 2]).max(), (abs(q[:, 2]) > 4).sum() * 4e-2, q[:, 3:8].max(), q[:, 6].min(), d), flush=True)
if __name__ == '__main__':
    for m in ('pr1', 'auto'):
        print('=====', m)
        show('12V 있음, USB 뽑기 (sim_pwr 검산)', *sim([(1e-4, False)], m), 1e-4)
        show('USB 만, 처음 꽂기 (U5 늦게 2ms 로 줄임)', *sim([(1e-4, True)], m, buck=False, usb0=False, ok0=False, e0=0., trel=2e-3, tend=7e-3, pre=1e-5))
        for e in (.5, 1.1, 2., 3., 4.): show('USB 만, E5V %.1fV 남았을 때 U5 가 켬' % e, *sim([], m, buck=False, ok0=False, e0=e, trel=5e-5, pre=1e-6, tend=2e-3, vload=2.5))
        for d in (2e-5, 6e-5, 1e-4, 2e-4, 4e-4): show('USB 만, 접촉이 %dus 끊김' % (d * 1e6), *sim([(1e-4, False), (1e-4 + d, True)], m, buck=False, tend=4e-3), 1e-4)
        show('12V 있음, USB 60us 끊김', *sim([(1e-4, False), (1.6e-4, True)], m, trel=2e-3, tend=4e-3), 1e-4)
