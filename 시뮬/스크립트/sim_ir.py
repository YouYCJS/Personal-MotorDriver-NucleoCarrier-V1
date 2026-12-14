import json, time; from pcbgrid import *
B = pcbnew.LoadBoard(r'..\..\KiCad\Nucleo_Carrier_V1.kicad_pcb'); R = {}; V = {}
I_NUC, I_J7, I_33, I_12 = 0.5, 0.5, 0.15, 0.3      # 최대로 잡은 부하 (A)
I_33in = 3.33 * I_33 / 5 / 0.88; I5 = I_NUC + I_J7 + I_33in; I12c = I5 * 5 / 12 / 0.88
def go(tag, net, src, loads, h=0.04):
    t = time.time(); N = Net(B, net, h); d, p, j, it = N.solve(src, loads)
    R[tag] = dict(net=net, src=src, loads=loads, drop_mV={k: round(v * 1e3, 2) for k, v in d.items()}, loss_mW=round(p * 1e3, 2), J995_A_per_mm=round(j, 2))
    print(tag, R[tag], it, '%.0fs' % (time.time() - t), flush=True); V[tag] = N; return N
go('12V 입력', '+12V', 'J1.1', {'J6.1': I_12, 'D2.2': I12c})
go('12V_C', '/12V_C', 'D2.1', {'L3.1': I12c})
go('12V_BK', '/12V_BK', 'L3.2', {'U1.3': I12c})
go('5V 전체(12V로 동작)', '+5V', 'L1.2', {'L5.2': I_NUC, 'J7.18': I_J7, 'U2.4': I_33in})
go('5V U4만', '+5V', 'L1.2', {'L5.2': 0.5})
go('3V3 → V3.5', '+3V3', 'L2.2', {'J6.4': I_33})
go('USB 5V', '/USB_5V', 'J12.8', {'U3.5': 0.5})
go('USB_5V_LIM', '/USB_5V_LIM', 'U3.1', {'L4.1': 0.5})
go('U4_VIN1', '/U4_VIN1', 'L4.2', {'U4.3': 0.5})
go('U4_VIN2', '/U4_VIN2', 'L5.1', {'U4.6': 0.5})
go('E5V', '/NUC_E5V', 'U4.2+U4.7', {'J11.6': 0.5})
# GND 귀환: 부하 쪽 GND 로 들어가 J1.2 로 나감 (부호 반대여도 크기는 같음)
nucg = ['J11.8', 'J11.19', 'J11.20', 'J11.22', 'J11.49', 'J11.60', 'J12.9', 'J12.20', 'J12.39', 'J12.54', 'J12.63']
ld = {'J6.2': (I_12 + I_33) / 2, 'J6.3': (I_12 + I_33) / 2, 'J7.19': I_J7 / 2, 'J7.20': I_J7 / 2}; ld.update({k: I_NUC / len(nucg) for k in nucg})
go('GND 귀환', 'GND', 'J1.2', ld, 0.2)
json.dump(R, open('../ir_결과.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
np.savez_compressed(r'C:\Users\hamst\AppData\Local\Temp\claude\s\620056849571\scratchpad\ir.npz', **{k: V[k].grid(V[k].v) for k in V if k != '5V U4만'})
print('부하', I_33in, I5, I12c)
