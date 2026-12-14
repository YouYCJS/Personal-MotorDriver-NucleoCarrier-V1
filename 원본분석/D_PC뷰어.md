# D. PC 쪽 화면 프로그램(UI) 분석 — ESP32-S3 원본 → STM32 이식용

분석 대상(읽기만 함, 고치지 않음): `C:\Users\hamst\Desktop\CODE\2026.06.24`
비교 대상: `C:\STM32\Nucleo_Carrier_V1\UI_python_stm32` (읽기만 함)
작성일: 2026-12-11

경로 줄임말:
- `MW` = `UI_cpp\src\MainWindow.cpp`, `MWh` = `UI_cpp\src\MainWindow.h`
- `PC` = `UI_cpp\src\Protocol.cpp`, `PH` = `UI_cpp\src\Protocol.h`, `PW` = `UI_cpp\src\PlotWidget.cpp`
- `DPS` = `UI_python\dapp_plot_serial.py`, `PROTO` = `UI_python\protocol.py`, `USD` = `UI_python\ui_serial_device.py`
- `UI` = `UI_python\Viewer_sub_para_UI.py` (+ 같은 내용의 `.ui`)
- `S32` = `UI_python_stm32\dapp_plot_serial.py`, `FAKE` = `UI_python_stm32\fake_board.py`

용어 한 번 풀이:
- **프레임(frame)**: 보드와 PC 가 주고받는 한 덩어리. `시작표시 + 종류 + 번호 + 길이 + 내용 + 검사값 + 끝표시`.
- **CRC16**: 내용이 깨졌는지 보는 16비트 검사값.
- **바이트 채우기(stuffing)**: 내용 안에 시작/끝 표시와 같은 바이트가 나오면 앞에 탈출 바이트(ESC)를 붙여 헷갈리지 않게 하는 것.
- **리틀 엔디언(LE)**: 여러 바이트 숫자를 낮은 자리 바이트부터 보내는 방식.
- **float32**: 4바이트 소수(단정밀도).
- **콘솔 명령**: `dap_set P_pos 0.4` 같은 글자 명령. 끝에 CR(`\r`)을 붙여 보냄.
- **링 버퍼**: 크기가 정해진 순환 저장 공간. 가득 차면 가장 오래된 것부터 덮어씀.
- **솎기(decimation)**: N 개 중 1 개만 남기는 것.

---

## 0. 한눈 요약

- 원본은 **포트 2개**: 스트림 포트(ESP TinyUSB CDC, 그래프 데이터 프레임) + 콘솔 포트(UART0 115200, 글자 명령). README.md:13-16, 84-87.
- C++ 뷰어(UI_cpp)가 기능이 가장 많다: 파라미터 28개, Calibration 탭(왕복 · 충전 · DAB · 저항 측정), 온도 숫자+그래프, CSV 저장, 창 길이/갱신 주기/리졸버 솎기 실행 중 변경.
- Python 뷰어(UI_python)는 파라미터 24개만, 운전 버튼 없음, 온도 무시, PKL 저장. 스트림 프레임은 **정확히 16 샘플(384 바이트)일 때만** 받음(DPS:654).
- UI_python_stm32 는 포트 1개로 바꾸고 운전 버튼 · 온도 숫자를 넣었지만, C++ 대비 **파라미터 5개(i_max_s, i_max_m, R_airgap, s_coupling, c_coupling), 온도 그래프, CSV, 실행 중 창 길이/리졸버 솎기 변경, 파라미터 입력 범위·자릿수**가 아직 빠져 있다(3장 표).
- Python 프레임 해석기에 **프레임 중간에 시작표시(0xAA)가 오면 그 다음 정상 프레임까지 버리는 버그**가 있다(PROTO:235-237). C++ 는 바르게 처리(PC:71-74). STM32 판에도 그대로 복사돼 있다.

---

## 1. UI_cpp (C++/Qt6 뷰어)

### 1.1 빌드 · 배포
- Qt6 Widgets + SerialPort, C++20, CMake 3.21+ (CMakeLists.txt:1-29). 소스 4개: main.cpp, MainWindow.cpp, PlotWidget.cpp, Protocol.cpp (CMakeLists.txt:17-22).
- main.cpp 는 창 하나 띄우고 끝(main.cpp:5-11).
- `package_windows.ps1`: MSYS2 UCRT64(`C:\msys64\ucrt64\bin`) 의 windeployqt 로 Qt DLL 을 모으고(package_windows.ps1:16-20, 36), objdump 로 빠진 DLL 을 반복해서 찾아 복사(:69-100). 결과는 `UI_cpp\dist`.
- `UI_cpp\dist\dapp_viewer_cpp.exe` **존재함** (Qt6Core/Gui/Network/SerialPort/Widgets DLL, platforms·styles 등 폴더 포함).

### 1.2 화면 구성 (위젯 하나하나)

**윗줄 조작 막대** (MW:220-279)
| 위젯 | 기본값 | 하는 일 |
|---|---|---|
| `Stream Port` 콤보(편집 가능) | 첫 포트 | 스트림 포트 이름 (MW:223-227) |
| `Refresh Ports` 버튼 | – | 두 콤보(스트림·콘솔) 포트 목록 새로고침 (MW:229, 716-742) |
| `Baud` 콤보 | **4000000** (목록 115200 / 921600 / 2000000 / 4000000) | 스트림 속도 (MW:233-243) |
| `Window [s]` 스핀 | **0.1 s** (0.1~20, 0.1 단위) | 그래프 가로 길이. 바꾸면 버퍼 크기 재설정 + **모든 데이터·카운터 지움** (MW:246-251, 668-676, 701-714) |
| `Refresh [ms]` 스핀 | **100 ms** (10~1000) | 그래프 다시 그리는 주기 (MW:253-257, 677-679) |
| `Resolver Decim` 스핀 | **4** (1~32) | 리졸버 샘플 간격 = 200 µs × 이 값 (resolver_i_src=ADC 일 때만) (MW:259-263, 1300-1308) |
| `Resolver Plot` 체크 | 켬 | 리졸버 x/v 선 보이기 (MW:265-267, 1356) |
| `Connect` / `Disconnect` | – | 스트림 포트 열기/닫기 (MW:269-274, 744-793) |
| `Save to CSV` | – | 지금 버퍼 내용을 CSV 로 (MW:276, 1409-1479) |

**가운데 그래프 4개** (2×2 격자, MW:281-298)
- `Position` (왼쪽 위), `Velocity` (오른쪽 위), `Current Ref` (왼쪽 아래), `ADC / Measured Current` (오른쪽 아래).
- 아래에 로그 창(최대 800줄, MW:300-304).
- 상태줄: `frames= samples= adc= resolver= rx=..B` (MW:306, 1334-1340) + `temp=.. C` (MW:307).

**오른쪽 도킹 창 `Temperature`** (MW:311-334)
- 큰 숫자(30pt 굵게) `-- C` (MW:318-327) + 온도 그래프(최근 300 s, MW:329-332).

**오른쪽 도킹 창 `Control` — 탭 3개** (MW:336-663)

탭 1 `Console` (MW:345-386)
- `Port` 콤보, `Baud` 콤보(기본 **115200**, 목록 115200/921600) (MW:353-365)
- `Connect`/`Disconnect` (MW:367-373)
- 명령 입력칸(`e.g. dap_get P_pos`) + `Send` 버튼, Enter 로도 보냄 (MW:376-383, 685-686)

