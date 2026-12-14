# 제어 보드 V1 (NUCLEO-H755ZI-Q 받침판) 회로도 생성 — 2026-12-09
# 사양서: ..\사양서_H745_20261209.md  /  KiCad 10, 한 장(A2)
# 통합보드 V1 스크립트(ksch.py, make_power.py 의 5V·3V3·전원선택 블록)를 그대로 가져와 씀
import os, sys, json, re
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from ksch import Lib, Sheet, U

PRJ = 'Nucleo_Carrier_V1'
D = os.path.join(os.path.dirname(HERE), 'KiCad')
MD = next(p for p in [os.path.dirname(HERE)] + [os.path.abspath(os.path.join(HERE, *['..'] * i)) for i in range(1, 6)] if os.path.basename(p) == 'MotorDriver')
INTPRO = os.path.join(MD, '통합보드_V1', 'KiCad', 'MotorDriver_Integrated_V1.kicad_pro')
MORPHO = json.load(open(os.path.join(HERE, 'nucleo144_morpho.json')))

R0603 = 'Resistor_SMD:R_0603_1608Metric'
C0603 = 'Capacitor_SMD:C_0603_1608Metric'
C0805 = 'Capacitor_SMD:C_0805_2012Metric'
C1206 = 'Capacitor_SMD:C_1206_3216Metric'
X104 = 'Murata GRM188R71H104KA93D'

LIB = Lib({})
S = Sheet(LIB, PRJ, 'V3.5 control board V1 - NUCLEO-H755ZI-Q carrier', paper='"A2"',
          comment='12V in -> AP63205 5V -> TLV62569 3V3 (V3.5) / TPS2116: USB 5V (priority) or 5V -> Nucleo E5V. Pins = integrated board V1')
n = {}


def ref(p):
    n[p] = n.get(p, 0) + 1
    return '%s%d' % (p, n[p])


def vpart(lid, val, x, ytop, fp, mpn='', top=None, bot=None, lab=None):
    p = 'C' if lid.startswith('Device:C') else ('L' if lid == 'Device:L' else 'R')
    r = ref(p)
    S.sym(lid, r, val, x, ytop + 3.81, fp=fp, mpn=mpn, lab=lab)
    if top:
        S.pwr(top, (x, ytop))
    if bot:
        S.pwr(bot, (x, ytop + 7.62))
    return r


def hpart(lid, val, xl, y, fp, mpn='', p='R', below=False):
    r = ref(p)
    S.sym(lid, r, val, xl + 3.81, y, rot=90, fp=fp, mpn=mpn, below=below)
    return r


def bus(y, xs):
    S.wire(*[(x, y) for x in xs])
    for x in xs[1:-1]:
        S.junc((x, y))


# =====================================================================
# A. 12V 입력 (Mini-Fit 2P) -> V3.5 로 그대로, 받침판 쪽은 SS34 로 역접 보호
# =====================================================================
S.text('A. 12V input (Mini-Fit Jr 2P, same as ESP board J5). 12V goes straight to V3.5 J2; carrier side through SS34', (20.32, 25.4), 1.5)
j = ref('J')
S.sym('Connector_Generic:Conn_01x02', j, '12V IN (Mini-Fit 2P)', 25.4, 45.72, rot=0, mirror='y', fp='Connector_Molex:Molex_Mini-Fit_Jr_5569-02A1_2x01_P4.20mm_Horizontal',
      mpn='Molex 39301020 (5569-02A1 right angle, LCSC alt DLL-5569-2AW C22365654)', lab=(5.08, -8.89))
p1, p2 = S.p(j, '1'), S.p(j, '2')
bus(p1[1], [p1[0], 40.64, 50.8, 60.96, 66.04, 71.12])
S.pwr('+12V', (40.64, p1[1]))
S.pwr('PWR_FLAG', (66.04, p1[1]), rot=180)
S.junc((66.04, p1[1]))
S.wire(p2, (33.02, p2[1]), (33.02, p2[1] + 7.62))
S.pwr('GND', (33.02, p2[1] + 7.62))
S.pwr('PWR_FLAG', (33.02, p2[1] + 5.08), rot=270)
S.junc((33.02, p2[1] + 5.08))
S.sym('Device:D_TVS', ref('D'), 'SMAJ15CA', 50.8, p1[1] + 3.81 + 1.27, rot=90, fp='Diode_SMD:D_SMA', mpn='Littelfuse SMAJ15CA', lab=(10.16, -1.27))
S.pwr('GND', (50.8, p1[1] + 10.16))
S.wire((50.8, p1[1]), (50.8, p1[1] + 1.27))
S.wire((50.8, p1[1] + 8.89), (50.8, p1[1] + 10.16))
S.pwr('+12V', (71.12, p1[1]))
S.text('+12V goes straight to V3.5 J2 pin 1 (J6)', (60.96, p1[1] - 7.62))
# SS34 to the carrier 12V
d = ref('D')
S.sym('Device:D_Schottky', d, 'SS34', 64.77, 60.96, rot=180, fp='Diode_SMD:D_SMA', mpn='onsemi SS34', lab=(-2.54, -5.08))
S.wire((60.96, p1[1]), (60.96, 60.96))
bus(60.96, [68.58, 76.2, 96.52])
S.label('12V_C', (86.36, 60.96))
S.wire((83.82, 60.96), (83.82, 55.88))
S.junc((83.82, 60.96))
S.pwr('PWR_FLAG', (83.82, 55.88))
S.sym('Device:C_Polarized', ref('C'), '47u 25V', 76.2, 64.77, fp='Capacitor_SMD:CP_Elec_6.3x7.7', mpn='Nichicon UCD1E470MCL1GS (LCSC C308827)', lab=(2.54, -1.27))
S.pwr('GND', (76.2, 68.58))
# 12-10: L3 = 12V 선으로 나가는 1.1MHz 노이즈 거르개 (C1 - L3 - C2). L2 와 같은 부품
S.sym('Device:L', 'L3', '2.2u 3A', 100.33, 60.96, rot=90, fp='Inductor_SMD:L_Sunlord_SWPA4030S', mpn='Magnetsyc NR4030S2R2MT (LCSC C28642351)')
bus(60.96, [104.14, 109.22, 119.38, 132.08, 139.7])
S.wire((109.22, 60.96), (109.22, 55.88))
S.pwr('PWR_FLAG', (109.22, 55.88))
S.label('12V_BK', (139.7, 60.96))
S.sym('Device:C', 'C28', '100n 50V', 132.08, 64.77, fp=C0603, mpn=X104)      # 12-10: U1 핀 바로 옆, 스위칭 전류 고리 줄이기 (방사 전자파)
S.pwr('GND', (132.08, 68.58))
S.sym('Device:C', 'C27', '10u 25V', 119.38, 64.77, fp=C1206, mpn='Samsung CL31A106KBHNNNE (LCSC C13585 basic)')    # 12-10: C2 와 나란히, 12V 노이즈 여유
S.pwr('GND', (119.38, 68.58))

