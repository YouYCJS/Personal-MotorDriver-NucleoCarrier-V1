"""12V 선으로 나가는 노이즈 + 방사 어림. 기준선은 CISPR 32 B급 (방사 3m 환산, 전도 150k~30MHz 평균값)"""
import numpy as np, json, math; from pcbgrid import cg
f0 = 1.1e6; D = .43; IL, dI = 1.11, .56; E0 = 8.854e-12; eta = 377.; r = 3.; LP = json.load(open('../고리_결과.json', encoding='utf-8'))
dB = lambda x: 20 * np.log10(np.maximum(x, 1e-12) * 1e6)
def trap(A, n, f, D, tr): return np.abs(2 * A * D * np.sinc(n * D) * np.sinc(n * f * tr)) / 2 ** .5        # rms
def env(A, n, f, D, tr): return 2 * A / (math.pi * n) * np.minimum(1, 1 / (math.pi * n * f * tr)) / 2 ** .5    # 봉우리선(최악)
def cinf(sw):
    """판 전체와 SW 덩어리를 같은 전위 1V 로 둘 때 SW 쪽에 모이는 전하 = 바깥(케이블 쪽 공통 모드)과의 용량"""
    P = []
    for x in np.arange(2.5, 110, 5):
        for y in np.arange(2.5, 135, 5):
            if 65 < x < 80 and y < 20:
                P += [(x + a, y + b, 0, 1., 0) for a in np.arange(-2, 2.1, 1) for b in np.arange(-2, 2.1, 1)]
            else: P.append((x, y, 0, 5., 0))
    x0, y0, w, d, hh = sw; e = .5; m = len(P); X = np.arange(x0 + e / 2, x0 + w, e); Y = np.arange(y0 + e / 2, y0 + d, e); Z = np.arange(.3 + e / 2, .3 + hh, e)
    P += [(a, b, .3 + hh, e, 1) for a in X for b in Y] + [(a, b, .3, e, 1) for a in X for b in Y] + [(a, b, c, e, 1) for a in X for b in (y0, y0 + d) for c in Z] + [(a, b, c, e, 1) for a in (x0, x0 + w) for b in Y for c in Z]
    P = np.array(P); q = P[:, :3] * 1e-3; s = P[:, 3] * 1e-3; R = np.sqrt(((q[:, None] - q[None]) ** 2).sum(2)); R = np.maximum(R, 1e-9); M = 1 / (4 * math.pi * E0 * R); M[np.diag_indices(len(P))] = 3.525 / (4 * math.pi * E0 * s)
    Q = np.linalg.solve(M, np.ones(len(P))); return Q[P[:, 4] == 1].sum(), Q.sum()
cl, cb = cinf((68.7, 8.5, 5., 5., 4.)); csw = .5 * cl + 10e-6 * cb / (2 * .11 * .135)    # 인덕터 몸통은 전위가 반쯤, SW 구리 약 10mm2
print('판 전체 용량 %.2f pF, 인덕터 %.1f fF → SW 바깥 용량 %.1f fF' % (cb * 1e12, cl * 1e15, csw * 1e15))
out = {'SW바깥용량_fF': round(csw * 1e15, 1)}; W = {}
lim = lambda f: np.where(f < 230e6, 40., 47.)
def fss(n, rbw):
    """주파수 분산 +-6%: 퍼진 폭(이웃 배수와 겹치면 f0)에 대한 측정 폭의 비"""
    return np.minimum(1, np.sqrt(rbw / np.minimum(.12 * n * f0, f0)))