탭 2 `Parameters` (MW:388-483)
- 위 버튼줄: `Restart` | (빈칸) | `Show NVS` | `Save NVS` | `Apply` (MW:397-405)
- 스크롤 영역 안에 세 묶음(아래 1.4 표).

탭 3 `Calibration` (MW:485-663)
- `Reciprocating Motion`(왕복 운동), `Resistance`(저항 측정), `Charge Mode`(충전), `DAB Mode` 묶음 (아래 1.3).

### 1.3 버튼 → 실제로 보내는 콘솔 명령 (정확한 모양)

모든 명령은 **콘솔 포트**로 `UTF-8 글자 + '\r'` 로 나감. 포트가 안 열려 있으면 "Connect the console port first." 로그만 남기고 안 보냄. 보낸 뒤 `waitForBytesWritten(50)` 으로 GUI 스레드에서 최대 50 ms 기다림.

| 버튼 | 보내는 글자 | 인자 순서 · 형식 | 근거 |
|---|---|---|---|
| Console `Send` / Enter | 입력칸 글자 그대로(앞뒤 공백 제거) | – | MW:980-997 |
| `Apply` | `dap_set k1 v1 k2 v2 ...` (220자 넘으면 여러 줄로 나눔) | 1.4 참고 | MW:999-1038, 938-957 |
| `Save NVS` | `dap_save *` | – | MW:1040-1051 |
| `Show NVS` | `dap_saved *` | – | MW:1053-1064 |
| `Restart` | `restart` | – | MW:1066-1077 |
| `Measure Resistance` | `cal_resistance` | – | MW:1079-1090 (설명: "+/-V_Bat 로 모든 코일 저항 측정, 결과는 ESP 콘솔에 출력" MW:541-543) |
| `Start Reciprocating` | `recip_start <진폭> <주파수Hz> <중심> <파형>` | 진폭·주파수·중심 = `QString::number(v,'g',8)` (유효숫자 8), 파형 = 정수 0(Sine)/1(Triangle). 진폭≤0 또는 주파수≤0 이면 안 보냄 | MW:1092-1119 |
| `Stop Reciprocating` | `recip_stop` | – | MW:1121-1131 |
| `Start Charge` | `charge_start <SA켬> <SA전류> <SA주파수> <SB켬> <SB전류> <SB주파수> <정류켬> <MA켬> <MB켬>` | 켬=`1`/`0`, 숫자=`'f',3` (소수 3자리 고정) | MW:1133-1156 |
| `Stop Charge` | `charge_stop` | – | MW:1158-1168 |
| `Start DAB` | `dab_start <SA켬> <SB켬> <MA켬> <MB켬> <고정자진폭A> <이동자진폭A> <주파수Hz> <위상deg>` | 켬=`1`/`0`, 숫자=`'f',3` | MW:1170-1192 |
| `Stop DAB` | `dab_stop` | – | MW:1194-1204 |

Calibration 위젯 기본값:
- 왕복: Amplitude [m] 0.01 (0~1000, 소수 6자리, 0.001 단위) · Center [m] 0 (−1000~1000) · Frequency [Hz] 0.2 (0~1000, 소수 4자리) · Waveform Sine=0/Triangle=1 (MW:502-529)
- 충전: Stator A 켬, 5.0 A(0~80), 50 Hz(0~1000) · Stator B 켬, 5.0 A, 50 Hz · Rectify **끔** · Mover A **켬** · Mover B **켬** (MW:552-596)
- DAB: SA·SB·MA·MB 모두 켬 · Stator amp 5 A · Mover amp 5 A (0~80) · Freq 50 Hz · Phase 0° (−180~180) (MW:609-651)

### 1.4 Parameters 탭: 위젯 → 파라미터 이름 → 변환 · 형식

형식 함수: `QString::number(값×scale, 'g', decimals)` (MW:933-936, 968-969). 주의: 여기서 `decimals` 는 **소수 자릿수가 아니라 유효숫자 개수**로 쓰인다.

| 묶음 | 화면 이름 | 보내는 이름 | 기본값 | 범위 | decimals(=유효숫자) | 변환 | 근거 |
|---|---|---|---|---|---|---|---|
| Command/Control | cmd_pos | `cmd_pos` | 0 | −1000~1000 | 6 | – | MW:439 |
| | cmd_vel | `cmd_vel` | 0 | −10000~10000 | 6 | – | MW:440 |
| | P_pos | `P_pos` | 0.4 | 0~10000 | 6 | – | MW:441 |
| | P_vel | `P_vel` | 2.0 | 0~10000 | 6 | – | MW:442 |
| | I_pos | `I_pos` | 0 | 0~10000 | 6 | – | MW:443 |
| | I_vel | `I_vel` | 0 | 0~10000 | 6 | – | MW:444 |
| | gamma | **`gamma_`** (밑줄 붙음) | 0.5 | 0~1 | 4 | – | MW:445 |
| | f_ext | `f_ext` | 0 | −10000~10000 | 6 | – | MW:446 |
| Drive/Timing | V_Bat | `V_Bat` | 48 | 0~400 | 6 | – | MW:451 |
| | dt [us] | `dt` | 200 | 1~1e6 | **3** | **× 1e-6 (µs → s)** | MW:452 |
| | freq_s | `freq_s` | 50 | −10000~10000 | 6 | – | MW:453 |
| | freq_m | `freq_m` | 50 | −10000~10000 | 6 | – | MW:454 |
| | HB_th_s | `HB_th_s` | 0.0125 | 0~1 | 9 | – | MW:455 |
| | HB_th_m | `HB_th_m` | 0.0125 | 0~1 | 9 | – | MW:456 |
| | i_amp_s | `i_amp_s` | 10 | 0~1000 | 6 | – | MW:457 |
| | i_amp_m | `i_amp_m` | 10 | 0~1000 | 6 | – | MW:458 |
| | i_max_s | `i_max_s` | 250 | 0~5000 | 6 | – | MW:459 |
| | i_max_m | `i_max_m` | 250 | 0~5000 | 6 | – | MW:460 |
| | resolver_i_src 콤보 | `resolver_i_src` | ADC=1 (Model=0) | – | 정수 | – | MW:461-464, 972-975 |
| Plant/Electrical | mass | `mass` | 5 | 0~100000 | 6 | – | MW:469 |
| | fric | `fric` | 1 | 0~100000 | 6 | – | MW:470 |
| | sprn | `sprn` | 0 | −100000~100000 | 6 | – | MW:471 |
| | R_airgap | `R_airgap` | 0.05 | 0.001~1 | 6 | – | MW:472 |
| | s_coupling | `s_coupling` | 0.9 | 0~1 | 6 | – | MW:473 |
| | c_coupling | `c_coupling` | 0.65 | 0~1 | 6 | – | MW:474 |
| | l_stator | `l_stator` | **0.014** | 0~10 | 6 | – | MW:475 |
| | l_mover | `l_mover` | **0.014** | 0~10 | 6 | – | MW:476 |
| | r_stator | `r_stator` | 1.11 | 0~1000 | 6 | – | MW:477 |
| | r_mover | `r_mover` | 1.11 | 0~1000 | 6 | – | MW:478 |

합계 28개 이름(27 스핀 + resolver_i_src). 보내는 순서는 위 표 순서(MW:964-975).