# =====================================================================
# B. AP63205 5V (통합보드 make_power C 블록 그대로)
# =====================================================================
oy = 90.17 - 144.78 + 17.78
S.text('B. +5V: AP63205 (fixed 5V, 2A) from 12V_BK - same as integrated board V1', (20.32, 90.17), 1.5)
u = ref('U')
S.sym('Regulator_Switching:AP63205WU', u, 'AP63205WU', 55.88, 144.78 + oy, fp='Package_TO_SOT_SMD:TSOT-23-6', mpn='Diodes AP63205WU-7')
IN, ENa, FBa, GNDa, SWa, BSTa = S.p(u, '3'), S.p(u, '2'), S.p(u, '1'), S.p(u, '4'), S.p(u, '5'), S.p(u, '6')
bus(IN[1], [17.78, 22.86, 40.64, IN[0]])
S.label('12V_BK', (17.78, IN[1]), rot=180)
vpart('Device:C', '10u 25V', 22.86, IN[1], C1206, 'Samsung CL31A106KBHNNNE (LCSC C13585 basic)', bot='GND')
S.wire(ENa, (40.64, ENa[1]), (40.64, IN[1]))
S.pwr('GND', GNDa)
S.wire(BSTa, (68.58, BSTa[1]), (68.58, 149.86 + oy), (73.66, 149.86 + oy))
S.sym('Device:C', ref('C'), '100n 50V', 73.66, 146.05 + oy, fp=C0603, mpn=X104, lab=(2.54, 3.81))
bus(SWa[1], [SWa[0], 73.66, 78.74])
S.sym('Device:L', ref('L'), '4.7u 3A', 82.55, SWa[1], rot=90, fp='Inductor_SMD:L_Sunlord_SWPA5040S', mpn='TAI-TECH HPC5040NF-4R7M (LCSC C357070)')
bus(SWa[1], [86.36, 91.44, 99.06, 111.76, 129.54])
S.wire(FBa, (66.04, 154.94 + oy), (91.44, 154.94 + oy), (91.44, SWa[1]))
vpart('Device:C', '22u 10V', 99.06, SWa[1], C1206, 'Murata GRM31CR71A226KE15L', bot='GND')
vpart('Device:C', '22u 10V', 111.76, SWa[1], C1206, 'Murata GRM31CR71A226KE15L', bot='GND')
S.pwr('+5V', (129.54, SWa[1]))
S.pwr('PWR_FLAG', (129.54, SWa[1]), rot=180)
S.text('FB tied to VOUT (fixed 5V part). L 4.7uH, Cout 2x22uF, CBST 100nF = Diodes datasheet Fig.1', (17.78, 165.1 + oy))