OLD = json.load(open('../남은것해결전/고리_결과_닫힌고리.json', encoding='utf-8')); NEW = LP
for tag, tr, Lf, sp, Cc, LP in (('L3 없을 때', 2e-9, 0, 1, 5e-6, OLD), ('남은것 해결 전', 2e-9, 2.2e-6, 1, 10e-6, OLD), ('지금', 2e-9, 2.2e-6, 1, 10e-6, NEW), ('지금, 빨리 켬', 1e-9, 2.2e-6, 1, 10e-6, NEW), ('지금, 분산 없다고 봄', 2e-9, 2.2e-6, 0, 10e-6, NEW), ('지금, 부품 나쁜 쪽 (L3 1.5uH, C2·C27 7uF)', 2e-9, 1.5e-6, 1, 7e-6, NEW)):
    n = np.arange(1, 900); f = n * f0; w = 2 * math.pi * f; Ih = env(IL + dI / 2, n, f0, D, tr); Ir = env(IL, n, f0, D, tr); Vs = env(12., n, f0, D, tr)
    # 전도: 전류원 → C2 → 선 → C1 → D2 → 선 → TVS → 케이블(LISN 한 선 50옴||50uH, 두 선 직렬)
    s = 1j * w; par = lambda *z: 1 / sum(1 / q for q in z); zl = 2 * par(50 + 0 * s, s * 50e-6); z2 = 1 / (s * Cc) + 3e-3 + s * 1e-9; z1 = 1 / (s * 47e-6) + .7 + s * 5e-9; zt = 1 / (s * 500e-12) + s * 2e-9; zd = par(.08 + 0 * s, 1 / (s * 200e-12))
    A = par(zt, zl); Bz = zd + s * 16e-9 + A; C1 = par(z1, Bz); zf = par(s * Lf, 1 / (s * 5e-12), 2e3 + 0 * s) if Lf else 0 * s; Dz = s * 4e-9 + zf + C1; va = Ih * par(z2, Dz); vl = va * C1 / Dz * A / Bz; line = np.abs(vl) / 2 * (fss(n, 9e3) if sp else 1); c = f <= 30e6
    # 방사 1: 판의 고리(자기 모멘트), 땅 반사 x2
    k = w / 3e8; e1 = 2 * eta * k ** 2 * LP['U1']['모멘트_mm2'] * 1e-6 * Ir / (4 * math.pi * r)
    n2 = np.arange(1, 660); f2 = n2 * 1.5e6; I2 = env(.16, n2, 1.5e6, .67, tr);  # 켤 때 약 0, 끌 때 0.32A 로 끊김: 두 모서리 평균
    e2 = 2 * eta * (2 * math.pi * f2 / 3e8) ** 2 * LP['U2']['모멘트_mm2'] * 1e-6 * I2 / (4 * math.pi * r)
    # 방사 2: 케이블이 안테나 (반파장 공진, 73옴). 구동 = SW 전계 전류 + GND 면 전압
    e3 = 2 * 60 / r * (w * csw * Vs); e4 = 2 * 60 / r * (w * LP['U1']['GND면_nH'] * 1e-9 * Ir / 73); e6 = 2 * 60 / r * (2 * math.pi * f2 * LP['U2']['GND면_nH'] * 1e-9 * I2 / 73); e5 = 2 * 60 / r * np.abs(vl) / 20 / 73; e34 = np.sqrt((e3 + e4) ** 2 + e5 ** 2); q_ = fss(n, 120e3) if sp else 1; e1, e34, e3, e4, e5 = [z * q_ for z in (e1, e34, e3, e4, e5)]; rr = f >= 30e6; tot = np.sqrt(e1 ** 2 + e34 ** 2 + np.interp(f, f2, e2) ** 2 + np.interp(f, f2, e6) ** 2)
    mg = lim(f) - dB(tot); i = np.nonzero(rr)[0][np.argmin(mg[rr])]; cf = np.where(f < 5e6, 46., 50.); j = np.argmin((cf - dB(line))[c])
    out[tag] = dict(전도_기본파_dBuV=round(float(dB(line[0])), 1), 전도_여유최소_dB=round(float((cf - dB(line))[c].min()), 1), 전도_주파수MHz=round(float(f[j]) / 1e6, 1), 전선_1M_mVrms=round(float(np.abs(vl[0])) * 1e3, 2), 방사_여유최소_dB=round(float(mg[i]), 1), 방사_주파수MHz=round(f[i] / 1e6), 성분_dBuV_m=dict(U1고리=round(float(dB(e1[i])), 1), U2고리=round(float(dB(np.interp(f[i], f2, e2))), 1), 케이블_SW=round(float(dB(e3[i])), 1), 케이블_GND=round(float(dB(e4[i])), 1), 케이블_U2GND=round(float(dB(np.interp(f[i], f2, e6))), 1), 케이블_12V=round(float(dB(e5[i])), 1)), 여유_30_100_229_300_600MHz=[round(float(np.interp(q, f, mg)), 1) for q in (30e6, 100e6, 229e6, 300e6, 600e6)])
    W[tag + 'c'] = np.c_[f[c], dB(line)[c]]; W[tag + 'r'] = np.c_[f[rr], dB(tot)[rr]]; print(tag, out[tag])
# 아래층 V3.5 48V 스위칭이 받침판 뒷면 선에 주는 영향 (35mm 아래). V3.5 스위칭 고리 300mm2 · 30A · 30ns 가정
q = E0 * 48 / 35e-3
for nm, ln, C in (('nTRIP', 186, 30e-12), ('I_SB', 140, 1e-9)):
    ve = q * ln * 1e-3 * .25e-3 * 2 / C; Bf = 4e-7 * math.pi * 30 * 300e-6 / (2 * math.pi * 50e-3 ** 3); vm = Bf * ln * 1e-3 * 1.6e-3 * .5 / 30e-9; out['V3.5→' + nm] = dict(전계_mV=round(ve * 1e3, 2), 자계_mV=round(vm * 1e3, 1)); print('V3.5 →', nm, out['V3.5→' + nm])
json.dump(out, open('../전자파_결과.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1); np.savez(r'C:\Users\hamst\AppData\Local\Temp\claude\s\620056849571\scratchpad\emi.npz', **W)
