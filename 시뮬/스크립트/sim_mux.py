"""USB <-> 12V(벅 5V) 전환 시뮬. 후진 오일러, 스위치 상태별 선형 회로. TPS2116 값은 데이터시트 SLVSFG1A"""
import numpy as np, json
TSW, VRCB_R, VRCB_F = 8e-6, .042, .017
def sim(r_usb=.064, r_lim=.025, r_e5=.052, l5=25e-9, c11=1e-6, r_5=.047, vref=1.0, rtop=47e3, rbot=15e3, iload=.5, istl=.1, c13=100e-6, esr=.5, leq=.34e-6, vusb=5.0,
        ron=.055, r_sw=.11, buck=True, unplug=1e-4, replug=None, tend=6e-4, dt=1e-8, vbuck=5.0, r34=.333, c12=6e-6, cnuc=4.7e-6, c5=30e-6, tsw=TSW, rise=0.):    # r34: C11 과 U4 VIN2 사이 저항
    # 마디: 0 USB 입력, 1 U4 VIN1, 2 U4 VOUT(C12), 3 C13 속, 4 Nucleo E5V, 5 벅 출력(C4 C5), 6 U4 VIN2(C11)
    C = np.array([2e-6, 2e-6, c12, max(c13, 1e-9), cnuc, c5, c11]); n = 7; cache = {}
    th = vref * (rtop + rbot) / rbot
    def mat(st):
        if st not in cache:
            G = np.diag(C / dt)
            def R(a, b, r): g = 1 / r; G[a, a] += g; G[b, b] += g; G[a, b] -= g; G[b, a] -= g
            R(0, 1, r_usb + r_lim + r_sw); R(2, 3, esr); R(2, 4, r_e5); R(5, 6, r_5 + l5 / dt)
            if st[0]: G[0, 0] += 1 / .1                    # USB 전원 + 케이블 0.1옴
            if st[1] == 1: R(1, 2, ron)
            if st[1] == 2: R(6, 2, ron + r34)
            G[5, 5] += dt / leq + 0 if buck else 1e-3      # 벅: 유도성 출력 임피던스
            cache[st] = np.linalg.inv(G)
        return cache[st]
    v = np.array([vusb, vusb - .15, vusb - .2, vusb - .2, vusb - .25, vbuck if buck else 0, vbuck if buck else 0]); il = 0.; i5 = 0.; sel = 1; tchg = -1; blk = False
    N = int(tend / dt); out = np.zeros((N, 5)); pre = int(4e-4 / dt)
    for k in range(-pre, N):
        t = k * dt; usb = t < unplug or (replug is not None and t >= replug)
        want = 1 if v[1] > th else 2
        if want != sel and t - tchg > 0: sel = want; tchg = t; blk = False
        vin = v[1] if sel == 1 else v[6]
        blk = (v[2] - vin > VRCB_F) if blk else (v[2] - vin > VRCB_R)
        sw = sel if (t - tchg >= tsw or tchg < 0) and not blk else 0
        rhs = C / dt * v
        if usb: rhs[0] += vusb * (min(1., (t - replug) / rise) if rise and replug is not None and t >= replug else 1.) / .1
        rhs[0] -= istl * (v[0] > 3); rhs[4] -= iload * (v[4] > 2.5)
        if buck: rhs[5] += il + dt / leq * vbuck
        ge = 1 / (r_5 + l5 / dt); s5 = ge * l5 / dt * i5; rhs[5] -= s5; rhs[6] += s5
        v = mat((usb, sw)) @ rhs; i5 = ge * (v[5] - v[6]) + s5
        if buck: il += dt / leq * (vbuck - v[5]); 
        i4 = (v[1] - v[2]) / ron if sw == 1 else (v[6] - v[2]) / (ron + r34) if sw == 2 else 0
        if k >= 0: out[k] = t, v[4], v[5], i4, v[1]
    return out, th
if __name__ == '__main__':
    res = []; W = {}
    def case(name, **kw):
        o, th = sim(**kw); e = o[:, 1]; a = o[:, 0] > kw.get('unplug', 1e-4)
        r = dict(조건=name, 문턱V=round(th, 2), E5V_최저=round(float(e[a].min()), 2), E5V_끝=round(float(e[-1]), 2), 벅5V_최저=round(float(o[a, 2].min()), 2), U4_최대A=round(float(abs(o[a, 3]).max()), 1), 회복_us=round(float((e[a] < 4.5).sum() * 1e-2), 0), 초과4A_us=round(float((abs(o[a, 3]) > 4).sum() * 1e-2), 2))
        res.append(r); W[name] = o[::10]; print(r, flush=True)
    case('USB 뽑기, 보통')
    case('USB 뽑기, VREF 최소', vref=.92); case('USB 뽑기, VREF 최대', vref=1.08)
    case('USB 뽑기, VREF 최소 · 벅 느림 · ESR 1', vref=.92, leq=2.1e-6, esr=1.)
    case('USB 뽑기, VREF 최소 · C13 없음', vref=.92, c13=0)
    case('USB 뽑기, ESR 0.2', esr=.2, leq=2.1e-6)
    case('USB 뽑기, 부하 0.3A', iload=.3)
    case('USB 다시 꽂기, 순간에 5V', replug=5e-4, tend=1.2e-3); case('USB 다시 꽂기, U3 천천히 켜짐 0.5ms', replug=5e-4, tend=1.5e-3, rise=5e-4)
    case('예전 33k/10k, VREF 최소', rtop=33e3, rbot=10e3, vref=.92); case('예전 33k/10k, 보통', rtop=33e3, rbot=10e3)
    case('R34 없을 때, 보통', r34=0.); case('R34 없을 때, VREF 최소', r34=0., vref=.92)
    json.dump(res, open('../전환_결과.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    np.savez_compressed(r'C:\Users\hamst\AppData\Local\Temp\claude\s\620056849571\scratchpad\mux.npz', **W)
    # USB 만 있을 때: VIN1 전압이 문턱 위에 남는가
    print('USB만: 정지 상태 전압표')
    tab = []
    for nm, ru, rl, re in (('고치기 전', .191, .048, .152), ('고친 뒤', .064, .025, .052)):
        for vb in (5.0, 4.75, 4.5):
            for i in (.3, .5):
                for tag, rsw, ron in (('보통', .097, .037), ('최악', .154, .060)):
                    v1 = vb - i * (ru + rl + rsw); ve = v1 - i * (ron + re); tab.append((nm, vb, i, tag, round(v1, 3), round(ve, 3))); print(*tab[-1])
    json.dump(tab, open('../USB만_전압표.json', 'w', encoding='utf-8'), ensure_ascii=False)