# =====================================================================
# C. TLV62569 3V3 for V3.5 (통합보드 E 블록 그대로)
# =====================================================================
ox, oy3 = 160.02 - 233.68, 90.17 - 127.0
S.text('C. +3V3 for V3.5 (J2 pin 4): TLV62569 from +5V (12V side only)', (160.02, 90.17), 1.5)
u = ref('U')
S.sym('Regulator_Switching:TLV62569DBV', u, 'TLV62569DBV', 269.24 + ox, 144.78 + oy3, fp='Package_TO_SOT_SMD:SOT-23-5', mpn='TI TLV62569DBVR')
ENt, GNDt, SWt, VINt, FBt = S.p(u, '1'), S.p(u, '2'), S.p(u, '3'), S.p(u, '4'), S.p(u, '5')
bus(VINt[1], [220.98 + ox, 226.06 + ox, 238.76 + ox, 254.0 + ox, VINt[0]])
S.pwr('+5V', (220.98 + ox, VINt[1]))
S.sym('Device:C', 'C25', '100n 50V', 226.06 + ox, VINt[1] + 3.81, fp=C0603, mpn=X104)      # 12-10: U2 바로 옆, SW 튐 줄이기
S.pwr('GND', (226.06 + ox, VINt[1] + 7.62))
vpart('Device:C', '4.7u 10V', 238.76 + ox, VINt[1], C0805, 'Murata GRM21BR71A475KA73L', bot='GND')
S.wire(ENt, (254.0 + ox, ENt[1]), (254.0 + ox, VINt[1]))
S.pwr('GND', GNDt)
S.wire(SWt, (281.94 + ox, SWt[1]))
# 12-10: 스너버 (처음부터 붙임). 최악 가정에서 SW 9.7V -> 5.9V
ys = SWt[1] - 10.16
S.junc((281.94 + ox, SWt[1]))
S.wire((281.94 + ox, SWt[1]), (281.94 + ox, ys), (284.48 + ox, ys))
S.sym('Device:R', 'R33', '4.7', 288.29 + ox, ys, rot=90, fp=R0603, mpn='UNI-ROYAL 0603WAF470KT5E (LCSC C23164 basic)')
S.wire((292.1 + ox, ys), (297.18 + ox, ys))
S.sym('Device:C', 'C26', '470p 50V', 300.99 + ox, ys, rot=90, fp=C0603, mpn='FH 0603B471K500NT X7R (LCSC C1620 basic)')
S.wire((304.8 + ox, ys), (307.34 + ox, ys))
S.pwr('GND', (307.34 + ox, ys), rot=90)
S.text('R33 + C26: SW snubber (SW abs max 9V)', (312.42 + ox, ys + 1.27))
S.sym('Device:L', ref('L'), '2.2u 3A', 285.75 + ox, SWt[1], rot=90, fp='Inductor_SMD:L_Sunlord_SWPA4030S', mpn='Magnetsyc NR4030S2R2MT (LCSC C28642351)')
bus(SWt[1], [289.56 + ox, 297.18 + ox, 309.88 + ox, 327.66 + ox])
S.pwr('+3V3', (327.66 + ox, SWt[1]))
S.pwr('PWR_FLAG', (327.66 + ox, SWt[1]), rot=180)
vpart('Device:R', '100K', 297.18 + ox, SWt[1], R0603, 'UNI-ROYAL 0603WAF1003T5E (LCSC C25803 basic)')   # 12-09 기본부품: 453k/100k -> 100k/22k
vpart('Device:R', '22K', 297.18 + ox, SWt[1] + 7.62, R0603, 'UNI-ROYAL 0603WAF2202T5E (LCSC C31850 basic)', bot='GND')
S.junc((297.18 + ox, SWt[1] + 7.62))
S.wire(FBt, (279.4 + ox, FBt[1]), (279.4 + ox, SWt[1] + 7.62), (297.18 + ox, SWt[1] + 7.62))
vpart('Device:C', '22u 10V', 309.88 + ox, SWt[1], C1206, 'Murata GRM31CR71A226KE15L', bot='GND')
S.text('VOUT = 0.6 x (1 + 100k/22k) = 3.33V. V3.5 load about 0.15A (estimate)', (160.02, 165.1 + oy3 + 7.62))

