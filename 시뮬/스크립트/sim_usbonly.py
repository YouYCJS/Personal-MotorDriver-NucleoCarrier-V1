"""12V 없이 USB 로만 켰을 때 꺼졌다 켜지는지. 전압은 Nucleo CN12-8 핀에서, 부하 0.5A 때 값"""
import json, numpy as np; from sim_mux import sim
OLD, NEW = dict(r_usb=.191, r_lim=.048, r_e5=.152), dict(r_usb=.064, r_lim=.025, r_e5=.052); out = []; W = {}
for tag, R, RT, RB in (('고치기 전', NEW, 33e3, 10e3), ('고친 뒤', NEW, 47e3, 15e3)):      # 12-10 최종: R3/R4 33k/10k -> 47k/15k
    for vn, vr in (('보통', 1.0), ('문턱 최고', 1.08)):
        for il in (.3, .5):
            rs = R['r_usb'] + R['r_lim'] + .154; need = vr * (RT + RB) / RB + il * rs
            row = dict(판=tag, 칩=vn, 부하A=il, 필요한_USB전압=round(need, 2), 시뮬={})
            for vp in (4.4, 4.5, 4.6, 4.7, 4.75, 4.8, 4.85, 4.9, 5.0):
                o, _ = sim(**R, rtop=RT, rbot=RB, vref=vr, iload=il, r_sw=.154, vusb=vp + .1 * (il + .1), buck=False, unplug=1, tend=1.5e-3, dt=2e-8)
                e = o[o[:, 0] > 7e-4]; off = float((abs(e[:, 3]) < 1e-9).mean())
                row['시뮬'][vp] = '유지' if off == 0 else '끊김(최저 %.1fV)' % e[:, 1].min()
                if il == .5 and vr > 1 and vp == 4.7: W[tag] = o[::5]
            out.append(row); print(row, flush=True)
json.dump(out, open('../USB단독_결과.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
np.savez_compressed(r'C:\Users\hamst\AppData\Local\Temp\claude\s\620056849571\scratchpad\usbonly.npz', **W)