**Apply 동작** (MW:999-1038)
- 콘솔 연결 직후(`lastApplied_` 비어 있음, MW:826) 첫 Apply 는 **28개 전부** 보냄. 그 뒤는 **바뀐 것만** 보냄(글자 비교).
- `dap_set` 한 줄이 220자(`kConsoleMaxLineLen`, MW:36)를 넘으면 다음 줄로 나눔(MW:938-957).
- 보낸 뒤 결과(보드 응답)를 확인하지 않고 "적용됨"으로 기록함(MW:1032-1035).

### 1.5 받는 프레임과 해석 · 그림

프레임 규칙 (PH:10-13, PC:66-162):
`0xAA | TYPE | SEQ | LEN_lo | LEN_hi | PAYLOAD(LEN) | CRC_lo | CRC_hi | 0x55`
- CRC16-CCITT(다항식 0x1021, 초기값 0xFFFF, 비반사) — TYPE 부터 PAYLOAD 끝까지(채우기 풀린 값) 계산, **리틀 엔디언**으로 보냄 (PC:61-64, 96-140).
- TYPE~CRC 구간에서 0xAA/0x55/0xBB 는 `0xBB, 값^0x20` 으로 채움. 해석기는 ESC 뒤 바이트를 ^0x20 (PC:70-84).
- 최대 내용 1024 바이트, 넘으면 버림 (PH:13, PC:115-118).
- 프레임 중간에 0xAA 가 오면 **새 프레임 시작으로 처리**(Type 상태로 감) (PC:71-74). ← 바른 처리.

종류별 처리 (MW:1206-1265, 종류 번호 PH:15-26):
| 종류 | 번호 | 내용 형식 | UI 처리 |
|---|---|---|---|
| `MsgDappStream` | 0x42 | float32 LE × 6 × N행 (`x, v, i_m0, i_m1, i_s0, i_s1`) | 24바이트의 배수면 **몇 행이든** 받음 (MW:918-931, 1209-1216). x→Position `x_stream`, v→Velocity `v_stream`, 나머지 4개→Current Ref `i_m0 i_m1 i_s0 i_s1` (MW:1347-1354). 시간 간격 200 µs 고정 (MW:32) |
| `MsgAdcData` | 0x40 | float32 LE × 4 × N행 (`m0, m1, s0, s1`) | 16바이트 배수면 받음 (MW:1218-1225). ADC 그래프 `adc_m0 adc_m1 adc_s0 adc_s1`, 간격 200 µs. 오른쪽에 **열별 RMS(제곱평균제곱근)** 표시 `ADC RMS / M0 / M1 / S0 / S1` (MW:1367-1379, 66-91) |
| `MsgResolverData` | 0x43 | float32 LE × 2 × N행 (`x, v`) | 8바이트 배수면 받음 (MW:1226-1233). Position 에 `x_resolver`, Velocity 에 `v_resolver`. 간격 = resolver_i_src 가 Model(0)이면 200 µs, ADC(1)이면 200 µs × Resolver Decim(기본 4 → 800 µs) (MW:1300-1308). Velocity 그래프에 `v_res avg` (창 안 평균) 표시 (MW:1360-1362, 93-110). NaN/무한대 점은 그리지 않음(PW:88-89, 136-137) |
| `MsgTempData` | 0x44 | float32 LE 1개(정확히 4바이트) | 상태줄 `temp=` · 큰 숫자 · 온도 그래프. 시간축은 **PC 수신 시각**(보드 시각 아님). 최근 300 s, 최대 600점 (MW:1234-1255, 37-38, 1310-1326) |
| `MsgAck` | 0x01 | 아무 형식 | 로그 `ACK seq=.. len=..` 만 (MW:1256-1258) |
| `MsgNak` | 0x02 | 아무 형식 | 로그 `NAK seq=.. len=..` 만 (MW:1259-1261) |
| 그 외 (Heartbeat 0x03, HbData 0x41 등) | | | 조용히 버림 (MW:1262-1263) |

추가:
- 연결 직후 처음 3번 받은 덩어리는 앞 24바이트를 16진수로 로그에 찍음(`RX bytes=.. preview=..`) — 배선 확인용 (MW:850-854).
- 받은 총 바이트 `rx=` 표시 (MW:848, 1340).

**그래프 그리기 (PlotWidget)** — 직접 만든 그리기 위젯(QPainter):
- 가로축 고정 `[-Window, 0]` 초 (MW:51-56, PW:46-52). 세로축은 보이는 점의 최소~최대 ±8% 자동 (PW:117-122).
- 점이 많으면 `stride`(건너뛰기)로 솎음. 예산 = 위젯 폭×2(최소 256), 위치/속도는 그 2배(최소 2048) (PW:41-44, MW:1274-1290). **최소/최대를 보존하지 않는 단순 건너뛰기**라 50 Hz 전류를 긴 창으로 보면 겹침(aliasing) 모양이 생길 수 있다.
- 범례 · 요약줄은 그래프 오른쪽 위 (PW:170-190).

### 1.6 포트 · 속도 기본값
- 스트림: 기본 **4,000,000 bps**, 8N1, 흐름제어 없음, 열면 DTR/RTS 켜고 50 ms 뒤 받은 것 비움 (MW:242, 759-775).
- 콘솔: 기본 **115200**, 8N1, DTR/RTS 켬 (MW:364, 810-824).
- 받은 콘솔 글자는 `\n` 단위로 잘라 `console> ...` 로 로그 (MW:875-892). `\n` 이 없는 프롬프트(`esp32> ` 등)는 다음 줄바꿈이 올 때까지 안 보임.
- (ESP 의 TinyUSB CDC 는 baud 값을 무시하므로 원본에선 4M 이 의미가 없었다. **STM32 ST-LINK 가상 COM 은 baud 가 실제 UART 속도라 펌웨어와 같아야 한다.**)

### 1.7 CSV 저장 (MW:1409-1479)
- 기본 파일명 `dappem_snapshot_YYYYMMDD_HHMMSS.csv` (MW:1420).
- 머리줄: `Stream_t,x_stream,v_stream,i_m0,i_m1,i_s0,i_s1,ADC_t,adc_m0,adc_m1,adc_s0,adc_s1,Resolver_t,x_resolver,v_resolver` (MW:1434).
- 저장하는 것은 **지금 화면 버퍼에 있는 것만**(창 길이만큼). 계속 기록하는 기능은 아님.
- 각 묶음마다 자기 시간열(마지막 샘플=0, 과거는 음수 초, 소수 6자리). 값은 유효숫자 6. 행 수는 셋 중 가장 긴 것, 짧은 묶음 칸은 비움 (MW:1436-1476).
- 같은 행이라도 스트림과 리졸버는 **시각이 다름**(리졸버 간격 800 µs). 행 번호로 맞춰 읽으면 안 됨.

### 1.8 Python 뷰어에 없는 C++ 전용 기능
1. Calibration 탭 전체: 왕복 · 충전 · DAB 시작/정지, 저항 측정 (MW:485-663)
2. Restart / Save NVS / Show NVS 버튼 (MW:397-405)
3. 콘솔 명령 직접 입력칸 (MW:376-383)
4. 파라미터 5개: `i_max_s`, `i_max_m`, `R_airgap`, `s_coupling`, `c_coupling` (MW:459-460, 472-474)
5. 온도 숫자 + 온도 그래프 (MW:311-334, 1234-1255)
6. CSV 저장 (Python 은 PKL)
7. 실행 중 Window / Refresh / Resolver Decim 변경 (Python 은 시작 인자로만, 리졸버 솎기는 4 고정)
8. ACK/NAK 를 로그 창에 남김, 처음 3덩어리 16진 미리보기, rx 바이트 수
9. 스트림 프레임 행 수 자유(16 고정 아님)
10. 한 창 안에 모두(도킹). Python 은 그래프 창 + 별도 파라미터 창