# =====================================================================
# D. Nucleo E5V: USB 5V (priority) / +5V, TPS2051C current limit on USB side
# =====================================================================
S.text('D. Nucleo E5V (CN11-6, JP2 = 5-6): TPS2116 priority mux. VIN1 = USB 5V (priority, via TPS2051C 0.5A), VIN2 = +5V', (20.32, 167.64), 1.5)
# TPS2051C
yb = 190.5
u = ref('U')
S.sym('Power_Management:TPS2051CDBV', u, 'TPS2051CDBV', 63.5, yb, fp='Package_TO_SOT_SMD:SOT-23-5', mpn='TI TPS2051CDBVR')
INs, OUTs, ENs, FLs, GNs = S.p(u, '5'), S.p(u, '1'), S.p(u, '4'), S.p(u, '3'), S.p(u, '2')
xin = INs[0] - 25.4
S.wire(INs, (xin, INs[1]))
S.label('USB_5V', (xin, INs[1]), rot=180)
S.pwr('PWR_FLAG', (xin + 2.54, INs[1]), rot=180)
S.junc((xin + 2.54, INs[1]))
vpart('Device:C', '1u 10V', xin + 10.16, INs[1], C0603, 'Murata GRM188R71A105KA61D', bot='GND')
S.junc((xin + 10.16, INs[1]))
S.wire(ENs, (xin + 20.32, ENs[1]), (xin + 20.32, INs[1]))
S.junc((xin + 20.32, INs[1]))
S.nc(FLs)
S.pwr('GND', GNs)
xo = OUTs[0] + 7.62
S.wire(OUTs, (xo + 12.7, OUTs[1]))
# 12-10: L4 + (R37 1옴 + C10 10u) = USB 접촉이 튈 때 U4 로 쏟아지는 전류와 전압 튐을 줄임
S.sym('Device:L', 'L4', '2.2u 3A', xo + 16.51, OUTs[1], rot=90, fp='Inductor_SMD:L_Sunlord_SWPA4030S', mpn='Magnetsyc NR4030S2R2MT (LCSC C28642351)')
bus(OUTs[1], [xo + 20.32, xo + 25.4, xo + 30.48])
S.pwr('PWR_FLAG', (xo + 25.4, OUTs[1]))
S.label('U4_VIN1', (xo + 30.48, OUTs[1]))
vpart('Device:C', '1u 10V', xo, OUTs[1], C0603, 'Murata GRM188R71A105KA61D', bot='GND')
S.junc((xo, OUTs[1]))
S.label('USB_5V_LIM', (xo + 2.54, OUTs[1]))
S.text('USB_5V = Nucleo CN12-8 (5V_USB_STLK, raw ST-LINK USB VBUS). TPS2051C: 0.5A, current limit + reverse blocking', (20.32, yb + 17.78))
# TPS2116 (통합보드 D 블록, VIN1/VIN2 뒤바꿈)
ox2, oy2 = 0, 0
u = ref('U')
mx, my = 160.02 + 40.64, yb + 2.54
S.sym('Power_Management:TPS2116DRL', u, 'TPS2116DRL', mx, my, fp='Package_TO_SOT_SMD:SOT-583-8', mpn='TI TPS2116DRLR')
V1, PR1, MODE, V2, GNDm, VO, ST = S.p(u, '3'), S.p(u, '4'), S.p(u, '5'), S.p(u, '6'), S.p(u, '1'), S.p(u, '2'), S.p(u, '8')
xa = mx - 40.64
bus(V1[1], [xa - 12.7, xa - 10.16, xa + 27.94, V1[0]])
S.label('U4_VIN1', (xa - 12.7, V1[1]), rot=180)
S.sym('Device:R', 'R37', '1', xa - 10.16, V1[1] + 3.81, fp=R0603, mpn='UNI-ROYAL 0603WAF100KT5E (LCSC C22936 basic)')
vpart('Device:C', '10u 10V', xa - 10.16, V1[1] + 7.62, C0805, 'Murata GRM21BR71A106KA73L', bot='GND')
# PR1 은 평소 R3 이 올려 둠 (USB 쪽). Q1 이 내릴 때만 +5V 쪽으로 넘어감 (아래 D2)
S.label('USB_5V_LIM', (xa + 15.24, V1[1] + 3.81), rot=180)
vpart('Device:R', '15K', xa + 15.24, V1[1] + 3.81, R0603, 'UNI-ROYAL 0603WAF1502T5E (LCSC C22809 basic)', lab=(1.27, -1.27))
vpart('Device:R', '100K', xa + 15.24, V1[1] + 11.43, R0603, 'UNI-ROYAL 0603WAF1003T5E (LCSC C25803 basic)', bot='GND', lab=(1.27, -1.27))
S.junc((xa + 15.24, V1[1] + 11.43))
S.wire((xa + 15.24, V1[1] + 11.43), (xa + 22.86, V1[1] + 11.43), (xa + 22.86, PR1[1]), PR1)
S.label('U4_PR1', (xa + 15.24, V1[1] + 11.43), rot=180)
S.wire(MODE, (xa + 27.94, MODE[1]), (xa + 27.94, V1[1]))
yv2 = V1[1] + 25.4
# 12-10: R34~R36 1옴 x3 나란히 = 0.33옴. USB 뽑을 때 U4 순간 전류를 4A 아래로 (시뮬 30번)
yt, yl = yv2 - 2.54, yv2 + 5.08
xr = [xa + 25.4, xa + 35.56, xa + 45.72]
S.wire(V2, (xr[0], V2[1]), (xr[0], yt))
xl = xa + 55.88
bus(yt, xr + [xl, xl + 7.62, xl + 12.7])
S.pwr('PWR_FLAG', (xl + 7.62, yt))
S.label('U4_VIN2', (xl + 12.7, yt))
S.wire((xa, yv2), (xa + 10.16, yv2), (xa + 20.32, yv2), (xa + 20.32, yl), (xr[0], yl))
bus(yl, xr + [xl])
# 12-10: L5 를 R34~R36 과 나란히. 평소 전류는 L5 로 흘러 E5V 가 안 떨어지고, 순간 전류만 저항을 지남
S.sym('Device:L', 'L5', '4.7u 3A', xl, yt + 3.81, fp='Inductor_SMD:L_Sunlord_SWPA5040S', mpn='TAI-TECH HPC5040NF-4R7M (LCSC C357070)')
for r_, x_ in zip(('R34', 'R35', 'R36'), xr):
    S.sym('Device:R', r_, '1', x_, yt + 3.81, fp=R0603, mpn='UNI-ROYAL 0603WAF100KT5E (LCSC C22936 basic)')
S.text('R34-R36 (0.33R) limit U4 surge, L5 carries the DC', (xl + 12.7, yt + 5.08))
S.junc((xa + 10.16, yv2))
S.pwr('+5V', (xa, yv2))
vpart('Device:C', '1u 10V', xa + 10.16, yv2, C0603, 'Murata GRM188R71A105KA61D', bot='GND')
S.pwr('GND', GNDm)
S.nc(ST)
bus(VO[1], [VO[0], mx + 17.78, mx + 33.02, mx + 49.53, mx + 63.5, mx + 66.04])
vpart('Device:C', '10u 10V', mx + 17.78, VO[1], C0805, 'Murata GRM21BR71A106KA73L', bot='GND')
S.sym('Device:C_Polarized', ref('C'), '47u 25V', mx + 33.02, VO[1] + 3.81, fp='Capacitor_SMD:CP_Elec_6.3x7.7', mpn='Nichicon UCD1E470MCL1GS (LCSC C308827)', lab=(2.54, -1.27))
S.pwr('GND', (mx + 33.02, VO[1] + 7.62))
S.label('NUC_E5V', (mx + 66.04, VO[1]))
# 12-10: C29 · C30 = 전환 동안 E5V 를 더 버팀
for c_, x_ in (('C29', mx + 49.53), ('C30', mx + 63.5)):
    S.sym('Device:C', c_, '22u 10V', x_, VO[1] + 3.81, fp=C1206, mpn='Murata GRM31CR71A226KE15L')
    S.pwr('GND', (x_, VO[1] + 7.62))
