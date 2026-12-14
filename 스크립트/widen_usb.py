# 받침판 V1 PCB step 2b': USB 쪽 전원선 3개를 자리가 되는 만큼(최대 0.8mm) 넓힘 — 2026-12-10 시뮬 결과
# 선을 0.25mm 씩 보고 다른 구리와 0.2mm, 판 끝과 0.5mm 를 지키는 가장 넓은 폭을 고른다. 길은 안 바꾼다
# Usage: KiCad python widen_usb.py <board.kicad_pcb>   (ses_add.py 다음, stitch.py 앞. 다 된 판에 돌려도 됨)
import pcbnew, sys, math, collections
MM, TO = pcbnew.FromMM, pcbnew.ToMM
NETS, WMAX, CLR, EDGE = ('/USB_5V', '/USB_5V_LIM', '/NUC_E5V'), 0.8, 0.205, 0.5
b = pcbnew.LoadBoard(sys.argv[1])
pads = [p for f in b.GetFootprints() for p in f.Pads()]
tracks = list(b.GetTracks())
edges = [d.GetEffectiveShape() for d in b.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts]
rules = [z.Outline() for z in b.Zones() if z.GetIsRuleArea()]
stat = collections.defaultdict(collections.Counter)


def obstacles(net, layer):
    o = [(i.GetEffectiveShape(layer), CLR) for i in tracks + pads if i.IsOnLayer(layer) and i.GetNetname() != net]
    o += [(p.GetEffectiveHoleShape(), 0.3) for p in pads if p.GetDrillSize().x and p.GetNetname() != net]
    return o + [(e, EDGE) for e in edges]


def piece(t, p, q, w):
    n = pcbnew.PCB_TRACK(b)
    n.SetStart(p); n.SetEnd(q); n.SetWidth(MM(w)); n.SetLayer(t.GetLayer()); n.SetNet(t.GetNet())
    return n


for net in NETS:
    for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
        obs = obstacles(net, layer)
        for t in tracks:
            if t.GetClass() == 'PCB_VIA' or t.GetNetname() != net or t.GetLayer() != layer:
                continue
            a, c, w0 = t.GetStart(), t.GetEnd(), TO(t.GetWidth())
            L = TO(t.GetLength())
            k = max(1, math.ceil(L / 0.25))
            pt = [pcbnew.VECTOR2I(int(a.x + (c.x - a.x) * i / k), int(a.y + (c.y - a.y) * i / k)) for i in range(k)] + [c]
            me = t.GetEffectiveShape(layer)
            near = [(s, d) for s, d in obs if s.Collide(me, MM(d + WMAX / 2))]
            ws = []
            for i in range(k):
                w = WMAX
                while w > w0 + 1e-6:
                    sh = piece(t, pt[i], pt[i + 1], w).GetEffectiveShape(layer)
                    if not any(s.Collide(sh, MM(d)) for s, d in near) and not any(r.Collide(pt[i], MM(w / 2 + .02)) or r.Collide(pt[i + 1], MM(w / 2 + .02)) for r in rules):
                        break
                    w = round(w - 0.05, 3)
                ws.append(max(w, w0))
            i = 0
            while i < k:
                j = i
                while j + 1 < k and ws[j + 1] == ws[i]:
                    j += 1
                n = piece(t, pt[i], pt[j + 1], ws[i])
                b.Add(n)
                stat[net][round(ws[i], 2)] += TO(n.GetLength())
                i = j + 1
            b.Remove(t)
b.BuildConnectivity()
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(sys.argv[1], b)
for n, c in stat.items():
    print('widen', n, {k: round(v, 1) for k, v in sorted(c.items())})