---

## 2. UI_python

### 2.1 dapp_plot_serial.py — 구조
- 창 2개: `PlotWindow`(그래프, "DAPP Monitor") + `ControlWindow`(파라미터, "Motor Parameter") (DPS:339-556, 676-1107).
- 스레드 2개: `DappSerialWorker`(스트림 받기, DPS:558-673), `ConsoleSerialWorker`(콘솔 보내기/받기, DPS:267-336).
- 시작 인자 (DPS:1110-1138): `--port`, `--baud`(기본 **115200**), `--control-port`, `--control-baud`(기본 115200), `--window-s`(기본 **1.0**), `--refresh-ms`(기본 **33**), `--hide-control`. `--port` 를 주면 시작하자마자 연결(DPS:715-717).

상수 (DPS:34-65): 샘플 200 µs, 묶음 16, 리졸버 솎기 4, 스트림 6열, ADC 4열, 리졸버 2열, 모두 `<f4`(LE float32), 콘솔 한 줄 최대 220자.

### 2.2 PlotWindow 위젯
| 위젯 | 기본 | 하는 일 | 근거 |
|---|---|---|---|
| `Port` 콤보 + `Refresh` | – | 스트림 포트 | DPS:733-742, 867-881 |
| `Baud` 콤보 | 인자값(115200), 목록 115200/921600/2000000/4000000 | | DPS:744-749 |
| `Connect` / `Disconnect` | | 연결 시 버퍼·카운터 비움 | DPS:751-758, 888-935 |
| `Save to PKL` | | `{"stream": N×6, "adc": N×4, "resolver": N×2}` numpy 배열을 pickle 로 저장. 파일명 `dappem_snapshot_YYYYMMDD_HHMMSS.pkl` | DPS:760-762, 1076-1102 |
| `Show Controls` | | 파라미터 창 띄우기 | DPS:764-766, 883-886 |
| `Resolver Plot` 체크 | 켬 | 리졸버 선 보이기 | DPS:768-771, 992-996 |
| 통계 글자 | | `frames= samples= adc= resolver= visible=` | DPS:775-776, 1028-1032 |
| 그래프 4개(세로로 쌓음, pyqtgraph) | | Position(`x_stream`, `x_resolver`) · Velocity(`v_stream`, `v_resolver`) + 옆에 `v_res avg` · Currents(`I_M0 I_M1 I_S0 I_S1`) · ADC(`I_ADC_M0..S1`, 세로축 "Measured Current [A]") + 옆에 `ADC RMS` | DPS:778-859, 1004-1021 |

받는 프레임 처리 (DPS:615-650):
- 0x42 스트림: **내용 길이가 정확히 384 바이트(16행×6×4)일 때만** 받음. 아니면 조용히 버림 (DPS:652-657).
- 0x40 ADC: **16 바이트(1행) 또는 256 바이트(16행)** 만 받음 (DPS:659-666).
- 0x43 리졸버: 8바이트 배수면 받음 (DPS:668-673). NaN 이 있는 행은 **직전 정상값으로 바꿔 넣음**(C++ 는 빈칸으로 둠) (DPS:964-981).
- 0x01 ACK / 0x02 NAK: 내용을 해석해 상태줄에 (DPS:636-648, PROTO:172-199).
- 그 밖(**0x44 온도 포함**): 상태줄에 `RX type=0x44 len=4` 를 덮어씀 → 온도는 표시 안 됨, 1초마다 상태줄이 덮임 (DPS:650). `PROTO` 의 종류 목록에 0x44 자체가 없음(PROTO:26-56).
- 시간축: 스트림·ADC 200 µs, 리졸버는 제어창 `Resolver I` 콤보가 Model 이면 200 µs, ADC 면 800 µs (DPS:986-990, 1052-1074).
- 그래프 갱신마다 전체 버퍼를 그대로 그림(솎기 없음). 1초 창이면 5000점×10선 정도라 괜찮지만 창을 키우면 무거워짐.

### 2.3 ControlWindow (파라미터 창)
윗줄 도구막대 (DPS:359-405): `Console Port` 콤보 + `Refresh`, `Baud`(115200/921600), `Resolver I` 콤보(ADC=1 / Model=0), `Connect` / `Disconnect`.
아래 도킹: 콘솔 로그(최대 500줄) (DPS:415-423). 받은 줄과 `TX: ...` 가 찍힘.
본문: Qt Designer 로 만든 `Viewer_sub_para_UI` 의 스핀 상자 23개 + `Apply` 버튼 (UI:20-203).

Apply → 보내는 것 (DPS:502-551): C++ 와 같은 방식. 첫 번은 전부, 뒤로는 바뀐 것만, `dap_set k v ...` 220자 단위로 나눔(DPS:107-122). 형식은 `f"{값:.{decimals}g}"` = 유효숫자(DPS:103-104).

**위젯 → 파라미터 이름 → 변환 / 형식 / 화면 제한** (바인딩 DPS:76-100, 위젯 속성 UI:20-203)

`.ui` 파일에서 decimals/최소/최대를 따로 안 정한 스핀은 Qt 기본값 **소수 2자리, 0~99.99** 가 된다. 아래 "화면 제한" 칸이 그 결과다.

| 위젯 이름 | 보내는 이름 | 변환 | 형식(유효숫자) | 화면 제한(소수자리 · 범위 · 단계) | 기본값 |
|---|---|---|---|---|---|
| Cmd_pos_doubleSpinBox | `cmd_pos` | – | 6 | **2자리**, −99~99.99, 0.1 | 0 |
| Cmd_vel_doubleSpinBox | `cmd_vel` | – | 6 | 2자리, −99~99.99, 0.1 | 0 |
| P_pos_doubleSpinBox | `P_pos` | – | 6 | 2자리, 0~99.99, 0.1 | 0.4 |
| P_vel_doubleSpinBox | `P_vel` | – | 6 | 2자리, 0~99.99, 0.1 | 2.0 |
| I_pos_doubleSpinBox | `I_pos` | – | 6 | 2자리, 0~99.99, 0.01 | 0 |
| I_vel_doubleSpinBox | `I_vel` | – | 6 | 2자리, 0~99.99, 0.01 | 0 |
| F_ext_doubleSpinBox | `f_ext` | – | 6 | 2자리, −99.99~99.99 | 0 |
| V_bat_doubleSpinBox | `V_Bat` | – | 6 | 2자리, 0~99.99, 2 | 48 |
| dt_doubleSpinBox | `dt` | **× 1e-6** (µs→s) | 9 | 2자리, 0~1000 | 200 |
| Mass_doubleSpinBox | `mass` | – | 6 | 2자리, 0~99.99 | 5 |
| Fric_doubleSpinBox | `fric` | – | 6 | 2자리, 0~99.99 | 1 |
| Sprn_doubleSpinBox | `sprn` | – | 6 | 2자리, **0~99.99 (음수 불가)** | 0 |
| L_stator_doubleSpinBox | `l_stator` | – | 6 | 3자리, 0~99.99 | **0.007** |
| L_mover_doubleSpinBox | `l_mover` | – | 6 | 3자리, 0~99.99 | **0.007** |
| R_stator_doubleSpinBox | `r_stator` | – | 6 | 2자리, 0~99.99 | 1.11 |
| R_mover_doubleSpinBox | `r_mover` | – | 6 | 2자리, 0~99.99 | 1.11 |
| i_amp_s_doubleSpinBox | `i_amp_s` | – | 6 | 2자리, 0~99.99 | 10 |
| i_amp_m_doubleSpinBox | `i_amp_m` | – | 6 | 2자리, 0~99.99 | 10 |
| frequency_s_doubleSpinBox | `freq_s` | – | 6 | 2자리, 0~200, 10 | 50 |
| frequency_m_doubleSpinBox | `freq_m` | – | 6 | 2자리, 0~200, 10 | 50 |
| gamma_doubleSpinBox | `gamma_` | – | 6 | 4자리, 0~99.99, 0.1 | 0.5 |
| th_s_doubleSpinBox | `HB_th_s` | – | 9 | 4자리, 0~99.99, 0.0125 | 0.0125 |
| th_m_doubleSpinBox | `HB_th_m` | – | 9 | 4자리, 0~99.99, 0.0125 | 0.0125 |
| resolver_source_combo | `resolver_i_src` | 정수 | – | ADC=1 / Model=0 | ADC |