# 12-10: U5 전압 감지 칩 (USB 가 4.27~4.45V 아래면 바로 +5V 로, 되돌아갈 때는 0.2초 기다림)
y5 = yb + 38.1
S.sym('Power_Supervisor:TPS3839DBZ', 'U5', 'TPS3839K50DBZ', 63.5, y5, fp='Package_TO_SOT_SMD:SOT-23', mpn='TI TPS3839K50DBZR (LCSC C702204)', lab=(7.62, 3.81))
vd, gd, rs = S.p('U5', '3'), S.p('U5', '1'), S.p('U5', '2')
S.label('USB_5V', vd)
S.pwr('GND', gd)
S.wire(rs, (rs[0] + 5.08, rs[1]))
S.label('USB_OK', (rs[0] + 5.08, rs[1]))
S.label('NUC_E5V', (127.0, y5 - 3.81))      # C33 도 C29 · C30 과 같은 일 (접촉이 연달아 튈 때)
S.sym('Device:C', 'C33', '22u 10V', 127.0, y5, fp=C1206, mpn='Murata GRM31CR71A226KE15L')
S.pwr('GND', (127.0, y5 + 3.81))
# 12-10: USB 선이 울릴 때 전압 튐을 누르는 콘덴서 + 1옴 (U3 앞 · 뒤)
# U3 앞은 USB 를 처음 꽂는 순간 때문에 22u x2 + 1옴 x3 나란히 (U3 입력 6.5V 아래로)
xd = [30.48, 38.1, 45.72]
for y_ in (y5 - 7.62, y5): bus(y_, xd)
S.label('USB_5V', (xd[0], y5 - 7.62))
for r_, x_ in zip(('R38', 'R42', 'R43'), xd): S.sym('Device:R', r_, '1', x_, y5 - 3.81, fp=R0603, mpn='UNI-ROYAL 0603WAF100KT5E (LCSC C22936 basic)')
for c_, x_ in (('C31', xd[0]), ('C34', xd[2])):
    S.sym('Device:C', c_, '22u 10V', x_, y5 + 3.81, fp=C1206, mpn='Murata GRM31CR71A226KE15L')
    S.pwr('GND', (x_, y5 + 7.62))
# D2. USB 가 불안하고(U5) +5V 가 정상일 때만(U6) Q1 이 PR1 을 내림. 12V 가 없으면 USB 에 그대로 남음
y6 = 365.76
S.text('D2. Changeover logic: Q1 pulls U4 PR1 low (use +5V) only when USB is bad (U5) AND +5V is good (U6)', (20.32, y6 - 20.32), 1.5)
S.sym('Power_Supervisor:TPS3839DBZ', 'U6', 'TPS3839K50DBZ', 50.8, y6, fp='Package_TO_SOT_SMD:SOT-23', mpn='TI TPS3839K50DBZR (LCSC C702204)', lab=(7.62, 3.81))
S.pwr('+5V', S.p('U6', '3')); S.pwr('GND', S.p('U6', '1')); o6 = S.p('U6', '2')
S.wire(o6, (o6[0] + 12.7, o6[1])); S.label('5V_OK', (o6[0] + 2.54, o6[1]))
S.sym('Device:R', 'R40', '100K', o6[0] + 16.51, o6[1], rot=90, fp=R0603, mpn='UNI-ROYAL 0603WAF1003T5E (LCSC C25803 basic)')
S.sym('Transistor_BJT:Q_NPN_BEC', 'Q1', 'MMBT3904', o6[0] + 30.48, o6[1], fp='Package_TO_SOT_SMD:SOT-23', mpn='MMBT3904 NPN (LCSC C20526 basic)', lab=(6.35, -1.27))
S.wire((o6[0] + 20.32, o6[1]), S.p('Q1', '1')); qc, qe = S.p('Q1', '3'), S.p('Q1', '2')
S.label('U4_PR1', qc); bus(qe[1], [qe[0], qe[0] + 12.7, qe[0] + 15.24]); S.label('USB_OK', (qe[0] + 15.24, qe[1]))
S.sym('Device:R', 'R41', '15K', qe[0] + 12.7, qe[1] + 3.81, fp=R0603, mpn='UNI-ROYAL 0603WAF1502T5E (LCSC C22809 basic)'); S.pwr('GND', (qe[0] + 12.7, qe[1] + 7.62))
for r_, c_, val, mp, n_, x_ in (('R39', 'C32', '10u 10V', 'Murata GRM21BR71A106KA73L', 'USB_5V_LIM', 101.6),):
    S.label(n_, (x_, y5 - 7.62))
    S.sym('Device:R', r_, '1', x_, y5 - 3.81, fp=R0603, mpn='UNI-ROYAL 0603WAF100KT5E (LCSC C22936 basic)')
    S.sym('Device:C', c_, val, x_, y5 + 3.81, fp=C0805, mpn=mp)
    S.pwr('GND', (x_, y5 + 7.62))
S.text('U5 watches USB_5V: below 4.27-4.45V -> +5V side if +5V is good (D2). Back to USB 0.12-0.35s after USB is steady', (xa, yv2 + 15.24))
S.text('USB only: MCU on, +5V/+3V3 off -> V3.5 drivers stay off.  12V only: MCU on +5V.  Both: USB used', (xa, yv2 + 17.78))
S.text('C13 47uF + 3x 22uF hold E5V during the switchover. Not more: U3 current limit (0.65A min) must start it', (xa, yv2 + 20.32))

