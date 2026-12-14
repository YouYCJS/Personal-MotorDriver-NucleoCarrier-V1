"""스위칭 전류 고리: U1(AP63205)-C28·C2·C27, U2(TLV62569)-C25·C6. cap = [(상자, 세로인지)]
12-10 저녁에 고침: 예전에는 칩 가운데가 끊긴 고리라 빠진 전류 조각이 GND 면 값에 섞였고 가로 방향만 봤음. 이제 닫힌 고리, 가로 · 세로 합, 격자 3가지 + 큰 상자 중 가장 나쁜 값"""
from peec_closed import *; import json, sys
def go(pb, c1, c2=(((54.6, 9.95, 55.4, 12.4), 1), ((56.4, 10., 57.6, 12.8), 1))):
    M = load(pb); u1 = dict(box=(76.3, 9.75, 79.7, 10.35), pins=[(76.2, 9.7, 77., 10.4), (79., 9.7, 79.8, 10.4)]); u2 = dict(box=(50.3, 10.7, 53.7, 12.2), pins=[(50.2, 10.7, 51.3, 11.3), (52.7, 11.65, 53.8, 12.25)]); out = {}
    for k, vin, cap, ic, a, b in (('U1', '/12V_BK', c1, u1, (70., 2., 86., 16.), (66., .5, 90., 20.5)), ('U2', '+5V', c2, u2, (46., 5., 62., 19.), (42., .5, 66., 22.5))):
        r = [run(M, q, vin, list(cap), ic, h) for q, h in ((a, .5), (a, .4), (a, .33), (b, .5))]; out[k] = dict(L_nH=float(max(q['L'] for q in r)), 모멘트_mm2=max(q['m'] for q in r), GND면_nH=round(max(math.hypot(q['x'], q['y']) for q in r), 4), 각각=[{n: float(v) for n, v in q.items()} for q in r]); print(k, out[k], flush=True)
    return out
NEW1 = [((76.9, 8.1, 79.1, 8.9), 0), ((74.65, 5.65, 78.65, 7.25), 0), ((74.65, 3.15, 78.65, 4.75), 0)]; OLD1 = [((76., 6.6, 80., 8.2), 0), ((74.7, 4.15, 78.7, 5.75), 0)]
if __name__ == '__main__':
    old = len(sys.argv) > 1; json.dump(go(sys.argv[1] if old else '../../KiCad/Nucleo_Carrier_V1.kicad_pcb', OLD1 if old else NEW1), open(sys.argv[2] if old else '../고리_결과.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
