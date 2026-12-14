"""12-11 R21~R24 (ACS 전류 신호 직렬 저항) 100R vs 1K 비교.
경로: ACS37220 출력 → V3.5 R18 1K → C15 4.7nF → 케이블 → 받침판 Rc → C14 1nF → STM32 ADC 핀
1) 전원 켜는 순간 역류: MCU VDD = 0V, 핀 보호 다이오드로 들어가는 전류 (ACS 출력 0A 일 때 1.65V, 가장 나쁜 2.97V)
2) 신호 지연: 전류 계단에 대한 ADC 핀 응답 (10~90% 시간, 0.5LSB(12bit) 안정 시간)
3) 샘플링 오차: ADC 가 다른 채널(0V 또는 3.3V)을 읽고 넘어와 이 채널을 샘플할 때 생기는 오차
가정 [추정]: ADC 샘플 콘덴서 4pF · 스위치 저항 300Ω, ADC 클럭 36MHz, 케이블 0.3µH · 0.05Ω · 30pF, ACS 출력 저항 1Ω
사용: python sim_adc.py   (KiCad python)"""
import json, numpy as np, ngs
RCS = (100., 1000.)
FCK = 36e6; CSH = 4e-12; RSW = 300.
def net(rc, body, tend, step):
    return f'''* adc
{body}
R18 a b 1k
C15 b 0 4.7n
Lc b c 0.3u
Rcab c d 0.05
Ccab d 0 30p
Rc d p {rc}
C14 p 0 1n
.tran {step} {tend}
.end'''
out = {}
# 1) 역류
for vacs in (1.65, 2.97):
    for rc in RCS:
        ngs.run(net(rc, f'Vs s 0 {vacs}\nRo s a 1\nDc p 0 dclamp\n.model dclamp D(Is=1e-14 N=1.05 Rs=5)', 200e-6, 50e-9))
        i = (ngs.vec('v(d)')[-1] - ngs.vec('v(p)')[-1]) / rc
        out[f'역류_ACS{vacs}V_R{int(rc)}_mA'] = round(i * 1e3, 3)
# 2) 계단 응답 (0 → 1V 바뀜, ACS 내부 응답 제외)
for rc in RCS:
    ngs.run(net(rc, 'Vs s 0 PWL(0 0 1n 1)\nRo s a 1', 60e-6, 10e-9))
    t, v = ngs.vec('time'), ngs.vec('v(p)')
    t10, t90 = t[np.argmax(v >= .1)], t[np.argmax(v >= .9)]
    bad = np.nonzero(abs(v - 1) > .5 / 4096 * 3.3)[0]
    out[f'계단_R{int(rc)}'] = dict(오름us=round((t90 - t10) * 1e6, 2), 지연50us=round(t[np.argmax(v >= .5)] * 1e6, 2), 안정12bit_us=round(t[bad[-1]] * 1e6, 1))
# 3) 샘플링 오차: 노드 1.65V 정상 상태에서 Csh(전 채널 값 0 또는 3.3V)를 붙였다 뗌, 20kHz 반복
for rc in RCS:
    for cyc in (2.5, 8.5, 16.5, 32.5, 64.5):
        ts = cyc / FCK; row = []
        for vpre in (0., 3.3):
            T = 50e-6
            body = f'''Vs s 0 1.65
Ro s a 1
Vg g 0 PULSE(0 1 {T} 1n 1n {ts} {T})
Vpre q 0 {vpre}
Sw p h g 0 sw
.model sw SW(Ron={RSW} Roff=1e12 Vt=0.5)
Sp h q gp 0 sw
Vgp gp 0 PULSE(0 1 {T - 0.2e-6} 1n 1n {0.15e-6} {T})
Csh h 0 {CSH}'''
            ngs.run(net(rc, body, 5 * T, ts / 50 if ts < 1e-6 else 20e-9))
            t, vh = ngs.vec('time'), ngs.vec('v(h)')
            k = np.argmin(abs(t - (4 * T + ts)))
            row.append((vh[k] - 1.65) * 1e3)
        out[f'샘플오차_R{int(rc)}_{cyc}cyc_mV'] = [round(x, 2) for x in row]
print(json.dumps(out, ensure_ascii=False, indent=1))
json.dump(dict(가정='Csh 4pF · Rsw 300Ω · ADC 36MHz · 케이블 0.3µH/30pF · ACS Ro 1Ω · 보호 다이오드 Is 1e-14 [추정]', 결과=out), open('../ADC입력_결과.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
