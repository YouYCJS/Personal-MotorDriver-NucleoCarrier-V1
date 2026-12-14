import numpy as np, math; from PIL import Image, ImageDraw; from plot import F, SC, cmap
def ax(d, box, xs, ys, fx, fy, xl, yl):
    x0, y0, x1, y1 = box
    for v in ys: d.line((x0, fy(v), x1, fy(v)), fill='#ddd'); d.text((x0 - 48, fy(v) - 11), '%g' % v, font=F(16), fill='black')
    for v in xs: d.line((fx(v), y0, fx(v), y1), fill='#eee'); d.text((fx(v) - 12, y1 + 5), '%g' % v, font=F(16), fill='black')
    d.text((x1 - 60, y1 + 26), xl, font=F(16), fill='black'); d.text((x0 - 48, y0 - 28), yl, font=F(16), fill='black'); d.rectangle(box, outline='#888')
e = np.load(SC + 'emi.npz'); im = Image.new('RGB', (1500, 620), 'white'); d = ImageDraw.Draw(im)
for k, (ttl, x0, lo, hi, xs, ys, key) in enumerate((('12V 선으로 나가는 노이즈', 80, 1, 30, (1, 2, 5, 10, 20, 30), range(-20, 101, 20), 'c'), ('방사 어림 (3m)', 820, 30, 1000, (30, 100, 230, 500, 1000), range(-10, 61, 10), 'r'))):
    b = (x0, 90, x0 + 630, 540); ys = list(ys); fx = lambda f, x0=x0, lo=lo, hi=hi: x0 + 630 * math.log(f / lo) / math.log(hi / lo); fy = lambda v, a=ys[0], z=ys[-1]: 540 - 450 * (v - a) / (z - a); d.text((x0, 12), ttl, font=F(24), fill='black'); ax(d, b, xs, ys, fx, fy, 'MHz', 'dBµV' if key == 'c' else 'dBµV/m')
    L = ((1, 46), (5, 46), (5, 50), (30, 50)) if key == 'c' else ((30, 40), (230, 40), (230, 47), (990, 47)); d.line([(fx(a), fy(v)) for a, v in L], fill='black', width=3)
    for j, (n, c) in enumerate((('남은것 해결 전', '#d2502d'), ('지금', '#1f5fbf'))): w = e[n + key]; w = w[(w[:, 0] < hi * 1e6)]; d.line([(fx(a / 1e6), fy(max(v, ys[0]))) for a, v in w], fill=c, width=3); y = 108 + 28 * j; d.line((x0 + 330, y, x0 + 365, y), fill=c, width=4); d.text((x0 + 372, y - 12), n, font=F(17), fill='black')
    d.line((x0 + 330, 164, x0 + 365, 164), fill='black', width=3); d.text((x0 + 372, 152), 'CISPR 32 B급 (참고선)', font=F(17), fill='black')
im.save('../전자파.png')
w = np.load(SC + 'sw.npz'); im = Image.new('RGB', (1500, 560), 'white'); d = ImageDraw.Draw(im)
for k, (n, vin, top) in enumerate((('U1', 12, 25), ('U2', 5, 12.5))):
    x0 = 80 + 740 * k; b = (x0, 80, x0 + 630, 480); d.text((x0, 8), '%s 스위칭 마디가 켜지는 순간' % n, font=F(24), fill='black'); fx = lambda t, x0=x0: x0 + 630 * (t + 10) / 50; fy = lambda v, t=top: 480 - 400 * (v + 2.5) / (t + 2.5); ax(d, b, range(-10, 41, 10), np.arange(0, top + .1, top / 5), fx, fy, 'ns', 'V')
    for j, (m, c) in enumerate(((' 천천히 켬', '#1f5fbf'), (' 빨리 켬', '#d2502d')) + (((' 빨리+스너버', '#2a9d5c'),) if n == 'U2' else ())):
        a = w[n + m]; i = np.nonzero((a[:-1, 1] < vin / 2) & (a[1:, 1] >= vin / 2))[0][0]; t = (a[:, 0] - a[i, 0]) * 1e9; q = (t > -10) & (t < 40); d.line([(fx(x), fy(v)) for x, v in zip(t[q], a[q, 1])], fill=c, width=3); d.line((x0 + 380, 100 + 28 * j, x0 + 415, 100 + 28 * j), fill=c, width=4); d.text((x0 + 422, 88 + 28 * j), m.strip() + (' (울림 억제 쪽)', ' (가장 나쁘게)', '')[j], font=F(17), fill='black')
im.save('../스위칭파형.png')
