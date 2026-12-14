"""sim_emi.py 식 그대로, 조건을 인수로. spread 0 = 분산 효과 없음, 1 = 데이터시트대로. core = 케이블 페라이트 코어 150옴(100MHz 급)"""
import numpy as np, json, math
LP = json.load(open('../고리_결과.json', encoding='utf-8')); CSW = 12.9e-15; f0 = 1.1e6
dB = lambda x: 20 * np.log10(np.maximum(np.abs(x), 1e-12) * 1e6)
def env(A, n, f, tr): return 2 * A / (math.pi * n) * np.minimum(1, 1 / (math.pi * n * f * tr)) / 2 ** .5
def emi(tr, Lf, Cc, sp, kg, IL, vin, core=150.):
    n = np.arange(1, 900); f = n * f0; w = 2 * math.pi * f; s = 1j * w; par = lambda *z: 1 / sum(1 / q for q in z); Ih = env(IL + .28, n, f0, tr); Ir = env(IL, n, f0, tr); Vs = env(vin, n, f0, tr)
    ss = lambda rbw: np.minimum(1, np.sqrt(rbw / np.minimum(.12 * n * f0, f0))) ** sp
    zl = 2 * par(50 + 0 * s, s * 50e-6); z2 = 1 / (s * Cc) + 3e-3 + s * 1e-9; z1 = 1 / (s * 47e-6) + .7 + s * 5e-9; zt = 1 / (s * 500e-12) + s * 2e-9; zd = par(.08 + 0 * s, 1 / (s * 200e-12)); A = par(zt, zl); Bz = zd + s * 16e-9 + A; C1 = par(z1, Bz); Dz = s * 4e-9 + par(s * Lf, 1 / (s * 5e-12), 2e3 + 0 * s) + C1
    vl = Ih * par(z2, Dz) * C1 / Dz * A / Bz; c = f <= 30e6; cond = (np.where(f < 5e6, 46., 50.) - dB(np.abs(vl) / 2 * ss(9e3)))[c].min()
    n2 = np.arange(1, 660); f2 = n2 * 1.5e6; I2 = env(.16, n2, 1.5e6, tr); g1, g2 = (LP[k]['GND면_nH'] * 1e-9 * kg for k in ('U1', 'U2')); rr = f >= 30e6; lim = np.where(f < 230e6, 40., 47.); out = []
    for zc in (0., core):
        q = 73 / (73 + zc); k = 40.; e1 = 2 * 377 * (w / 3e8) ** 2 * LP['U1']['모멘트_mm2'] * 1e-6 * Ir / (12 * math.pi); e2 = 2 * 377 * (2 * math.pi * f2 / 3e8) ** 2 * LP['U2']['모멘트_mm2'] * 1e-6 * I2 / (12 * math.pi)
        e34 = np.sqrt((k * w * CSW * Vs * q + k * w * g1 * Ir / 73 * q) ** 2 + (k * np.abs(vl) / 20 / 73 * q) ** 2); e6 = k * 2 * math.pi * f2 * g2 * I2 / 73 * q; S = ss(120e3)
        tot = np.sqrt((e1 * S) ** 2 + (e34 * S) ** 2 + np.interp(f, f2, e2) ** 2 + np.interp(f, f2, e6) ** 2); out.append((lim - dB(tot))[rr].min())
    return cond, out[0], out[1]
if __name__ == '__main__': print('검산 (sim_emi 지금: 전도 16.4, 방사 0.3 / 분산 없음 4.7, -5.6)', emi(2e-9, 2.2e-6, 10e-6, 1, 1, 1.11, 12), emi(2e-9, 2.2e-6, 10e-6, 0, 1, 1.11, 12))
