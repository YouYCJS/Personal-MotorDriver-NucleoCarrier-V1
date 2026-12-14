"""다른 층 사이 간섭: 아날로그 · nTRIP 선 바로 위아래(옆으로 0.6mm 안)로 PWM 이 지나는 길이 -> 튀는 전압 어림. 1.6mm 판, 선끼리 정전용량 15pF/m (넉넉히)"""
import pcbnew, collections, json; from xtalk import tr, P, T, dist, A
C = 15e-12; out = {}
for n in A:
    c = collections.Counter(); cn = 30e-12 if n == 'nTRIP' else 1e-9
    for t in tr:
        if t.GetNetname() != '/' + n: continue
        L = T(t.GetLength()); k = max(1, int(L / .1)); a, b = t.GetStart(), t.GetEnd()
        for i in range(k):
            f = (i + .5) / k; x, y = T(a.x) + f * T(b.x - a.x), T(a.y) + f * T(b.y - a.y)
            for m in {q.GetNetname() for q in P if q.GetLayer() != t.GetLayer() and dist(x, y, q) < .6}: c[m] += L / k
    s = sum(c.values()); w = max(c.values(), default=0)
    out[n] = dict(겹친길이_mm=round(s, 1), 한선최대_mm=round(w, 1), 한꺼번에_mV=round(3.3 * C * s * 1e-3 / cn * 1e3, 2)); print(n, out[n])
json.dump(out, open('../층사이간섭_결과.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