# =====================================================================
# E. Nucleo morpho CN11 / CN12 (암 소켓 2x35)
# =====================================================================
NET = {
    # PWM (integrated board MCU pin map)
    'PC8': 'PWM_SA_LH', 'PA8': 'PWM_SA_LL', 'PA9': 'PWM_SA_RH', 'PA10': 'PWM_SA_RL',
    'PA11': 'PWM_SB_LH', 'PA12': 'PWM_SB_LL', 'PG6': 'PWM_SB_RH', 'PG7': 'PWM_SB_RL',
    'PE9': 'PWM_RA_LH', 'PE8': 'PWM_RA_LL', 'PE11': 'PWM_RA_RH', 'PE10': 'PWM_RA_RL',
    'PC6': 'PWM_RB_LH', 'PA5': 'PWM_RB_LL', 'PC7': 'PWM_RB_RH', 'PB0': 'PWM_RB_RL',
    # analog (12-11: PA7 PC1 PC4 PC5 are Ethernet RMII on the Nucleo -> moved to PA5 PA4 PF11 PF14 (spare AIN3 PF11 -> PA0), no Ethernet SB to cut)
    'PC0': 'I_SA', 'PA4': 'I_SB', 'PF11': 'I_RA', 'PF14': 'I_RB', 'PF9': 'V48_SENSE', 'PF6': 'NTC1_SENSE', 'PF7': 'NTC2_SENSE',
    # V3.5 trip -> HRTIM_FLT1, HRTIM_FLT2, TIM1_BKIN, TIM8_BKIN
    'PA15': 'nTRIP', 'PC11': 'nTRIP', 'PE15': 'nTRIP', 'PA6': 'nTRIP',
    # spare header
    'PD0': 'IO_PD0', 'PD1': 'IO_PD1', 'PD12': 'IO_PD12', 'PD13': 'IO_PD13', 'PD11': 'IO_PD11', 'PE12': 'IO_PE12',
    'PE13': 'IO_PE13', 'PE14': 'IO_PE14', 'PE7': 'IO_PE7', 'PE5': 'IO_PE5', 'PB8': 'IO_PB8', 'PB9': 'IO_PB9',
    # spare analog inputs (12-09: CN12 pins, ADC capable, not Ethernet/DAC)
    'PA3': 'AIN1_PA3', 'PF10': 'AIN2_PF10', 'PA0': 'AIN3_PA0', 'PB1': 'AIN4_PB1',
    # power
    '5V_EXT': 'NUC_E5V', '5V_USB_STLK': 'USB_5V', '3V3': 'NUC_3V3', 'GND': 'GND',
}
# 같은 MCU 핀이 두 자리에 나오는 곳: 한 곳만 쓴다
SKIP = {('CN12', 30), ('CN12', 28)}   # 'PB13 or PE8', 'PB14 or PE15' -> PE8 은 CN12-40, PE15 는 CN12-53 을 씀
used = {}
S.text('E. NUCLEO-H755ZI-Q morpho CN11 / CN12 (2x35 female sockets on carrier, male headers soldered under the Nucleo)', (279.4, 25.4), 1.5)
S.text('Pin map = UM2408 Table 19. CN12-12 = "PA12 or NC", CN12-14 = "PA11 or PE6" (SB choice, check on the board)', (279.4, 29.21))
S.text('Remove on Nucleo: SB21 SB29 SB26 SB27 SB100 (SB54 optional). Ethernet pins PA7 PC1 PC4 PC5 not used (12-11). Nucleo JP2 = 5-6 (E5V)', (279.4, 31.75))
for cn, cx in (('CN11', 307.34), ('CN12', 398.78)):
    r = 'J' + ('11' if cn == 'CN11' else '12')
    S.sym('Connector_Generic:Conn_02x35_Odd_Even', r, '%s morpho 2x35 socket' % cn, cx, 88.9,
          fp='Carrier:PinSocket_2x35_P2.54mm_Vertical_Nucleo', mpn='Samtec SSW-135-01-T-D (or 2.54mm 2x35 female)', lab=(-6.35, -48.26))
    for k in range(1, 71):
        nm = MORPHO[cn][str(k)]
        pos = S.p(r, str(k))
        left = (k % 2 == 1)
        name = nm.split(' or ')[0] if ' or ' in nm else nm
        if nm == 'PA11 or PE6':
            name = 'PA11'
        if nm == 'PA12 or NC':
            name = 'PA12'
        net = NET.get(name) if (cn, k) not in SKIP else None
        if net is None:
            S.nc(pos)
            continue
        used.setdefault(name, []).append('%s-%d' % (cn, k))
        if net == 'GND':
            ex = pos[0] - 5.08 if left else pos[0] + 5.08
            S.wire(pos, (ex, pos[1]))
            S.pwr('GND', (ex, pos[1]), rot=270 if left else 90)
            it = S.items[-1]
            a = it.index('(property "Value" "GND"')
            b = it.index('(effects (font (size 1.27 1.27))', a) + len('(effects (font (size 1.27 1.27))')
            S.items[-1] = it[:b] + ' (hide yes)' + it[b:]
            continue
        ex = pos[0] - 12.7 if left else pos[0] + 12.7
        S.wire(pos, (ex, pos[1]))
        S.label(net, (ex, pos[1]), rot=180 if left else 0)
        S.text(name, ((pos[0] - 12.2) if left else (pos[0] + 0.8), pos[1] - 0.6), 0.9)
missing = [p for p in NET if p not in used and p not in ('GND',)]
assert not missing, missing

# =====================================================================
# F. V3.5 connectors: XH 10P x2 (J3 stator, J103 rotor), PH 5P (J15), Mini-Fit 4P (J2)
# =====================================================================
S.text('F. To V3.5 (same pin numbers as V3.5 / ESP board, cables 1:1)', (472.44, 25.4), 1.5)
XH = ['ACS_A', 'AL_LS', 'AL_HS', 'AR_LS', 'AR_HS', 'BL_LS', 'BL_HS', 'BR_LS', 'BR_HS', 'ACS_B']
for side, tag, yc, title in (('S', 'STATOR', 55.88, 'to V3.5 J3 (stator)'), ('R', 'ROTOR', 116.84, 'to V3.5 J103 (rotor)')):
    r = ref('J') if False else ('J3' if side == 'S' else 'J4')
    S.sym('Connector_Generic:Conn_01x10', r, 'XH 10P %s' % title, 553.72, yc, fp='Connector_JST:JST_XH_S10B-XH-A_1x10_P2.50mm_Horizontal',
          mpn='JST S10B-XH-A', lab=(-7.62, -15.24))
    for k, sig in enumerate(XH, 1):
        pos = S.p(r, str(k))
        S.wire(pos, (pos[0] - 7.62, pos[1]))
        S.label('X%s_%s' % (side, sig), (pos[0] - 7.62, pos[1]), rot=180)
