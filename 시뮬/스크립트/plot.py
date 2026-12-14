import numpy as np; from PIL import Image, ImageDraw, ImageFont
SC = 'C:/Users/hamst/AppData/Local/Temp/claude/s/620056849571/scratchpad/'
F = lambda s: ImageFont.truetype('C:/Windows/Fonts/malgun.ttf', s)
def cmap(x):
    st = np.array([[40, 70, 160], [40, 160, 190], [120, 200, 90], [250, 210, 50], [215, 45, 35]], float); x = np.clip(x, 0, 1) * 4; i = np.minimum(x.astype(int), 3); f = (x - i)[..., None]
    return (st[i] * (1 - f) + st[i + 1] * f).astype(np.uint8)
def bar(d, x, y, mx, unit):
    for k in range(300): d.line((x + k, y, x + k, y + 16), fill=tuple(int(v) for v in cmap(np.array(k / 299.))))
    d.text((x, y + 20), '0', font=F(17), fill='black'); d.text((x + 250, y + 20), '%g %s' % (mx, unit), font=F(17), fill='black')
def lab(d, items, ox, oy, s):
    for t, x, y in items:
        w = d.textlength(t, font=F(17)); X, Y = ox + x * s, oy + y * s; d.rectangle((X - 3, Y - 1, X + w + 3, Y + 23), fill='white', outline='#888'); d.text((X, Y), t, font=F(17), fill='black')
# 1. 전압 강하
z = np.load(SC + 'ir.npz'); s = 7; mx = 100.; im = Image.new('RGB', (1640, 1090), 'white'); d = ImageDraw.Draw(im)
d.text((20, 10), '고친 판 배선 전압 강하 (구리 60℃, 배선마다 출발점 = 0)', font=F(26), fill='black')
for p, (ttl, nets) in enumerate((('12V 로 동작 (Nucleo 0.5A · J7 0.5A · V3.5)', ['12V 입력', '12V_C', '12V_BK', '5V 전체(12V로 동작)', '3V3 → V3.5', 'U4_VIN2', 'E5V']), ('USB 로만 동작 (Nucleo 0.5A)', ['USB 5V', 'USB_5V_LIM', 'U4_VIN1', 'E5V']))):
    ox, oy = 25 + p * 810, 95; d.text((ox, 55), ttl, font=F(20), fill='black'); a = np.full((945, 770, 3), 238, np.uint8)
    for n in nets:
        for g in z[n][::-1]:
            yy, xx = np.nonzero(~np.isnan(g)); v = -g[yy, xx] * 1e3 / mx; Y, X = (yy * .04 * s).astype(int), (xx * .04 * s).astype(int); c = cmap(v)
            for dy in (0, 1):
                for dx in (0, 1): a[np.minimum(Y + dy, 944), np.minimum(X + dx, 769)] = c
    im.paste(Image.fromarray(a), (ox, oy)); d.rectangle((ox, oy, ox + 770, oy + 945), outline='black')
    lab(d, [[('J7 5V 67mV', 78, 111), ('J6 12V 29mV', 84, 97), ('J6 3.3V 22mV', 76, 113.5 - 18 + 20 - 10), ('L5 17mV', 36, 1), ('U4 8mV', 20, 1), ('Nucleo E5V 26mV', 9, 48)], [('USB 5V 나오는 핀', 43, 55), ('U3 31mV', 4, 2), ('L4 9mV', 17, 2), ('Nucleo E5V 26mV', 9, 48)]][p], ox, oy, s)
bar(d, 1240, 14, 100, 'mV'); im.save('../전압강하.png')
# 2. 전환 파형 (12-10 감지 칩 넣은 뒤: 직전 판과 지금 판을 나쁜 쪽 값으로 비교)
from sim_pwr import sim
P = dict(iload=.5, esr=1., cnuc=3e-6, vbuck=4.95, ron=.06, tsw=12e-6, vusb=4.75, r10=1., c10=7e-6, l4=2.2e-6, lp=4.7e-6, r5x=.35, r_5=.049, r_usb=.062); im = Image.new('RGB', (1200, 640), 'white'); d = ImageDraw.Draw(im); d.text((70, 12), '12V 켜진 채 USB 를 뽑을 때 Nucleo E5V (부하 0.5A, 나쁜 쪽 부품)', font=F(24), fill='black')
X = lambda t: 80 + t * 1e6 / 600 * 1080; Y = lambda v: 580 - (v - 3.25) / 2 * 510
for v in np.arange(3.25, 5.26, .25): d.line((80, Y(v), 1160, Y(v)), fill='#ddd'); d.text((25, Y(v) - 11), '%.2f' % v, font=F(16), fill='black')
for t in range(0, 601, 100): d.text((X(t * 1e-6) - 12, 586), '%d' % t, font=F(16), fill='black')
d.text((1090, 608), '시간 µs', font=F(16), fill='black'); d.line((80, Y(3.83), 1160, Y(3.83)), fill='black', width=2); d.text((960, Y(3.83) + 4), '기준 3.83V', font=F(16), fill='black')
for y, (n, c, q) in enumerate((('감지 칩 넣기 전', '#d2502d', dict(vref=.92, c13=80e-6, c12=4e-6)), ('지금 판 (final5)', '#1f5fbf', dict(sup=(4.271, 5e-5, 1.), pr=1, c13=37.6e-6, c12=4e-6 + 33e-6, ex=((1, 26e-6, .333), (2, 5e-6, 1.)))))):
    o = sim([(1e-4, False)], **P, **q, tend=6e-4)[0]; o = o[o[:, 0] >= 0][::5]; d.line([(X(a), Y(b)) for a, b in zip(o[:, 0], o[:, 1])], fill=c, width=3); d.line((640, 490 + y * 34, 680, 490 + y * 34), fill=c, width=4); m = '%s: 최저 %.2fV' % (n, o[:, 1].min()); d.text((690, 478 + y * 34), m, font=F(18), fill='black'); print(m)
im.save('../USB뽑기_파형.png')
# 3. 온도
t = np.load(SC + 'heat.npy'); im = Image.new('RGB', (830, 1040), 'white'); d = ImageDraw.Draw(im); d.text((20, 10), '판 온도 상승 (최대 부하, 바람 없음)', font=F(22), fill='black')
im.paste(Image.fromarray(cmap(t / 25)).resize((770, 945)), (25, 80)); lab(d, [('U1 24℃', 73, 14), ('D2 21℃', 87, 6), ('U4 8℃', 22, 14), ('U2 13℃', 47, 14)], 25, 80, 7); bar(d, 480, 14, 25, '℃'); im.save('../판온도.png')