합계 24개. C++ 와 비교해 **`i_max_s`, `i_max_m`, `R_airgap`, `s_coupling`, `c_coupling` 없음**. 기본값도 다름: l_stator/l_mover 0.007 (C++ 0.014).

### 2.4 ui_serial_device.py (명령줄 시험 도구)
- 그래프 없는 명령줄 도구. 사용법 USD:1-6, 인자 USD:191-213.
- 할 수 있는 것:
  - `--listen`: 받은 프레임을 `RX type=0x.. seq= len= payload=<16진>` 으로 출력 (USD:156-181, 233-234)
  - `--auto-reply ack|nak`: ACK/NAK 아닌 프레임을 받으면 ACK(성공 1) 또는 NAK(코드·메시지)로 자동 답장 (USD:156-188)
  - `--send-adc CH0 CH1 CH2 CH3`: MSG_ADC_DATA(0x40) 한 프레임(float32 LE 4개) 보내기 (USD:85-87, 221-223)
  - `--wait-ack`, `--ack-timeout`: 보낸 번호(seq)에 맞는 ACK/NAK 기다리기 (USD:123-154)
- ACK 내용 형식: `ref_seq(1) + success(1) + data(128, 0 채움) + data_len(1)` = 131바이트. NAK: `ref_seq(1) + error_code(1) + message(48, 0 채움)` = 50바이트 (PROTO:160-169).
- 쓰지 않는 것: `Parameter` 데이터클래스(USD:30-61, 어디서도 안 씀), `from Viewer_sub_para_UI import Ui_SubWindow`(USD:17, 안 쓰는데 PyQt6 가 없으면 실행 실패).
- 이 프로젝트의 실제 펌웨어 시험보다는 **통신 규칙 확인용 범용 도구**.

### 2.5 Resolver.py — 어떤 알고리즘인가, 쓰이는가
- **쓰이지 않는다.** dapp_plot_serial.py 에서 import 가 주석 처리돼 있고 "펌웨어가 리졸버 추정을 직접 보낸다"고 적혀 있다(DPS:30-32, 628-629). 다른 파일에서도 import 안 함.
- 알고리즘(전류 · 전압으로 위치를 추정하는 "센서리스 리졸버"):
  1. 고정자 쪽: `V~ = V_S − r_s·i_s − l_s·(i_s − i_s_이전)/dt` (저항·인덕턴스 전압을 뺀 유기 전압) (Resolver.py:115)
  2. 그것과 이동자 전류 `i_m` 의 내적 p, 직교 성분 q 계산 → 각각 1차 IIR 저역 필터(지수 평균, α=0.095) (:116-119, 25-31)
  3. 각도 = `atan2(q, −p)` → 연속각으로 풀기(unwrap, 2π 넘어가도 이어지게) → 위치 = 각도 × `k_i`(=1/k) → 다시 IIR (:121-127, 45-48)
  4. 속도 = `w_m·k_i − (p·sin(kx) + q·cos(kx))·k_m_c_i / |i_m|²` (:129-132)
  5. 이동자 쪽도 같은 계산(고정자 전류 사용) (:135-153)
  6. 최종 위치 `x = 0.5·(x_s − x_m)`, 속도 `x_dot = IIR(x_m_dot − x_s_dot)` (:156-158)
- 의심스러운 점은 6장 참고(reset 에서 속도 필터 초기화 빠짐, 위치/속도 부호·배율 불일치).

### 2.6 기타 파일
- `UI_python\Viewer_sub_para_UI.py` / `.ui`: Designer 결과물. 두 파일 내용 일치 확인.
- `UI_python\requirements.txt`: pyserial≥3.5, PyQt6≥6.7, pyqtgraph≥0.13, numpy≥1.26.
- `UI_python\README.md`: 실행법. "기본 115200", "--control-port 로 별도 콘솔 포트" 설명(UI_python README.md:61-75).
- 루트 `Viewer_sub_para_UI.py`: **주석 6줄뿐인 빈 껍데기**(코드 없음, 루트 Viewer_sub_para_UI.py:1-8). 실행 시 `UI_python` 폴더가 먼저 검색되므로 지금은 문제 없지만, 다른 위치에서 import 하면 `Ui_SubWindow` 없음 오류.
- `run_ui_python.bat` / `.sh` / `.desktop`: 루트의 `.venv` 를 만들고 requirements 를 (requirements.txt 가 더 새로우면) 설치한 뒤 `UI_python\dapp_plot_serial.py` 실행. 인자는 그대로 넘김 (bat:1-51, sh:1-39). `.desktop` 은 리눅스 바탕화면 바로가기로 `.sh` 를 실행(.desktop:1-8).
- 루트 `README.md`: 한국어. 원본 구성 설명 — 콘솔 UART0 115200, 스트림 TinyUSB CDC, UI 기본 4,000,000. 자주 쓰는 명령 `help`, `dap_get cmd_pos`, `dap_set cmd_pos 0.01 cmd_vel 0`, `cal_resistance`, `recip_start <amplitude> [frequency_hz] [center] [waveform]`, `recip_stop` (README.md:98-127). → **`recip_start` 는 뒤 3개 인자가 생략 가능**하다고 적혀 있음(펌웨어 쪽 확인 대상).

---

## 3. 기능 비교표: UI_cpp vs UI_python vs UI_python_stm32

○ = 있음, × = 없음, △ = 일부