# J15 sensors
S.sym('Connector_Generic:Conn_01x05', 'J5', 'PH 5P to V3.5 J15 (sensors)', 553.72, 157.48, fp='Connector_JST:JST_PH_B5B-PH-K_1x05_P2.00mm_Vertical',
      mpn='JST B5B-PH-K-S', lab=(-7.62, -10.16))
for k, sig in enumerate(['XVBUS', 'XTEMP1', 'XTEMP2', 'nTRIP', 'GND'], 1):
    pos = S.p('J5', str(k))
    S.wire(pos, (pos[0] - 7.62, pos[1]))
    if sig == 'GND':
        S.pwr('GND', (pos[0] - 7.62, pos[1]), rot=270)
    else:
        S.label(sig, (pos[0] - 7.62, pos[1]), rot=180)
# J2 power to V3.5
S.sym('Connector_Generic:Conn_01x04', 'J6', 'Mini-Fit 4P to V3.5 J2', 553.72, 182.88, fp='Connector_Molex:Molex_Mini-Fit_Jr_5569-04A1_2x02_P4.20mm_Horizontal',
      mpn='Molex 39301040 (5569-04A1 right angle, LCSC alt DLL-5569-4AW C22365655)', lab=(-7.62, -8.89))
for k, sig in enumerate(['+12V', 'GND', 'GND', '+3V3'], 1):
    pos = S.p('J6', str(k))
    S.wire(pos, (pos[0] - 7.62, pos[1]))
    if sig == 'GND':
        S.pwr('GND', (pos[0] - 7.62, pos[1]), rot=270)
    elif sig in ('+3V3', '+12V'):
        S.pwr(sig, (pos[0] - 7.62, pos[1]), rot=90)
    else:
        S.label(sig, (pos[0] - 7.62, pos[1]), rot=180)
S.text('J6: 1 12V / 2 GND / 3 GND / 4 3V3 = same as ESP board J2 and V3.5 J2', (472.44, 195.58))

# =====================================================================
# G. PWM 직렬 51R (16, 12-09 기본부품으로 47R -> 51R), ADC 100R + 1nF (7), nTRIP 470K 풀다운 (V3.5 쪽 풀업이 TPS3808 MR 내부 70~90k x2 뿐이라 100K 면 High 가 2.1V 까지 내려감, 12-09)
# =====================================================================
S.text('G. PWM: 51R series (MCU side net = integrated board name, connector side = X..). V3.5 input already has 1k + dead-time RC', (279.4, 172.72), 1.5)
PW = [('S', 'AL_HS', 'PWM_SA_LH'), ('S', 'AL_LS', 'PWM_SA_LL'), ('S', 'AR_HS', 'PWM_SA_RH'), ('S', 'AR_LS', 'PWM_SA_RL'),
      ('S', 'BL_HS', 'PWM_SB_LH'), ('S', 'BL_LS', 'PWM_SB_LL'), ('S', 'BR_HS', 'PWM_SB_RH'), ('S', 'BR_LS', 'PWM_SB_RL'),
      ('R', 'AL_HS', 'PWM_RA_LH'), ('R', 'AL_LS', 'PWM_RA_LL'), ('R', 'AR_HS', 'PWM_RA_RH'), ('R', 'AR_LS', 'PWM_RA_RL'),
      ('R', 'BL_HS', 'PWM_RB_LH'), ('R', 'BL_LS', 'PWM_RB_LL'), ('R', 'BR_HS', 'PWM_RB_RH'), ('R', 'BR_LS', 'PWM_RB_RL')]
for i, (side, sig, net) in enumerate(PW):
    col, row = divmod(i, 8)
    xl = 299.72 + col * 66.04
    y = 182.88 + row * 7.62
    S.wire((xl - 7.62, y), (xl, y))
    S.label(net, (xl - 7.62, y), rot=180)
    hpart('Device:R', '51', xl, y, R0603, 'UNI-ROYAL 0603WAF510JT5E (LCSC C23197 basic)')
    S.wire((xl + 7.62, y), (xl + 15.24, y))
    S.label('X%s_%s' % (side, sig), (xl + 15.24, y))
S.text('H. Analog: 100R + 1nF at the MCU side', (439.42, 213.36), 1.5)
AN = [('XS_ACS_A', 'I_SA'), ('XS_ACS_B', 'I_SB'), ('XR_ACS_A', 'I_RA'), ('XR_ACS_B', 'I_RB'),
      ('XVBUS', 'V48_SENSE'), ('XTEMP1', 'NTC1_SENSE'), ('XTEMP2', 'NTC2_SENSE')]
for i, (xn, net) in enumerate(AN):
    col, row = divmod(i, 4)
    xl = 459.74 + col * 60.96
    y = 223.52 + row * 17.78
    S.wire((xl - 7.62, y), (xl, y))
    S.label(xn, (xl - 7.62, y), rot=180)
    hpart('Device:R', '100', xl, y, R0603, 'Yageo RC0603FR-07100RL')
    bus(y, [xl + 7.62, xl + 12.7, xl + 20.32])
    vpart('Device:C', '1n', xl + 12.7, y, C0603, 'Samsung CL10B102KB8NNNC X7R (LCSC C1588 basic)', bot='GND', lab=(2.54, 3.81))
    S.label(net, (xl + 20.32, y))
