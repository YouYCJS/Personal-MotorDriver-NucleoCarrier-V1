"""D2 논리의 PR1 전압 (ngspice). 켜짐 기준 0.92~1.08V. U5 · U6 출력은 낮을 때 0.4V, 높을 때 VDD-0.4~VDD 로 나쁘게"""
import ngs, json
out = {}
for nm, want, usb, v5, ok, k6 in (('USB 정상 + 12V', 1, 5, 5, 1, 1), ('USB 불안 + 12V', 0, 4.3, 5, 0, 1), ('USB 불안 + 12V (USB 4.45, 5V 5.1)', 0, 4.45, 5.1, 0, 1), ('USB 만, U5 아직', 1, 5, 0, 0, 0), ('USB 만, 정상', 1, 5, 0, 1, 0), ('USB 낮음 4.45 정상 + 5V 5.1', 1, 4.45, 5.1, 1, 1), ('USB 만, 3V 로 처짐', 1, 3, 0, 0, 0), ('12V 만', 0, 0, 5, 0, 1)):
    L = []
    for T in (-20, 25, 85):
        for bf in (40, 300):
            for lo in (0., .4):
                for hi in (0., .4):
                    e = usb - hi if ok else (lo if usb > .6 else 0.); b = v5 - hi if k6 else 0.; drv = 'RU5 x e 50\nVU5 x 0 %g' % e if usb > .6 else 'RU5 e 0 1e9'
                    ngs.run(f'* logic\nVL lim 0 {usb}\nR3 lim pr 15k\nR4 pr 0 100k\nV6 k 0 {b}\nR40 k b 100k\nQ1 pr b e QN\nR41 e 0 15k\n{drv}\n.model QN NPN(IS=6.7f BF={bf} VAF=74 BR=.74 RC=1 RB=10)\n.options temp={T}\n.op\n.end'); L.append((float(ngs.vec('pr')[0]), float(ngs.vec('e')[0])))
    a = [x[0] for x in L]; ok_ = min(a) > 1.08 if want else max(a) < .92; out[nm] = dict(PR1최저=round(min(a), 3), PR1최고=round(max(a), 3), 맞음=ok_); print(nm, out[nm], 'USB_OK 마디 최고 %.2f' % max(x[1] for x in L))
json.dump(out, open('../논리_결과.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