| 기능 | UI_cpp | UI_python | UI_python_stm32 | STM32 판에 남은 할 일 |
|---|---|---|---|---|
| 포트 수 | 2 (스트림+콘솔) | 2 | **1** (콘솔을 0x50/0x51 프레임으로) | – |
| 스트림 기본 baud | 4,000,000 | 115200 | 4,000,000 (목록에 3M·6M 추가, S32:57, 793) | 펌웨어 USART 속도와 맞출 것 |
| 가짜 보드(SIM) | × | × | ○ (FAKE) | – |
| Position/Velocity/Current/ADC 그래프 | ○ | ○ | ○ | – |
| 리졸버 x/v 겹쳐 그리기 + 켜고 끄기 | ○ | ○ | ○ | – |
| ADC RMS, v_res 평균 표시 | ○ | ○ | ○ | – |
| 창 길이 실행 중 변경 | ○ (0.1~20 s) | × (시작 인자) | × | **빠짐** |
| 갱신 주기 실행 중 변경 | ○ | × (시작 인자) | × | **빠짐** |
| 리졸버 솎기 값 변경 | ○ (1~32) | × (4 고정) | × (4 고정) | **빠짐** (펌웨어 값이 바뀌면 시간축 틀림) |
| 그래프 점 솎기(성능) | ○ (stride) | × | × | 창을 키울 때 필요 |
| 스트림 프레임 행 수 | 자유(24B 배수) | **16행 고정** | **16행 고정** (S32:700-705) | 펌웨어가 꼭 16행으로 보내거나 UI 를 풀 것 |
| ADC 프레임 행 수 | 자유(16B 배수) | 1 또는 16 | 1 또는 16 | 같음 |
| 온도 숫자 | ○ (상태줄 + 큰 숫자) | × | △ (통계 글자 끝 `temp=`, S32:1090-1091) | 큰 숫자 표시 |
| 온도 그래프(300 s) | ○ | × | × | **빠짐** |
| CSV 저장 | ○ | × | × | **빠짐** |
| PKL 저장 | × | ○ | ○ | – |
| ACK/NAK 표시 | 로그(seq,len) | 상태줄(해석) | 상태줄(해석) | – |
| 수신 16진 미리보기 · rx 바이트 수 | ○ | × | × | 배선 확인용으로 있으면 좋음 |
| 콘솔 명령 직접 입력 | ○ | × | ○ (S32:472-475) | – |
| 콘솔 응답 표시 | ○ (줄 단위) | ○ (줄 단위) | ○ (프레임 단위, 6장 버그 참고) | – |
| Apply (`dap_set`, 바뀐 것만, 220자 나눔) | ○ | ○ | ○ | – |
| 파라미터 개수 | **28** | 24 | 24 | **`i_max_s`, `i_max_m`, `R_airgap`, `s_coupling`, `c_coupling` 빠짐** |
| 파라미터 입력 범위 · 자릿수 | 넓음, 소수 6자리 | 대부분 소수 2자리 · 0~99.99 | 같음(.ui 그대로) | **cmd_pos 등 정밀도 · 범위 · sprn 음수** |
| l_stator/l_mover 기본값 | 0.014 | 0.007 | 0.007 | 어느 값이 맞는지 확인 |
| resolver_i_src 선택 | ○ (Parameters 탭) | ○ (도구막대) | ○ | – |
| Restart / Save NVS / Show NVS | ○ | × | ○ (S32:310-318) | – |
| Measure Resistance | ○ | × | ○ | – |
| 왕복 운동 시작/정지 | ○ | × | ○ (같은 인자 순서·형식, S32:485-490) | – |
| 충전 시작/정지 | ○ | × | ○ (같은 순서, S32:492-498) | **Mover A/B 기본값이 다름**: C++ 켬(MW:590-596), STM32 판 끔(S32:402-403) — 의도인지 확인 |
| DAB 시작/정지 | ○ | × | ○ (같은 순서, S32:500-505) | – |
| STOP ALL(세 정지 명령 한 번에) | × | × | ○ (S32:507-509) | – |
| 한 창(도킹) 구성 | ○ | × (창 2개) | × (창 2개) | 선택 사항 |

**UI_python_stm32 가 C++ 대비 아직 빠진 것 (정리)**
1. 파라미터 5개: `i_max_s`(250), `i_max_m`(250), `R_airgap`(0.05), `s_coupling`(0.9), `c_coupling`(0.65)
2. 파라미터 입력 범위·자릿수(.ui 기본값 소수 2자리 · 99.99 상한 · sprn 음수 불가)
3. 온도 그래프(최근 300 s)와 큰 온도 숫자
4. CSV 저장
5. 실행 중 Window [s] · Refresh [ms] · Resolver Decim 변경
6. 그래프 점 솎기(긴 창에서 성능)
7. 스트림 프레임 행 수 자유 처리(16행 고정 풀기)
8. 수신 바이트 수 · 처음 몇 덩어리 16진 미리보기(배선 확인용)
9. ACK/NAK 를 로그 창에 남기기(지금은 상태줄만, 곧 덮임)

---

## 4. pytest_console_advanced.py — 무엇을 시험하나

- **이 프로젝트와 무관한 ESP-IDF 예제(console advanced)의 남은 파일**이다. 머리에 Espressif 저작권/CC0 표기(pytest_console_advanced.py:1-2).
- 대상 칩이 `esp32`, `esp32c3` 로만 지정(:11) — 이 프로젝트의 `esp32s3` 는 빠져 있다.
- 하는 일: 2초 기다림 → 프롬프트 `<target>> ` 기다림 → `version` 입력 → 출력에 `IDF Version`, `Chip info` 가 있는지 확인(:12-24).
- UI · 프레임 · 모터 제어는 전혀 시험하지 않는다. STM32 이식에 가져갈 것 없음.

---

## 5. UI 가 펌웨어에 대해 가정하는 것 (STM32 펌웨어가 지켜야 할 것)

### 5.1 통신 규칙
1. 프레임: `0xAA | TYPE | SEQ | LEN(LE16) | PAYLOAD | CRC16(LE) | 0x55`, TYPE~CRC 구간 바이트 채우기(0xAA/0x55/0xBB → 0xBB, x^0x20) (PC:66-162, PROTO:132-157).
2. CRC16-CCITT: 다항식 0x1021, 초기 0xFFFF, 비반사, 최종 XOR 없음, 범위 TYPE~PAYLOAD (채우기 전 값) (PC:61-64, PROTO:117-121).
3. 내용 최대 1024 바이트 (PH:13, PROTO:20).
4. 모든 숫자는 **float32 리틀 엔디언**. STM32(Cortex-M7)도 리틀 엔디언이라 구조체 그대로 보내도 됨. 단 **packed(빈틈 없음)** 이어야 함(원본 protocol.h 도 `__attribute__((packed))`).
5. SEQ 는 UI 가 검사하지 않음(빠진 프레임 감지 안 함). 종류마다 따로 세도 됨.