# nTRIP pull-down: V3.5 off (USB only) -> reads as tripped
S.text('nTRIP: 470K pull-down (unplugged = tripped). V3.5 pull-up is only TPS3808 MR internal ~45k, via 10K', (439.42, 299.72))
S.wire((459.74, 304.8), (467.36, 304.8))
S.label('nTRIP', (459.74, 304.8), rot=180)
vpart('Device:R', '470K', 467.36, 304.8, R0603, 'UNI-ROYAL 0603WAF4703T5E (LCSC C23178)', bot='GND')

# =====================================================================
# I. 여분 핀헤더 2x8, 고정 구멍
# =====================================================================
S.text('I. Spare header 2x10: CAN / encoder / SPI4 / UART7 / I2C1 + 4 analog in + 3V3 + 5V', (20.32, 254.0), 1.5)
S.sym('Connector_Generic:Conn_02x10_Odd_Even', 'J7', 'Spare 2x10', 60.96, 279.4, fp='Connector_PinHeader_2.54mm:PinHeader_2x10_P2.54mm_Vertical',
      mpn='2.54mm 2x10 male header', lab=(-6.35, -15.24))
SP = ['IO_PD0', 'IO_PD1', 'IO_PD12', 'IO_PD13', 'IO_PD11', 'IO_PE12', 'IO_PE13', 'IO_PE14', 'IO_PE7', 'IO_PE5', 'IO_PB8', 'IO_PB9',
      'XAIN1', 'XAIN2', 'XAIN3', 'XAIN4', 'NUC_3V3', '+5V', 'GND', 'GND']
for k, sig in enumerate(SP, 1):
    pos = S.p('J7', str(k))
    left = k % 2 == 1
    ex = pos[0] - 5.08 if left else pos[0] + 5.08
    S.wire(pos, (ex, pos[1]))
    if sig == 'GND':
        S.pwr('GND', (ex, pos[1]), rot=270 if left else 90)
    elif sig == '+5V':
        S.pwr('+5V', (ex, pos[1]), rot=270 if not left else 90)
    else:
        S.label(sig, (ex, pos[1]), rot=180 if left else 0)
S.text('Analog in: 100R + 1nF, 0..3.3V only (PA3 / PF10 / PA0 / PB1 are not 5V tolerant in analog mode)', (152.4, 288.29))
S.text('+5V = carrier AP63205 (2A, only with 12V in)', (152.4, 290.83))
for i, (xn, net) in enumerate((('XAIN1', 'AIN1_PA3'), ('XAIN2', 'AIN2_PF10'), ('XAIN3', 'AIN3_PA0'), ('XAIN4', 'AIN4_PB1'))):
    col, row = divmod(i, 2)
    xl = 160.02 + col * 50.8
    y = 299.72 + row * 17.78
    S.wire((xl - 7.62, y), (xl, y))
    S.label(xn, (xl - 7.62, y), rot=180)
    hpart('Device:R', '100', xl, y, R0603, 'Yageo RC0603FR-07100RL')
    bus(y, [xl + 7.62, xl + 12.7, xl + 20.32])
    vpart('Device:C', '1n', xl + 12.7, y, C0603, 'Samsung CL10B102KB8NNNC X7R (LCSC C1588 basic)', bot='GND', lab=(2.54, 3.81))
    S.label(net, (xl + 20.32, y))
S.text('NUC_3V3 = Nucleo 3.3V (CN11-16), not the V3.5 +3V3', (20.32, 299.72))
S.text('Mounting: H2/H4 = V3.5 H2/H4 when stacked (35mm standoffs), H1/H3 nylon bumpers on V3.5, H5-H9 Nucleo standoffs', (127.0, 254.0), 1.5)
for i in range(9):          # 12-09: 판 세로 135 로 V3.5 에 맞추며 H10 없앰 (H4 가 V3.5 H4 자리)
    S.sym('Mechanical:MountingHole', 'H%d' % (i + 1), 'M3', 127.0 + i * 12.7, 269.24, fp='MountingHole:MountingHole_3.2mm_M3',
          fields={'Note': ('V3.5 standoff' if i in (1, 3) else 'bumper on V3.5') if i < 4 else 'Nucleo standoff'}, lab=(2.54, -1.27))

# ---------------------------------------------------------------------
root = S.render([('/', None)], extra='\t(sheet_instances (path "/" (page "1")))\n\t(embedded_fonts no)\n')
root = root.replace('(date "2026-11-30")', '(date "2026-12-09")')
ids_f = os.path.join(HERE, 'uuids.json')
ids = json.load(open(ids_f)) if os.path.exists(ids_f) else {}
ids.setdefault('root', U())
json.dump(ids, open(ids_f, 'w'), indent=1)
root = root.replace('(uuid "%s")' % S.uuid, '(uuid "%s")' % ids['root'], 1)
os.makedirs(D, exist_ok=True)
open(os.path.join(D, PRJ + '.kicad_sch'), 'w', encoding='utf-8', newline='\n').write(root)
pro = json.load(open(INTPRO, encoding='utf-8'))
pro['meta']['filename'] = PRJ + '.kicad_pro'
pro['sheets'] = [[ids['root'], 'Root']]
pro['schematic']['top_level_sheets'] = [{'filename': PRJ + '.kicad_sch', 'name': 'Root', 'uuid': ids['root']}]
json.dump(pro, open(os.path.join(D, PRJ + '.kicad_pro'), 'w', encoding='utf-8'), indent=2)
print('ok', PRJ, 'morpho used:', len(used))
