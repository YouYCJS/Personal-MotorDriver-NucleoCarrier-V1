"""부하 급변 · 12V 로 켤 때. 평균 모델: 인덕터 전류는 기울기 · 전류 제한, 전압 되먹임은 PI. 칩 속 보상값은 공개돼 있지 않아 대역폭 fc 를 낮게 · 보통 두 가지로 가정
켤 때: U1 소프트 스타트 4ms, U2 0.9ms (데이터시트). U4 는 5V 가 ucon 을 넘으면 저항만 있는 스위치로 바로 이어진다고 봄 (칩의 천천히 켜기는 뺌 = 나쁜 쪽)"""
import json
def run(vin, vo, L, C, fc, ilim, load, tend, ss=0., e5=False, ucon=2., dt=2e-8, dly=.5e-6):
    v = 0. if ss else vo; i = load(0., v); ig = i; ve = vc = 0.; on = False; kp = 6.283 * fc * C; ki = kp * 6.283 * fc / 8; lo = hi = v; im = iu = 0.; iref = i; res = None
    for k in range(int(tend / dt)):
        t = k * dt; r = vo * min(1, t / ss) if ss else vo; e = r - v; x = ig + kp * e
        if 0 < x < ilim or x * e < 0: ig += ki * e * dt
        iref += (min(max(x, 0), ilim) - iref) * dt / dly
        s = (iref - i) / dt; s = min(max(s, -v / L - .3 / L), max(vin - v, 0) / L); i = max(i + s * dt, 0.)
        u4 = 0.
        if e5:                                # U4 -> C12 6uF + C4.7, C13 100uF (ESR 0.5), Nucleo 부하
            on = on or v > ucon
            if on: u4 = (v - ve) / .1
            ic = (ve - vc) / .5; ve += (u4 - ic - (.5 if ve > 3 else 0)) * dt / 10.7e-6; vc += ic * dt / 100e-6; iu = max(iu, u4)
        v += (i - load(t, v) - u4) * dt / C; hi = max(hi, v); im = max(im, i)
        if not ss and t > 5e-6: lo = min(lo, v)
    return dict(최저V=round(lo, 3) if not ss else None, 최고V=round(hi, 3), 끝V=round(v, 3), 인덕터최대A=round(im, 2), **({'U4최대A': round(iu, 2), 'E5V끝': round(ve, 2)} if e5 else {}))
if __name__ == '__main__':
    out = {}
    for fn, f1, f2 in (('느린 되먹임', 25e3, 50e3), ('보통', 50e3, 100e3)):
        st = lambda a, b: (lambda t, v: b if 2e-5 < t < 2.2e-4 else a)
        out['5V 0.2A-1.1A-0.2A, ' + fn] = run(12, 5, 4.7e-6, 30e-6, f1, 2.5, st(.2, 1.1), 5e-4)
        out['3.3V 0.05A-0.3A-0.05A, ' + fn] = run(5, 3.33, 2.2e-6, 15e-6, f2, 3, st(.05, .3), 5e-4)
        out['12V 켜기 5V 쪽, ' + fn] = run(12, 5, 4.7e-6, 36e-6, f1, 2.5, lambda t, v: .6 if v > 3 else 0., 6e-3, ss=4e-3, e5=True)
        out['12V 켜기 3.3V 쪽, ' + fn] = run(5, 3.33, 2.2e-6, 15e-6, f2, 3, lambda t, v: .15 if v > 2 else 0., 2e-3, ss=.9e-3)
    for k, r in out.items(): print(k, r)
    json.dump(out, open('../부하급변_켜기_결과.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