### 5.2 종류 번호와 내용 (원본 펌웨어 `components/protocol/protocol.h:96-98, 212-264` 와 대조함)
| 종류 | 번호 | 한 행 | 행 수 | UI 가정 |
|---|---|---|---|---|
| MSG_DAPP_STREAM | 0x42 | `pos, vel, i_m0, i_m1, i_s0, i_s1` (6×float) | **16 고정**(Python), 자유(C++) | 행 간격 200 µs |
| MSG_ADC_DATA | 0x40 | `m0, m1, s0, s1` (4×float) | **16 또는 1**(Python), 자유(C++) | 행 간격 200 µs, 스트림과 같은 시각 |
| MSG_RESOLVER_DATA | 0x43 | `pos, vel` (2×float) | 자유 | 행 간격 = 200 µs × 4 (resolver_i_src=ADC) 또는 200 µs (=Model) |
| MSG_TEMP_DATA | 0x44 | `temperature_c` (1×float) | 정확히 4바이트 | 약 1초마다(원본 TEMPERATURE_PERIOD_MS 1000), 시각은 PC 가 붙임. 실패 시 NaN 보내면 "--" 표시 |
| MSG_ACK / NAK | 0x01 / 0x02 | ACK: ref_seq, success, data[128], data_len = **131 B**. NAK: ref_seq, code, msg[48] = **50 B** | | Python 은 **3바이트 미만 ACK / 2바이트 미만 NAK 를 받으면 예외로 연결이 끊김**(6장) |
| (STM32 판) MSG_CONSOLE_CMD | 0x50 | PC→보드, UTF-8 명령 한 줄, 끝 CR 없음 | | S32:598-607, PROTO(stm32):59-61 |
| (STM32 판) MSG_CONSOLE_TEXT | 0x51 | 보드→PC, UTF-8 글자(줄바꿈 포함 가능) | | S32:674-676 |

원본 펌웨어 확인 사항(참고):
- 스트림 `pos = x[1]`, `vel = x[0]` 로 **상태 배열 순서가 뒤집혀** 들어간다(원본 `dapp_usb_stream.c:71-72`). STM32 이식 때 같은 순서 유지 필요.
- ADC 프레임 내용은 `V_tld[0..3]` 이고, 이것은 `adc_mover[0], adc_mover[1], adc_stator[0], adc_stator[1]` 로 채워짐(원본 `pack_data.c:20`, `dapp_usb_stream.c:78-81`) → UI 라벨 m0,m1,s0,s1 순서와 일치. 단위는 UI 가 A(암페어)로 표시(DPS:848).
- 원본은 32칸 링의 절반(16개)씩 보냄(`DAPPEM_DATA_SAMPLES 32`, `n_samples/2`, 최대 16). 묶음이 16 보다 작아지면 Python 은 버린다.
- 리졸버: 원본은 스트림 묶음 4번마다 한 번, 쌓인 추정값(최대 16개)을 한 프레임으로 보냄. Model 모드면 솎기 1 (원본 `dapp_usb_stream.c:43-49, 106-124`, `dapp_sim_loop.c:167-174`).
- 리졸버 NaN 은 원본 펌웨어가 직전 값으로 바꿔 보냄(`dapp_usb_stream.c:110-115`). Python 도 한 번 더 바꿈.

### 5.3 시간 · 양
1. **샘플 주기 200 µs(5 kHz) 고정** — 두 UI 모두 상수로 박혀 있음(MW:32, DPS:34). `dt` 파라미터를 바꿔도 그래프 시간축은 안 바뀜. STM32 제어 주기가 다르면 UI 상수도 고쳐야 함.
2. 스트림 · ADC 는 **샘플을 빠짐없이 연속으로** 보낸다고 가정(시각 정보 없음, 행 번호×200 µs 로 시간을 만듦). 중간에 프레임을 버리면 그래프가 시간상 붙어 버림(티 안 남).
3. 리졸버 솎기 4: UI 는 펌웨어 값을 묻지 않고 자기 상수/화면값을 씀(MW:35, DPS:36). resolver_i_src 도 UI 콤보 값으로 판단(MW:1302, DPS:987) — Apply 전이거나 NVS 에서 다른 값이 올라오면 시간축이 틀림.
4. 데이터 양(16 샘플 = 3.2 ms 마다): 스트림 391 B + ADC 263 B + 리졸버(4묶음마다 135 B → 평균 약 34 B) ≈ **690 B / 3.2 ms ≈ 215 kB/s**, 채우기 몇 % 더해 약 **2.2 Mbps 이상**(UART 8N1 = 바이트당 10비트). 115200 으로는 불가능. ST-LINK 가상 COM 의 실제 최대 속도는 보드에서 확인 필요(README_STM32.md:21 과 같은 결론).
5. 원본 ESP 는 USB CDC 라 baud 무시였지만, STM32 ST-LINK 가상 COM 은 **PC 에서 고른 baud = ST-LINK 쪽 UART 속도**이므로 펌웨어 USART 설정과 반드시 같아야 함.

### 5.4 콘솔 명령
1. 줄 끝은 `\r`(CR 하나) (MW:992, DPS:334). STM32 판은 프레임에 넣고 CR 없음(S32:598-607).
2. `dap_set` 은 `이름 값` 짝을 **여러 개 한 줄에** 받고, 한 줄이 220자 안 (MW:36, DPS:55). 펌웨어 명령 줄 버퍼는 **최소 220자 + 여유**.
3. 이름은 대소문자 그대로: `V_Bat`, `HB_th_s`, `gamma_`(밑줄), `P_pos`, `R_airgap` 등.
4. `dt` 는 **초 단위**로 감(화면은 µs, ×1e-6).
5. `resolver_i_src` 는 정수 0/1.
6. 값은 `%g` 모양(예: `0.0002`, `1e-05` 같은 지수 표기도 나올 수 있음) → 펌웨어는 `strtof` 처럼 지수 표기를 읽어야 함.
7. `dap_save *`, `dap_saved *`, `restart`, `cal_resistance`, `recip_start A F C W`, `recip_stop`, `charge_start` 9인자, `charge_stop`, `dab_start` 8인자, `dab_stop` 를 이해해야 함(1.3 표의 순서 그대로).
8. Apply 는 보드 응답을 기다리지 않음 → 펌웨어가 못 받아도 UI 는 "적용됨"으로 기억. 다시 보내려면 재연결 필요.
9. `restart` — STM32 에서 의미(시스템 리셋인지, 저장값 다시 읽기인지) 정해야 함. 가짜 보드는 "출력 끄고 저장값 불러오기"로 흉내(FAKE:229-232).

---

## 6. 버그 · 의심스러운 코드

### 중요도 높음
1. **Python 해석기: 프레임 중간 0xAA 처리 오류** — PROTO:235-237 (STM32 판 protocol.py 같은 위치). 프레임 받는 중에 0xAA 가 오면 `reset()` 만 하고 `WAIT_SOF` 로 가므로, 방금 온 0xAA 가 다음 프레임의 시작인데도 버려지고 **그 다음 정상 프레임까지 잃는다**. C++ 는 `reset(); state_=Type` 으로 바로 새 프레임 시작(PC:71-74). 끊긴 프레임 하나가 프레임 두 개 손실로 커짐. 수정: `self.reset(); self.state = self.TYPE`.
2. **Python: 짧은 ACK/NAK 를 받으면 수신 스레드가 죽음** — DPS:637, 644 → PROTO:173-174, 190-191 이 `ValueError` 를 던지고, 이것이 `run()` 의 바깥 `except`(DPS:598) 까지 올라가 **포트를 닫아 버린다**. STM32 판도 같음(S32:683-695). 펌웨어가 ACK/NAK 를 보내게 되면 반드시 131/50 바이트 형식을 지키거나 UI 에 try 를 넣을 것.
3. **Python: 스트림 프레임 16행 고정** — DPS:654 (S32:701). 다른 행 수는 경고 없이 버려 그래프가 비어 보인다. ADC 도 1/16행만(DPS:661-665).
4. **Python .ui 입력 제한** — UI:20-203 에서 decimals/범위를 안 정한 스핀은 소수 2자리 · 0~99.99:
   - `cmd_pos` 가 0.01 단위밖에 안 됨(왕복 진폭 기본이 0.01 m 인 것을 보면 위치 단위가 m 로 보임 → 1 cm 단위) (UI:136-139)
   - `sprn` 음수 불가(C++ 는 −100000 허용) (UI:51-53)
   - `P_pos`, `V_Bat`, `mass` 등 상한 99.99, `R` 소수 2자리
   - STM32 판도 같은 .ui 를 씀.
