# 구리 그림: PCB_앞면.png · PCB_뒷면.png(위에서 비쳐 본 방향) · PCB_USB전원선_확대.png. 주황 = USB 쪽 전원선 3개
import sys, os; H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, '..', '시뮬', '스크립트'))
from pcbgrid import *; from PIL import ImageFont
D = os.path.join(H, '..', 'KiCad'); b = pcbnew.LoadBoard(os.path.join(D, 'Nucleo_Carrier_V1.kicad_pcb')); h = .05
al, _ = raster(b, None, h); g, _ = raster(b, 'GND', h); u = np.zeros_like(al)
for n in ('/USB_5V', '/USB_5V_LIM', '/U4_VIN1', '/NUC_E5V'): u |= raster(b, n, h)[0]
F = ImageFont.truetype('C:/Windows/Fonts/malgun.ttf', 30); im = []
for k in (0, 1):
    a = np.full(al.shape[1:] + (3,), 255, np.uint8); a[g[k]] = (205, 222, 205); a[al[k] & ~g[k]] = ((190, 50, 45), (45, 85, 180))[k]; a[u[k]] = (245, 140, 20)
    i = Image.fromarray(a); d = ImageDraw.Draw(i)
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.GetDrillSize().x:
                x, y, r = (T(p.GetPosition().x) - OX) / h, (T(p.GetPosition().y) - OY) / h, T(p.GetDrillSize().x) / 2 / h; d.ellipse((x - r, y - r, x + r, y + r), fill='#444')
    for t in b.GetTracks():
        if t.GetClass() == 'PCB_VIA':
            x, y, r = (T(t.GetPosition().x) - OX) / h, (T(t.GetPosition().y) - OY) / h, T(t.GetDrillValue()) / 2 / h; d.ellipse((x - r, y - r, x + r, y + r), fill='#444')
    for s in b.GetDrawings():
        if s.GetLayer() == pcbnew.Edge_Cuts: d.line([((T(q.x) - OX) / h, (T(q.y) - OY) / h) for q in (s.GetStart(), s.GetEnd())], fill='black', width=4)
    im.append(i.copy())
    for f in b.GetFootprints():
        if f.GetReference()[0] in 'UJ': d.text(((T(f.GetPosition().x) - OX) / h - 20, (T(f.GetPosition().y) - OY) / h - 75), f.GetReference(), font=F, fill='black', stroke_width=4, stroke_fill='white')
    i.resize((1100, 1350), Image.LANCZOS).save(os.path.join(D, ('PCB_앞면.png', 'PCB_뒷면.png')[k]))
im[0].crop((100, 60, 760, 420)).resize((1650, 900), Image.LANCZOS).save(os.path.join(D, 'PCB_USB전원선_확대.png'))
