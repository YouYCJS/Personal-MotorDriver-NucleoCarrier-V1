# 12-10: 스너버 R33 · C26 을 붙이는 부품으로 (DNP 풀기). 배선은 안 바뀜. Usage: KiCad python fit_snubber.py <board> <carrier.net>
import pcbnew, sys, re
b = pcbnew.LoadBoard(sys.argv[1]); s = open(sys.argv[2], encoding='utf-8').read(); path = {}
for k in re.split(r'\n\t\t\(comp\n', s[s.index('(components'):s.index('(nets')])[1:]:
    path[re.search(r'\(ref "([^"]+)"\)', k)[1]] = re.search(r'\(tstamps "(/[^"]*)"\)', k)[1] + re.search(r'\n\t\t\t\(tstamps "([^"]+)"\)', k)[1]
for r, m in (('R33', 'UNI-ROYAL 0603WAF470KT5E (LCSC C23164 basic)'), ('C26', 'FH 0603B471K500NT X7R (LCSC C1620 basic)')):
    f = b.FindFootprintByReference(r); f.SetDNP(False); f.SetField('MPN', m); f.GetField('MPN').SetVisible(False)
for g in b.GetFootprints(): g.SetPath(pcbnew.KIID_PATH(path[g.GetReference()]))      # 회로도를 새로 만들면 부품 고유번호가 바뀜
pcbnew.SaveBoard(sys.argv[1], b)