5. **STM32 판: 콘솔 글자 프레임 경계 처리** — S32:517-520. 받은 `MSG_CONSOLE_TEXT` 프레임마다 따로 `splitlines()` 하므로, 펌웨어가 한 줄을 두 프레임으로 나눠 보내면 **두 줄로 끊겨 보인다**. 또 프레임마다 따로 UTF-8 해석(S32:675)이라 한글 같은 여러 바이트 글자가 프레임 경계에 걸리면 깨진다. 수정: 받은 바이트를 모아 두고 `\n` 단위로 자르기.

### 중간
6. **C++ dt 형식 정밀도** — MW:452 에서 `decimals=3` 이 `'g',3`(유효숫자 3)으로 쓰임(MW:933-936). 200 µs → `0.0002` 는 괜찮지만 123.4 µs → `0.000123` 으로 잘림. 다른 값도 '소수 6자리'로 보이지만 실제로는 '유효숫자 6' 이라 123.456789 → `123.457`.
7. **C++ Window 변경 시 데이터 · 카운터 전부 지움** — MW:674 → 701-714. 창 길이만 바꿔도 frames/samples 수가 0 으로.
8. **C++/Python 리졸버 버퍼 크기** — MW:704-707, DPS:701: 리졸버도 `창/200 µs` 칸이라 솎기 4 이면 창의 4배 기간을 담음. 화면 밖이라 안 보이지만 CSV/PKL 에는 더 긴 리졸버 기록이 들어감.
9. **C++ 그래프 솎기가 단순 건너뛰기** — MW:1284-1290. 긴 창에서 전류 파형이 엉뚱하게(겹침) 보일 수 있음. 최소/최대 보존 방식이 나음.
10. **리졸버 시간축을 UI 콤보로 판단** — MW:1300-1308, DPS:986-990. 펌웨어 실제 값과 다르면 시간이 4배 틀림. 펌웨어가 값을 알려 주거나 프레임에 간격을 넣는 편이 안전.
11. **C++ 콘솔: 줄바꿈 없는 글자 안 보임 · 무한 누적** — MW:875-892. 프롬프트처럼 `\n` 없는 글자는 표시 안 되고, `\n` 이 끝내 안 오면 `consolePendingRx_` 가 계속 커짐.
12. **C++ 직렬 오류 처리** — MW:864-873: `ResourceError` 만 처리, 나머지 오류는 조용히 무시.
13. **C++ GUI 스레드에서 쓰기 대기** — MW:994, 1028 등 `waitForBytesWritten(50)`: Apply 가 여러 줄이면 화면이 잠깐 멈출 수 있음(작음).
14. **Python: 0x44 온도가 상태줄을 덮음** — DPS:650 (원본 UI_python). STM32 판은 처리함(S32:678-681).
15. **STM32 판 send_command** — S32:985-990: 스레드 객체만 있으면 True 를 돌려줌. 포트 열기에 실패하는 동안 넣은 명령은 조용히 사라지고, Apply 는 "보냈다"로 기억함(S32:542-545 + last_applied).
16. **Apply 가 응답 확인 없이 적용 완료로 기억** — MW:1032-1035, DPS:525. 보드가 거부해도 다음 Apply 에서 그 값을 다시 안 보냄.

### 낮음 / 정리 거리
17. **Resolver.py reset 누락** — Resolver.py:90: `x_dot_avg` 필터를 초기화하지 않음.
18. **Resolver.py 위치/속도 식 불일치** — Resolver.py:156-158: 위치는 `0.5·(x_s − x_m)` 인데 속도는 `(x_m_dot − x_s_dot)` 로 **부호가 반대이고 0.5 배도 없음**. 속도가 위치의 미분과 −2배 차이. (지금은 안 쓰지만, 펌웨어 리졸버 코드가 같은 식이면 확인 필요.)
19. **Resolver.py 분산 계산 미사용** — Resolver.py:29-30, 33-34: `s2`(분산)를 계산만 하고 아무 데서도 안 씀.
20. **ui_serial_device.py 불필요 import · 미사용 클래스** — USD:17 (`Ui_SubWindow` → PyQt6 필요해짐), USD:30-61 (`Parameter`).
21. **dapp_plot_serial.py 미사용 import** — DPS:11 `deque`.
22. **run_ui_python.bat 의 errorlevel 판단** — run_ui_python.bat:25-30: 괄호 블록 안의 `%errorlevel%` 은 블록을 읽을 때 한 번에 바뀌므로 `where py` 결과가 반영되지 않음 → py 런처가 없어도 `py -3` 을 시도할 수 있음(지연 확장 `!errorlevel!` 또는 `if errorlevel 1` 써야 함).
23. **루트 Viewer_sub_para_UI.py 빈 껍데기** — 루트 Viewer_sub_para_UI.py:1-8.
24. **pytest_console_advanced.py 대상 칩에 esp32s3 없음** — :11. 프로젝트와 무관한 예제 파일.
25. **온도 시각** — MW:1244: PC 수신 시각을 써서 USB 가 밀리면 점 간격이 흔들림(표시용이라 영향 작음).
26. **충전 기본값 차이** — C++ Mover A/B 켬(MW:590-596) vs STM32 판 끔(S32:402-403). 안전 쪽으로 바꾼 것인지 확인.

---

## 7. STM32 이식을 위한 정리 (권장)

펌웨어 쪽:
1. 0x42 스트림은 **항상 16행(384 B)**, 0x40 ADC 도 16행(256 B)으로 보낼 것(Python 판 호환). 필드 순서 `pos, vel, i_m0, i_m1, i_s0, i_s1` / `m0, m1, s0, s1`.
2. 샘플 주기 200 µs 를 지키거나, 바꾸면 UI 상수(SAMPLE_PERIOD_S)도 함께.
3. 리졸버 0x43: ADC 모드 4 샘플에 1개, Model 모드 매 샘플.
4. 온도 0x44: 4바이트 float, 1초마다, 실패 시 NaN.
5. ACK/NAK 를 보낸다면 131 B / 50 B 형식 엄수(아니면 Python 이 끊김).
6. 콘솔: 0x50 받으면 한 줄 명령으로 실행, 출력은 0x51 로. 명령 줄 버퍼 ≥ 256자, `%g`/지수 표기 숫자 읽기, 28개 파라미터 이름 모두 인식.
7. USART baud 를 UI 기본(4,000,000)과 맞추고, ST-LINK 가 그 속도를 버티는지 확인. 2.2 Mbps 미만이면 데이터를 줄여야 함(예: ADC 프레임 솎기).

UI_python_stm32 쪽(고칠 때 후보):
1. protocol.py:235-237 0xAA 재동기 버그 수정
2. ACK/NAK 해석 try 로 감싸기
3. 파라미터 5개 추가 + 스핀 범위·자릿수를 C++ 값으로
4. 콘솔 글자 줄 단위로 모아 표시
5. 온도 그래프, CSV 저장, 실행 중 창 길이/리졸버 솎기 변경, 그래프 솎기, 16행 고정 풀기
