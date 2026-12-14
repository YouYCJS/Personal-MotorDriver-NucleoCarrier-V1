# 12-11: Nucleo 이더넷 핀(PA7 · PC1 · PC4 · PC5)을 빈 핀으로 옮김 → SB52 · SB84 · SB63 · SB48 안 떼도 됨
#   PWM_RB_LL PA7 J12-15 -> PA5 J12-11 (TIM8_CH1N)
#   I_SB      PC1 J11-36 -> PA4 J11-32 (ADC12_INP18)
#   I_RA      PC4 J12-34 -> PF11 J12-62 (ADC1_INP2)
#   I_RB      PC5 J12-6  -> PF14 J12-50 (ADC2_INP6)
#   예비 AIN3  PF11 J12-62 -> PA0 J11-28 (ADC1_INP16), 넷 이름 /AIN3_PF11 -> /AIN3_PA0
# 이 다섯 넷의 선 · 비아를 지우고 패드 넷을 바꾼다. 다시 잇는 건 export_dsn -> Freerouting -> ses_add (나머지 선은 잠금)
# Usage: KiCad python fix_pins.py <board.kicad_pcb>
import pcbnew, sys
b = pcbnew.LoadBoard(sys.argv[1])
def net(name):
    n = b.FindNet(name)
    if n is None:
        n = pcbnew.NETINFO_ITEM(b, name); b.Add(n)
    return n
old = b.FindNet('/AIN3_PF11')
NETS = ['/PWM_RB_LL', '/I_SB', '/I_RA', '/I_RB', '/AIN3_PF11']
gone = [t for t in b.GetTracks() if t.GetNetname() in NETS]
for t in gone: b.Remove(t)
print('지운 선 · 비아', len(gone))
pad = lambda r, p: b.FindFootprintByReference(r).FindPadByNumber(p)
# 비게 된 핀
for r, p in (('J12', '15'), ('J11', '36'), ('J12', '34'), ('J12', '6')):
    pad(r, p).SetNet(net('unconnected-(%s-Pin_%s-Pad%s)' % (r, p, p)))
# 새 핀
NEW = {('J12', '11'): '/PWM_RB_LL', ('J11', '32'): '/I_SB', ('J12', '62'): '/I_RA', ('J12', '50'): '/I_RB', ('J11', '28'): '/AIN3_PA0'}
a3 = net('/AIN3_PA0')
for fp in b.GetFootprints():
    for pd in fp.Pads():
        if pd.GetNetname() == '/AIN3_PF11': pd.SetNet(a3)
for (r, p), n in NEW.items():
    pad(r, p).SetNet(net(n))
if old is not None and not any(pd.GetNetname() == '/AIN3_PF11' for fp in b.GetFootprints() for pd in fp.Pads()):
    b.Remove(old)
# 넷클래스: AIN3 는 예전 넷과 같은 클래스
for (r, p), n in NEW.items():
    print(r, p, pad(r, p).GetNetname())
b.Save(sys.argv[1])
