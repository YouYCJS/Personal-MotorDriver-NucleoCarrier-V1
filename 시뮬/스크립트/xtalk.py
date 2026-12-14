"""PWM 선과 아날로그 선이 같은 층에서 나란히 가는 길이 (간격 1mm 안)"""
import pcbnew, math, collections; T = pcbnew.ToMM
B = pcbnew.LoadBoard(r'..\..\KiCad\Nucleo_Carrier_V1.kicad_pcb')
A = ('I_SA','I_SB','I_RA','I_RB','V48_SENSE','NTC1_SENSE','NTC2_SENSE','XS_ACS_A','XS_ACS_B','XR_ACS_A','XR_ACS_B','XVBUS','XTEMP1','XTEMP2','nTRIP')
isp = lambda n: n.startswith('/PWM_') or (n[:4] in ('/XS_','/XR_') and 'ACS' not in n)
tr = [t for t in B.GetTracks() if t.GetClass() != 'PCB_VIA']; P = [t for t in tr if isp(t.GetNetname())]
def dist(x, y, t):
    a, b = t.GetStart(), t.GetEnd(); ax, ay, bx, by = T(a.x), T(a.y), T(b.x), T(b.y); d = (bx-ax)**2+(by-ay)**2
    u = 0 if d == 0 else max(0, min(1, ((x-ax)*(bx-ax)+(y-ay)*(by-ay))/d)); return math.hypot(x-ax-u*(bx-ax), y-ay-u*(by-ay))
for n in A:
    tot = 0; c = collections.Counter()
    for t in tr:
        if t.GetNetname() != '/' + n: continue
        L = T(t.GetLength()); k = max(1, int(L / .25)); tot += L; a, b = t.GetStart(), t.GetEnd()
        for i in range(k):
            f = (i+.5)/k; x, y = T(a.x)+f*T(b.x-a.x), T(a.y)+f*T(b.y-a.y)
            near = {}
            for q in P:
                if q.GetLayer() == t.GetLayer():
                    g = dist(x, y, q) - T(q.GetWidth())/2 - T(t.GetWidth())/2
                    if g < 1.0: near[q.GetNetname()] = min(g, near.get(q.GetNetname(), 9))
            for m, g in near.items(): c[(m, '<0.4' if g < .4 else '<1.0')] += L/k
    print(n, '길이 %.0f' % tot, {k: round(v, 1) for k, v in c.items() if v > 2})
