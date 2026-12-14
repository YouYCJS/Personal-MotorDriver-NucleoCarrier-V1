# JLC 조립용 BOM·CPL(부품 위치). 앞면 SMD만 JLC 조립, 커넥터·소켓(THT)은 손납땜 표로 따로.
# LCSC 번호: 2026-12-09 LCSC 재고 조회 기준.  Usage: python jlc_bom_cpl.py <pos_front_raw.csv> <out_dir>
import csv, sys, collections, os
RAW, OUT = sys.argv[1:3]
LCSC = {
    ('47u 25V', 'CP_Elec_6.3x7.7'): 'C308827',          # Nichicon UCD1E470MCL1GS 6.3x5.8 (같은 6.3 패드)
    ('10u 25V', 'C_1206_3216Metric'): 'C13585',         # Samsung CL31A106KBHNNNE 기본부품 (12-09)
    ('100n 50V', 'C_0603_1608Metric'): 'C14663',        # Yageo CC0603KRX7R9BB104 기본부품
    ('22u 10V', 'C_1206_3216Metric'): 'C12891',         # Samsung CL31A226KAHNNNE 25V X5R 기본부품
    ('4.7u 10V', 'C_0805_2012Metric'): 'C1779',         # Samsung CL21A475KAQNNNE 25V X5R 기본부품
    ('1u 10V', 'C_0603_1608Metric'): 'C15849',          # Samsung CL10A105KB8NNNC 50V X5R 기본부품
    ('10u 10V', 'C_0805_2012Metric'): 'C15850',         # Samsung CL21A106KAYNNNE 25V X5R 기본부품
    ('100u 35V', 'CP_Elec_6.3x7.7'): 'C176666',         # Lelon VEJ101M1VTR-0607
    ('1n', 'C_0603_1608Metric'): 'C1588',               # Samsung CL10B102KB8NNNC X7R 기본부품 (12-09, C0G 에서 바꿈)
    ('SMAJ15CA', 'D_SMA'): 'C2932909',                  # LRC SMAJ15CA
    ('SS34', 'D_SMA'): 'C8678',                         # MDD SS34 기본부품
    ('4.7u 3A', 'L_Sunlord_SWPA5040S'): 'C357070',      # TAI-TECH HPC5040NF-4R7M 5x5 3.2A
    ('TPS3839K50DBZ', 'SOT-23'): 'C702204',             # TI TPS3839K50DBZR 4.38V 감지 칩
    ('MMBT3904', 'SOT-23'): 'C20526',                  # MMBT3904 NPN 기본부품 (Q1)
    ('2.2u 3A', 'L_Sunlord_SWPA4030S'): 'C28642351',    # Magnetsyc NR4030S2R2MT 4x4 3.2A
    ('22K', 'R_0603_1608Metric'): 'C31850',             # UNI-ROYAL 0603WAF2202T5E 기본부품 (12-09, R1/R2 453k/100k -> 100k/22k)
    ('100K', 'R_0603_1608Metric'): 'C25803',            # 기본부품
    ('470K', 'R_0603_1608Metric'): 'C23178',            # UNI-ROYAL 0603WAF4703T5E 기본부품 (R28 nTRIP 풀다운)
    ('47K', 'R_0603_1608Metric'): 'C25819',             # UNI-ROYAL 0603WAF4702T5E 기본부품 (R3, 12-10 33K 에서 바꿈)
    ('1', 'R_0603_1608Metric'): 'C22936',               # UNI-ROYAL 0603WAF100KT5E 기본부품 (R34~R36, 12-10)
    ('4.7', 'R_0603_1608Metric'): 'C23164',             # UNI-ROYAL 0603WAF470KT5E 기본부품 (R33 스너버, 12-10)
    ('470p 50V', 'C_0603_1608Metric'): 'C1620',         # FH 0603B471K500NT X7R 기본부품 (C26 스너버, 12-10)
    ('15K', 'R_0603_1608Metric'): 'C22809',             # UNI-ROYAL 0603WAF1502T5E 기본부품 (R4, 12-10 10K 에서 바꿈)
    ('51', 'R_0603_1608Metric'): 'C23197',              # UNI-ROYAL 0603WAF510JT5E 기본부품 (12-09, 47R -> 51R)
    ('100', 'R_0603_1608Metric'): 'C22775',             # 기본부품
    ('AP63205WU', 'TSOT-23-6'): 'C2071056',
    ('TLV62569DBV', 'SOT-23-5'): 'C141836',
    ('TPS2051CDBV', 'SOT-23-5'): 'C129581',
    ('TPS2116DRL', 'SOT-583-8'): 'C3235557',
}
rows = list(csv.DictReader(open(RAW, encoding='utf-8')))
groups = collections.OrderedDict()
for r in rows:
    k = (r['Val'], r['Package'])
    if k not in LCSC: sys.exit(f'LCSC 번호 없음: {k} {r["Ref"]}')
    groups.setdefault(k, []).append(r['Ref'])
def refkey(s):
    a = s.rstrip('0123456789'); return (a, int(s[len(a):]))
with open(os.path.join(OUT, 'Nucleo_Carrier_V1_JLC_BOM.csv'), 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.writer(f); w.writerow(['Comment', 'Designator', 'Footprint', 'LCSC Part #'])
    for (v, p), refs in sorted(groups.items(), key=lambda kv: refkey(sorted(kv[1], key=refkey)[0])):
        w.writerow([v, ','.join(sorted(refs, key=refkey)), p, LCSC[(v, p)]])
with open(os.path.join(OUT, 'Nucleo_Carrier_V1_JLC_CPL.csv'), 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.writer(f); w.writerow(['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'])
    for r in sorted(rows, key=lambda r: refkey(r['Ref'])):
        w.writerow([r['Ref'], f"{float(r['PosX']):.4f}mm", f"{float(r['PosY']):.4f}mm", 'Top', f"{float(r['Rot']):.1f}"])
print('BOM 줄', len(groups), '부품', len(rows))
