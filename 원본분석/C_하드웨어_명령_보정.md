# C. 하드웨어 드라이버 · 콘솔 명령 · 파라미터 저장 · 보정 모드 분석 (ESP32-S3 → STM32H755 이식용)

대상 루트: `C:\Users\hamst\Desktop\CODE\2026.06.24` (읽기만 함, 아무것도 고치지 않음)
표기: `파일:줄` 은 위 루트 기준 상대 경로. "추정"이라고 쓴 것은 코드만으로 확정할 수 없는 것.

용어 (처음 한 번만 풀이)
- **레그(leg, 하프브리지)**: 전원(+)과 GND 사이에 트랜지스터 두 개(위 HS = High Side, 아래 LS = Low Side)를 직렬로 둔 한 쪽 다리. 가운데 점이 코일 한 끝에 붙는다.
- **H브리지**: 레그 두 개(L, R)로 코일 하나의 양 끝을 구동. 이 장비는 코일 4개(stator A/B, mover A/B) → 레그 8개.
- **듀티(duty)**: 한 PWM 주기 중 출력이 HIGH인 비율.
- **LEDC**: ESP32의 PWM 주변장치 이름(LED Controller).
- **데드타임**: HS와 LS가 동시에 켜져 단락되지 않도록 둘 다 꺼 두는 짧은 시간.
- **부트스트랩**: HS 게이트 전원을 LS가 켜질 때 충전되는 콘덴서로 만드는 방식. HS를 오래 켜 두면 전압이 떨어진다.
- **NVS**: ESP-IDF의 플래시 키-값 저장소(Non-Volatile Storage).

---

## 0. 빌드 범위 확인

| 컴포넌트 | 빌드되는 파일 | 근거 |
|---|---|---|
| ledc_pwm | `ledc_pwm_main.c`, `ledc_fastpath.c` 만 | `components/ledc_pwm/CMakeLists.txt:1-2` (duty_buffer.c, duty_calc_task.c, timer_isr.c 는 주석 처리) |
| ledc_pwm (안 씀) | `ledc_pwm.c` 도 SRCS에 없음 → 빌드 안 됨. 이 파일은 자체 `app_main()`(ledc_pwm.c:154)을 갖고 있어 넣으면 충돌함. `duty_buffer.c`(링버퍼), `duty_calc_task.c`(10비트 삼각파 테스트 듀티 생성), `timer_isr.c`(구 timer 드라이버, 본문 전부 주석)는 모두 예전 실험 코드 | |
| ledc_pwm.h | 헤더만 사용됨 (`vCreate_ledc_pwm_task` 선언, `main/main_console_tusb_serial.c:27`) | |
| adc_dma_main, dap_gpio, temperature, calibration, cmd_dapp, mw_console | 모두 빌드됨 | `main/CMakeLists.txt:23-39`, `components/mw_console/CMakeLists.txt:11-16` |

**주의 — 지시와 다른 점:** `cmd_system`, `cmd_nvs`, `cmd_wifi` 는 **빌드되고 있다.** `main/CMakeLists.txt` 에서는 주석이지만 `components/mw_console/CMakeLists.txt:13-15` 가 REQUIRES 로 끌어오고, `mw_console_main.c:107-117` 가 `register_system_common()`, `register_system_light_sleep()`, `register_system_deep_sleep()`, `register_wifi()`(CONFIG_ESP_WIFI_ENABLED=y, sdkconfig:1228), `register_nvs()` 를 호출한다. 한 줄씩:
- **cmd_system**: ESP-IDF 예제 그대로의 시스템 명령 `version`, `restart`, `free`, `heap`, `tasks`, `log_level`, `deep_sleep`, `light_sleep` (cmd_system_common.c:116-273, cmd_system_sleep.c:104,203). STM32에서는 `restart`/`version` 정도만 필요.
- **cmd_nvs**: ESP NVS를 직접 읽고 쓰는 예제 명령 `nvs_set/nvs_get/nvs_erase/nvs_erase_namespace/nvs_namespace/nvs_list` (cmd_nvs.c:548-608). 모터 기능과 무관, 이식 불필요.
- **cmd_wifi**: Wi-Fi 접속 예제 명령 `join` 하나 (cmd_wifi.c:188). STM32에는 Wi-Fi 없음, 이식 불필요.

---

## 1. PWM (가장 중요)

### 1.1 LEDC 설정 (ledc_pwm_main.c)

공통 타이머 (`ledc_pwm_main.c:139-147`):
- 모드: LEDC **low-speed** (`LEDC_LS_MODE`, :88), 타이머 **TIMER_1** (:87) — 8채널 모두 같은 타이머 하나를 공유 → 8출력 주파수·위상 동일.
- 분해능 **13비트** (:140) → 카운터 0..8191, 한 주기 = 8192 카운트.
- 주파수 **4000 Hz** (`LEDC_PWM_FREQ_HZ`, :115) → 주기 250 µs, 1카운트 ≈ 30.5 ns.
- 클럭 `LEDC_AUTO_CLK` (APB 80 MHz 선택 추정; 80 MHz/(8192×4000)=2.4414 = 625/256 이라 LEDC 소수 분주로 정확히 4000 Hz).
- 정렬: **엣지 정렬(edge-aligned, 위로만 세는 톱니파)**. 모든 채널 `hpoint=0` → 매 주기 카운터 0에서 동시에 상승(반전 채널은 하강).
- 파일 상단의 `LEDC_TIMER_0 / HIGH_SPEED / 10_BIT` 정의(:54-56)는 남은 흔적이며 사용 안 함.

채널별 (`ledc_pwm_main.c:72-82, 91-110, 162-238`):

| LEDC ch | GPIO (ESP32-S3) | 기능 | output_invert | hpoint | 초기 duty |
|---|---|---|---|---|---|
| 0 | GPIO8  | Stator B — L 레그 | 0 | 0 | 0 (:412-414에서 0으로 덮어씀) |
| 1 | GPIO9  | Stator B — R 레그 | 0 | 0 | 0 |
| 2 | GPIO1  | Stator A — L 레그 | **1 (반전)** | 0 | 0 |
| 3 | GPIO2  | Stator A — R 레그 | **1 (반전)** | 0 | 0 |
| 4 | GPIO12 | Mover B — L 레그 | 0 | 0 | 0 |
| 5 | GPIO13 | Mover B — R 레그 | 0 | 0 | 0 |
| 6 | GPIO10 | Mover A — L 레그 | **1 (반전)** | 0 | 0 |
| 7 | GPIO11 | Mover A — R 레그 | **1 (반전)** | 0 | 0 |

- 구조체 초기값에 ch0/1 duty=`LEDC_INITIAL_DUTY`(160)가 있으나(:113,165,174) `LEDC_PWM_ENABLE_TEST_LOOP=0`(:116)이라 :412-414 에서 모두 0으로 바꾼 뒤 `ledc_channel_config()`(:418-420) 한다.
- 주석 처리된 옛 핀맵(:60-70, `dap_gpio/readthis.md:16-26`)은 다른 핀(GPIO3,8-14)이다. **현재 유효한 것은 위 표**(동일 값이 `dap_gpio.h:28-38`, `ledc_pwm.h:24-34`에도 중복 정의).
- **Enable 핀**: `STATOR_B_ENL = GPIO21` (dap_gpio.h:14, ledc_pwm.h:10). `config_dap_gpio_enable()`(dap_gpio.c:50-66)가 출력+풀다운으로 설정 후 HIGH로 올리지만 **이 함수를 부르는 곳이 없다**(전체 grep). 즉 현재 펌웨어는 GPIO21을 건드리지 않는다. 다른 Enable 핀 정의는 없다.

### 1.2 런타임 출력 경로 — fastpath

- 초기화: 태스크 `ledc_pwm_main`(prio 10, 코어 지정 없음, `ledc_pwm_main.c:525-528`)이 `ledc_timer_config` → 8채널 `ledc_channel_config` → `ledc_fastpath_init()`(:422) 후 스스로 삭제(:520-521).
- `ledc_fastpath_init()` (`ledc_fastpath.c:25-36`): HAL 컨텍스트 준비, 8채널 `sig_out_en=true` + `ls_channel_update`, 준비 플래그 set.
- `ledc_fastpath_apply8(duty[8])` (`ledc_fastpath.c:38-56`): 준비 전이면 조용히 무시(:40-42). 스핀락 하나 안에서 ① 8채널 duty 레지스터 쓰기 → ② 8채널 `duty_start` + `ls_channel_update`. LEDC low-speed 채널은 update 비트를 걸면 **다음 주기 경계(카운터 overflow)에서 새 duty가 반영**된다(이중 버퍼, STM32의 preload와 같은 개념). duty 값 범위 검사·클램프 없음.
- 설계 의도(`doc/LEDC_HAL_Fastpath_Design.md:62-84, 157-166, 212-229`): 드라이버 API 16회 호출 → 한 번의 임계구역 일괄 갱신으로 채널 간 갱신 시점 차를 줄이기 위함. 주기 경계 반영이므로 8채널이 같은 주기에 바뀐다.
- 실제 런타임에서 쓰이는 것은 **`set_hb_mw_pwm_all()` 하나뿐**(`ledc_pwm_main.c:272-275` → fastpath). 레그 쌍 함수 `set_hb_mw_pwm_stator_a/b`, `set_hb_mw_pwm_mover_a/b`(:240-270, 드라이버 API 경로)는 **호출하는 곳이 없다**(grep). 다만 매핑은 동일: stator_a=ch2(L)/ch3(R), stator_b=ch0/ch1, mover_a=ch6/ch7, mover_b=ch4/ch5.

호출자: `dapp_control/ledc_hb_task.c:156`(정상 제어), `calibration/charge.c:110`, `calibration/dab.c:118`, `calibration/resistance.c:129`. 모두 제어 태스크 `dapp_sim_loop`(prio 15, 코어 1, `dapp_sim_loop.c:26-30`) 안에서 실행. 단, 콘솔의 `*_stop`/abort 도 직접 호출한다(아래 7절 경쟁 상태).

### 1.3 `duty[8]` 배열 순서와 값의 뜻

`set_hb_mw_pwm_all(const uint32_t duty[8])` 인덱스 = LEDC 채널 번호:

| idx | 코일·레그 | GPIO | 반전 |
|---|---|---|---|
| 0 | Stator B L | 8 | 아니오 |
| 1 | Stator B R | 9 | 아니오 |
| 2 | Stator A L | 1 | 예 |
| 3 | Stator A R | 2 | 예 |
| 4 | Mover B L | 12 | 아니오 |
| 5 | Mover B R | 13 | 아니오 |
| 6 | Mover A L | 10 | 예 |
| 7 | Mover A R | 11 | 예 |

(채움 코드: `ledc_hb_task.c:140-154`, charge.c:94-107, dab.c:102-115, resistance.c:113-127 — 모두 같은 순서)

- 단위: LEDC 카운트. **0 ~ 8191** (`DAPPEM_PWM_MAX_DUTY 8191U`, `dappem/dappem_global.h:22`). 8192가 100%이므로 최대값 8191 = 99.988%(주기마다 30.5 ns LOW가 남음).
- 계산: `duty_pwm = (uint32_t)(duty * 8191)`, duty는 0..1로 클램프, NaN/음수는 0 (`ledc_hb_task.c:9-28`; charge.c:53-72, dab.c:61-80 동일 복사본).
- **H브리지당 L·R 중 최대 하나만 0이 아니다**: 상태 1 → `duty_l = d, duty_r = 0`; 상태 2 → `duty_l = 0, duty_r = d`; 상태 0(및 3) → 둘 다 0 (`ledc_hb_task.c:23-27`).
- 상태 정의(`hbridge/hbridge.cpp:510-519, 818-840`): `setVcmd(v)` 는 `duty = |v|/V_B`, v>0 이면 state 1(VS=+V_B·duty), 아니면 state 2(VS=−V_B·duty; v=0이어도 state 2·duty 0). `setSW_I_cal(…, mode)`: 0 = VS 0 "lower sw on", 1 = +V_B, 2 = −V_B, 3 = VS 0 "upper sw on"(주석, hbridge.cpp:513-516). 단 PWM 변환에서는 3도 0과 똑같이 둘 다 duty 0이 되어 실제로는 "upper"가 구현되지 않는다.

### 1.4 전기적 의미 (어떤 트랜지스터가 언제 켜지나)

구 V3.5 보드는 레그당 PWM 입력 **하나**였다. `hbridge.cpp:513` 주석("state 0 = lower sw on")으로 보아 **핀 HIGH = 그 레그 HS ON, 핀 LOW = LS ON** (보드의 드라이버가 상보 신호와 데드타임을 만듦)이 기준 규칙이다.

**반전 안 된 브리지 (Stator B, Mover B):**

| 명령 | L 레그 | R 레그 | 코일 전압 (L−R) |
|---|---|---|---|
| duty_l=d, duty_r=0 (state 1) | 주기 앞 d/8192 동안 HS ON, 나머지 LS ON | 항상 LS ON | 평균 +V_B·d |
| duty_l=0, duty_r=d (state 2) | 항상 LS ON | 앞 d 동안 HS ON, 나머지 LS ON | 평균 −V_B·d |
| 둘 다 0 (state 0/3) | LS ON | LS ON | 0 V, 전류는 **두 LS를 통해 천천히 감쇠(로사이드 단락 브레이크)** |

→ 한 번에 한 레그만 스위칭하고 다른 레그는 LS 고정인 "단극(unipolar) 2레벨" 방식. OFF 구간 전류는 LS 두 개로 순환한다(slow decay). **코일을 떠 있게(Hi-Z) 두는 상태는 정상 동작 중에는 없다.**

**반전된 브리지 (Stator A, Mover A):** LEDC가 출력을 뒤집으므로 duty 0 → 핀이 **항상 HIGH**, duty_l=d → L 핀이 앞 d 동안 LOW, 나머지 HIGH.
- 구 보드의 A쪽 입력이 B쪽과 같은 규칙(HIGH=HS)이었다면: 정지 상태에서 **양쪽 HS ON(하이사이드 브레이크)**, state 1에서 L 레그가 d 동안 LS → 코일 전압 **−V_B·d** (B쪽과 극성 반대).
- 구 보드가 A쪽에만 반전 버퍼를 달아 두었다면: 반전이 상쇄되어 B쪽과 똑같이 동작.
- 코드만으로는 어느 쪽인지 **확정할 수 없다** (README·doc 어디에도 이유 없음). V3.5 회로도의 Stator A / Mover A 게이트 입력 경로를 반드시 확인해야 한다.

### 1.5 시작 · 정지 · 비활성 동작

- **리셋 직후 ~ LEDC 초기화 전**: ESP32-S3 GPIO 기본 상태(입력, 떠 있음). 출력 레벨은 구 보드 풀업/풀다운에 달림.
- **LEDC 초기화 후 duty 0**: B쪽 핀 LOW(LS ON 양쪽), A쪽 핀 HIGH(반전).
- **정상 운전 중 정지 상태**: 별도의 "출력 끄기" 기능이 없다. `ON/OFF/IDLE` 전역(dappem_global.c:44-46)은 아무 데서도 읽지 않는다. 보정 모드를 멈추면(`*_force_all_off_locked`) 4개 브리지를 state 0(둘 다 duty 0)으로 만들지만, **바로 다음 틱부터 정상 제어 `LEDC_HB_task()`가 다시 PWM을 구동**한다(`dapp_sim_loop.c:229-231`). 정상 제어는 부팅 직후부터 `i_amp_s/i_amp_m`(기본 10 A, dappem_global.c:114-115)를 소프트 상승시켜 구동한다(`ledc_hb_task.c:99-100`) — 즉 **부팅하면 바로 코일에 전류를 흘리려 한다**(이 부분 제어 로직은 다른 분석 범위지만 PWM 층 설계에 직접 영향).
- `ledc_stop()` 등 출력 차단 API는 쓰지 않음(doc:114-116, 381-387).
- 패닉 시 재부팅(sdkconfig:1151 `PANIC_PRINT_REBOOT`) → 재부팅 동안 GPIO는 기본 입력 상태.

### 1.6 STM32 PWM 층이 재현해야 할 것 (요약 규격)

1. **API 그대로 유지**: `set_hb_mw_pwm_all(const uint32_t duty[8])` 가 유일한 핫패스. 인덱스 순서는 1.3의 표. 값 0..8191을 "8192 = 100%" 로 해석. 변환 예: `CCR = (duty × 25000) >> 13` (=duty×25000/8192, 1 ESP카운트 ≈ 3.05 STM 카운트). 값 > 8192는 클램프할 것(원본은 안 함).
   레그 쌍 함수 4개는 호출처가 없으므로 같은 변환으로 얇게 구현하거나 비워 둬도 동작상 차이 없음.
2. **레그별 HS/LS 상보 출력**: 레그 하나 = 타이머 채널 하나(HS) + 그 상보 출력(LS), 하드웨어 데드타임. "duty_x = d" → 그 레그 HS ON 비율 d/8192, 나머지 LS ON.
3. **duty 0 인 레그는 "LS 계속 ON"** 이어야 한다(Hi-Z가 아님). 원본의 state 0 = 양쪽 LS ON(로사이드 브레이크). 상보 출력이 켜진 채 CCR=0 이면 자연히 그렇게 된다. 반면 **리셋·비활성·폴트 = 16개 모두 LOW(HS·LS 모두 OFF, Hi-Z)** 는 원본에 없던 새 상태다 — 이 상태에선 전류가 바디다이오드로 전원 쪽에 되돌아가 빨리 감쇠(fast decay)하고 DC 링크 전압이 튈 수 있음을 염두에 둘 것.
4. **반전 채널 처리**: 핀 레벨에서 HRTIM/TIM 출력을 반전(극성 반전)하지 말 것. 반전하면 리셋/폴트 때 기본이 "HS ON"이 되어 위험하다(A89500 입력은 액티브 HIGH + 내부 풀다운이라 LOW=꺼짐이 안전 상태). 대신 브리지별 **소프트웨어 극성 플래그**(Stator A, Mover A 에서 L/R을 바꿔 구동 → 코일 전압 부호 반전, 정지 시 LS 브레이크 유지)로 처리하고, 그 플래그를 켤지 말지는 V3.5 회로도 확인 + 벤치 시험(작은 duty로 state 1을 주고 ADC 전류 부호가 B 코일과 같은 규칙인지)으로 정한다. 하이사이드 브레이크까지 똑같이 재현할 필요는 없다고 판단(평균 전압 동일).
5. **최대 duty**: 8191은 OFF 30.5 ns로 데드타임보다 짧아 LS 펄스가 사실상 사라진다 → HS 연속 ON. 저항 보정(`resistance.c:88-90`)은 이 값을 수십 ms 유지한다. A89500이 부트스트랩 방식이면 HS 게이트 전압이 떨어질 수 있으니 최대 duty 상한(예: LS 최소 펄스 ≥ 데드타임+부트스트랩 충전 시간)을 PWM 층에서 클램프할 것. 같은 이유로 데드타임보다 짧은 작은 duty는 HS 펄스가 안 나온다(최소 펄스 처리 정책 필요).
6. **갱신 타이밍**: 원본은 다음 PWM 주기 경계에서 8채널 동시 반영. STM32에서도 preload + 주기 경계(센터 정렬이면 언더플로) 갱신, HRTIM B–E와 TIM1/TIM8 의 갱신·카운터를 **동기화**(마스터 타이머 리셋/동기 출력)해 8레그가 같은 주기에 바뀌게 할 것. 갱신 중 끊김 방지(HRTIM 갱신 금지 비트/TIM UDIS 등으로 일괄 반영).
7. **정렬 차이**: 원본은 엣지 정렬, 8채널 동시 상승. 센터 정렬로 바꿔도 단극 구동이라 평균 전압은 같다. 오히려 센터 정렬 꼭지점에서 ADC를 트리거하면 리플 평균 전류를 얻는다(2절).
8. **제어 주기와의 관계**: 원본은 PWM 4 kHz(250 µs)와 제어 5 kHz(200 µs, `dappem_global.h:19`, `dapp_sim_loop.c:101`)가 **비동기**라 어떤 주기에는 갱신 2번 중 마지막 것만 반영되는 지터가 있었다. STM32에서는 제어 루프를 PWM 주기(4 kHz) 또는 그 2배(8 kHz, 언더/오버플로 양쪽 갱신)에 묶는 것을 권장. 이때 모델의 `dt`(현재 200e-6 고정 전제)를 실제 주기로 바꿔야 한다(4.3절 `dt` 항목 참고).
9. **초기화 순서**: 출력 enable(MOE/HRTIM 출력 활성)은 ADC 오프셋 측정이 끝난 뒤, 그리고 명시적인 "운전 시작" 뒤에만(원본엔 없음, 7절).

---

## 2. ADC (adc_dma_main.c)

### 2.1 설정
- ADC1 단독, 연속(DMA) 모드 (`adc_dma_main.c:20-21`), 감쇠 12 dB(입력 약 0~3.1 V, :22), 비트폭 SOC 최대 = 12비트(:23).
- 채널과 핀 (:40-52; ESP32-S3는 ADC1_CHn = GPIO(n+1)):

| 논리 이름 | ADC1 채널 | GPIO | packed 인덱스 |
|---|---|---|---|
| MOVER_A | CH5 | GPIO6 | 0 |
| MOVER_B | CH6 | GPIO7 | 1 |
| STATOR_A | CH3 | GPIO4 | 2 |
| STATOR_B | CH4 | GPIO5 | 3 |

  (주석의 옛 매핑 :34-38, `dap_gpio/readthis.md:5-9` 는 다름 — 현재 것은 위 표)
- 샘플링 속도 `sample_freq_hz = 20 kHz` (:24, :141). ESP-IDF 연속 모드에서 이 값은 **패턴 전체의 변환 속도**이므로 채널당 약 **5 kHz**, 채널 간 약 50 µs씩 시간차(동시 샘플 아님). PWM과 **동기화되지 않음**(리플의 임의 지점을 찍음).
- DMA 프레임 `conv_frame_size = 16` 바이트 = 결과 4개(S3 결과 4바이트) = 패턴 한 바퀴, 내부 버퍼 128 바이트 (:134-137). 프레임 완료 ISR → 태스크 알림(:123-128) → 태스크가 non-blocking으로 다 읽음(:235-270).
- 태스크: prio 5, 코어 1 (:280) — 제어 태스크(prio 15, 코어 1)보다 낮다.

### 2.2 원시값 → 전류 변환
```
V_adc   = raw × 3.3 / 4095                    (:89, eFuse 보정 없음)
V_sens  = V_adc × 1.666                        (VOLTAGE_DIVIDER, :26 → 분압비 0.6)
I [A]   = (V_sens − offset_V[ch]) / 0.066      (SENSOR_SENSITIVITY 66 mV/A, :27, :92-95)
```
- 1 LSB ≈ 0.0203 A. 영점 2.5 V(센서) ≈ ADC 1.50 V ≈ raw 1862.
- 66 mV/A, 2.5 V 영점은 ACS712-30A 계열 홀센서로 보인다(추정, 회로도 확인 필요). 이 경우 측정 가능 범위는 약 ±30 A(센서 포화 약 ±37 A), ADC 쪽 이론 상한도 +40 A 안팎.
- 오프셋: 기본 2.5 V (:61). 시작 시 `adc_dma_initial_calibration(handle, 4000)`(:233)이 채널당 4000개(총 16000, 약 0.8 s) 평균 전압을 오프셋으로 저장(:163-214). 시도 상한 20000회 × 100 ms 타임아웃.
- 필터: **없음**. 채널마다 가장 최근 샘플 1개만 보관(:251-254).

### 2.3 공개 함수
- `bool adc_dma_get_latest_packed_ch3456(int16_t out[4])` (:97-108): 원시 12비트 코드(0..4095, int16로 32767 클램프 :79-85), 순서 **[MOVER_A, MOVER_B, STATOR_A, STATOR_B]**. 4채널 모두 한 번 이상 들어왔으면 true. **호출처 없음**(grep).
- `bool adc_dma_get_latest_current_packed(float out[4])` (:110-121): 위 순서의 전류 **[A]**, 같은 true 조건. 호출처: `dapp_sim_loop.c:70` 이 매 제어 틱 시작에 읽어 `dappem_update_cycle_adc_snapshot()`(dappem_global.c:275-292)으로 `adc_mover[0..1] = out[0..1]`, `adc_stator[0..1] = out[2..3]` 에 넣는다. false면 이전 값 유지(처음엔 0).
- 잠금 없음(32비트 단일 쓰기라 값 하나는 찢어지지 않지만 4채널이 서로 다른 시점 값일 수 있음).

### 2.4 STM32 이식 시 권장
- 반환 순서 [MA, MB, SA, SB]와 단위(A, float)·true 조건은 그대로 유지.
- raw 함수는 쓰는 곳이 없으니 STM32 ADC(16비트) 코드를 그대로 돌려줘도 되지만 단위가 달라진다는 점만 주석으로 남길 것.
- ADC1/2/3로 4채널을 **PWM 센터 시점에 동시 트리거**, 필요하면 오버샘플링. 변환 완료 인터럽트에서 제어 루프를 돌리면 원본보다 위상 지연·지터가 줄어든다.
- 오프셋 측정은 **모든 출력이 꺼진 상태에서** 끝낸 뒤 PWM을 켤 것(원본은 7절 문제 있음).
- 새 캐리어 보드의 센서 감도·분압비·영점에 맞춰 상수 재설정.

---

## 3. GPIO · 온도 센서

### 3.1 dap_gpio (빌드되지만 실사용 없음)
- `dap_gpios[]` = 8개 PWM 핀(dap_gpio.c:23-24, LEDC와 같은 핀).
- `config_dap_gpio_bundle()`(:26-48): 같은 핀을 dedicated GPIO 번들 출력으로 만들고 모두 0 출력. `config_dap_gpio_enable()`(:50-66): GPIO21 출력·풀다운·HIGH. `config_dap_gpio_driver()`(:68-71) = 둘 다.
- **아무 데서도 호출 안 함.** 호출하면 LEDC와 핀 충돌. 이식 불필요(단 GPIO21 "STATOR_B_ENL"이 V3.5 보드에서 무엇이었는지는 회로도 확인 권장 — 현재 펌웨어는 구동 안 함).
- `readthis.md` 는 옛 핀맵 메모(SPI·엔코더·AS5600 I2C 등)로 현재 코드와 다름.

### 3.2 온도 (temperature.c)
- 칩: **MAX6675** (K형 열전대용 SPI 변환기, 디코드 함수 이름 :94). 읽기 전용 SPI.
- 버스: SPI2_HOST, **SCK GPIO14, CS GPIO15, MISO(SO) GPIO16**, MOSI 없음 (:16-20, :40-47), 1 MHz, SPI 모드 0 (:21, :55-56), DMA 없음, 16비트 전송(:81-84).
- 해석: `T[°C] = ((raw >> 3) & 0x0FFF) × 0.25` (:100), 0~1023.75 °C, 0.25 °C 단위. 비트2(열전대 단선) 1이면 무효(:96).
- 주기: **1 s** (`vTaskDelayUntil`, :25, :171). 태스크 prio 2, 코어 0 (:22-24).
- 결과: 내부 보관(임계구역, :104-110) + 매번 USB 프레임 `MSG_TEMP_DATA`(float °C, 무효면 NaN)로 UI에 전송(:112-129, tusb 인터페이스 0).
- `g_temperature_enable`(:28) 이 0이면 태스크가 스스로 종료하지만 이를 바꾸는 명령은 없다.
- `temperature_get_latest_celsius()` (:175-191) 는 **호출처 없음** → 온도로 보호하는 로직 없음.
- STM32: SPI 아무 채널(수신 전용 16비트, ≤4.3 MHz, 모드 0)로 그대로 이식. 변환 시간이 약 0.22 s이므로 1 Hz 유지.

---

## 4. 콘솔 명령

### 4.1 콘솔 자체 (mw_console)
- 전송: **UART0, 115200 bps** (sdkconfig:1172-1182, console_settings.c:36-100). 수신 CR, 송신 CRLF 변환(:38-40). C++ UI도 이 UART에 텍스트 명령을 보낸다(`UI_cpp/src/MainWindow.cpp:941-955, 1047, 1060, 1086, 1110, 1128, 1142, 1165, 1179, 1201`).
- 한 줄 최대 256자, **인자 최대 16개**(`console_settings.c:24-25`). 프롬프트 `mWaves>` (mw_console_main.c:41, 103). 히스토리 100줄, FAT "storage" 파티션에서 로드만(console_settings.c:125-136, 저장 호출은 주석 mw_console_main.c:160).
- 태스크 prio 11, 스택 8192 (mw_console_main.c:43, 188).
- 결과 출력 규칙(mw_console_main.c:166-176): 없는 명령 → `Unrecognized command`; 명령이 0이 아닌 값 반환 → `Command returned non-zero error code: 0x%x (%s)`.
- 대부분의 결과 메시지는 `printf`가 아니라 `ESP_LOGI/E` 로 나온다 → 실제 줄 모양은 `I (<ms>) <태그>: <메시지>` (색 코드 포함 가능). UI가 이 형식을 파싱한다면 STM32에서도 비슷한 접두어를 유지하는 것이 안전.

### 4.2 보정·운전 모드 명령 (calibration/calibraion.c, 등록 :236-307)

| 명령 | 인자 (순서) | 동작 | 성공 출력 (printf) | 실패 |
|---|---|---|---|---|
| `cal_resistance` | 없음 | `resistance_calibration_start_all()` (:50-62) | `resistance calibration started` | 이미 실행/다른 모드 실행 중 → `resistance calibration is already running`, 0x103 |
| `recip_start` | `<amplitude> [frequency_hz=0.2] [center=0] [waveform 0=sine,1=triangle]` (:64-107) | `reciprocation_mode_start(center, amplitude, f, wf)` | `reciprocation started: center=%0.6f amplitude=%0.6f frequency_hz=%0.6f waveform=%d` | 인자 오류 → usage 출력, 0x102; 시작 실패 → `reciprocation start failed`, 0x103 |
| `recip_stop` | 없음 | `reciprocation_mode_abort()` | `reciprocation stopped` (실행 중 아니어도) | – |
| `charge_start` | `<sa_on> <amp_a[A]> <freq_a[Hz]> <sb_on> <amp_b[A]> <freq_b[Hz]> <rectify_on> <ma_on> <mb_on>` (:119-167) | `charge_mode_start(...)`; on 값은 0/≠0 | `charge mode started: sa=%d amp_a=%0.3f freq_a=%0.3f sb=%d amp_b=%0.3f freq_b=%0.3f rectify=%d ma=%d mb=%d` | 인자 부족 → usage, 0x102; 거부 → `charge mode start failed`, 0x103 |
| `charge_stop` | 없음 | `charge_mode_abort()` | `charge mode stopped` | – |
| `dab_start` | `<sa_on> <sb_on> <ma_on> <mb_on> <amp_s[A]> <amp_m[A]> <freq[Hz]> <phase_deg[°]>` (:179-224) | `dab_mode_start(...)` | `dab mode started: sa=%d sb=%d ma=%d mb=%d amp_s=%0.3f amp_m=%0.3f freq=%0.3f phase_deg=%0.3f` | 인자 부족 → usage, 0x102; 거부 → `dab mode start failed`, 0x103 |
| `dab_stop` | 없음 | `dab_mode_abort()` | `dab mode stopped` | – |

- 범위 검사는 각 start 함수 안: charge — amp 0~80 A, freq 0~1000 Hz, 유한값(charge.c:270-279); dab — amp 0~80 A, freq 0~1000 Hz(dab.c:279-286); recip — |center| ≤ 1000, 0 < |amplitude| ≤ 1000, 0 < |f| ≤ 1000 Hz, 음수는 절댓값으로 바꿈(reciprocation.c:78-94). 모두 다른 보정 모드가 실행 중이면 거부(상호 배타).
- **저항 보정을 멈추는 명령은 없다** (`resistance_calibration_abort()` resistance.c:198 은 호출처 없음).
- 결과 로그(ESP_LOG): 저항 — 코일별 `%s: I+=%0.6f A I-=%0.6f A R+=%0.6f ohm R-=%0.6f ohm Rest=%0.6f ohm`(resistance.c:242-249), 끝에 `done: stator_a=… stator_b=… mover_a=… mover_b=… ohm`(:342-347); 과전류 `<coil> overcurrent: %0.6f A`, 실패 `failed on <coil>`. charge/dab 과전류 `overcurrent: ...`, 정지 `stopped`.

### 4.3 파라미터 명령 (cmd_dapp/cmd_dapp.c, 등록 :475-594)

| 명령 | 인자 | 동작 | 출력 |
|---|---|---|---|
| `dap_set` | `<key> <value> [<key> <value> ...]` | 인자 3개 이상이면 항상 쌍 반복 루프(:318-326): `QueCntlSet(&opParams, key, value)` → 값 쓰기 + 항목의 `set_func` 호출. 키 `gamma` 는 `gamma_` 로 바꿈(:163-169). 없는 키도 반환값 무시하고 0 반환 | 항목마다 `I (..) QueCntlSet:  <name>, <값%f>` 와 `... <name>, set_func ptr  0x....` (cmd_dapp_item.c:524-531); 없는 키 `QueCntlSet:  <name>, not found` |
| `dap_get` | `<key>` 또는 여러 키, 또는 특수어 `*`, `stator`, `mover`, `mload`, `dapp` | 단일 키: `QueItemGet`; `*` → opParams와 opCntls 전체 목록; `stator/mover/mload/dapp` → 모델 설정 덤프(`get_*_conf`) (:339-374) | `I (..) QueItemGet:  <name>,  <값> [min <min>, max <max>]` (cmd_dapp_item.c:345-355); 없으면 `Not found: <key>` + 반환 1 |
| `dap_save` | `<key>` 또는 `*` | persistent 항목만 NVS 저장 (:421-432) | `I (..) dapp_param_store: saved <name>` / `saved %d persistent DAPP parameters`; 실패 시 `E ... dap_save failed: <err>` + 반환 1 |
| `dap_load` | `<key>` 또는 `*` | NVS → RAM, 성공 시 `set_params()` (:434-448) | `loaded <name>=<값>` 등 |
| `dap_saved` | `<key>` 또는 `*` | RAM 값과 NVS 값 나란히 출력 (:450-461) | `%-14s RAM=%s NVS=%s` 또는 `NVS=<not set>` |
| `dap_erase_params` | 없음 | 네임스페이스 `dappem` 전체 삭제 (:463-472) | `erased saved DAPP parameters` |
| `dapp` | 인자 없음 → 제어 목록 출력; 1개 → 그 제어 항목 조회; 그 외 **정확히 5개 필요**(`<cntl> <key> <val1> <val2> <val3>`, 전부 arg_str1 필수, :583-587) | `QueCntlSet(&opCntls, cntl, key)`, 이어서 cntl이 `RESET` 이면 `dappem_reset()`, `RESTART` 면 `dappem_restart()` 를 **한 번 더** 호출 (:284-289) | 로그만 |

- `dap_set` 의 `set_func` 별 효과 (dappem_global.c): `set_cmds` = 명령 관련 파생값 재계산(:897-900 → :665-675, `w_s/w_m/delta/dt_i`); `set_params` = 위 + 모델 재계산 + PID 재설정 + **H브리지 객체 재초기화**(:902-908); `set_PID_controller` = PID P/I 갱신(:869-895); `dappem_reset_resolver_pipeline`(:342).
- 그 밖에 정의만 있고 **등록 안 된** 함수: `dap_mLoad`, `dap_pCoil`(:183-253), 인자 구조체 `dap_param_args`, `dap_c_args`, `th_args`. 이식 불필요.

**`dap_set`/`dap_get` 항목 전체** (`cmd_dapp_item.c:108-143` 정의, 목록 순서 :192-230). "실제 기본값"은 dappem_global.c 의 전역 초기값(`.dfl` 문자열은 어디서도 적용되지 않음). **min/max도 전혀 검사하지 않는다**(문자열 보관용). 단위는 변수 쓰임새로 추정한 것.

| 키 | 형 | 실제 기본값 (dappem_global.c) | .dfl / min / max | set_func | NVS 저장 | 단위·의미(추정) |
|---|---|---|---|---|---|---|
| cmd_pos | float | 0.0 (:62) | 0.0 / -1e6 / 1e6 | set_cmds | – | 위치 명령(모델 길이 단위) |
| cmd_vel | float | 0.0 (:63) | 0.0 / -1e6 / 1e6 | set_cmds | – | 속도 명령 |
| f_ext | float | 0.0 (:66) | 0.0 / -1e38 / **-1e38** | set_cmds | – | 외력 [N] |
| freq_s | float | 50 (:68) | 50 / -500 / 500 | set_cmds | – | 고정자 전기 주파수 [Hz] |
| freq_m | float | 50 (:69) | 50 / -500 / 500 | set_cmds | – | 이동자 전기 주파수 [Hz] |
| x_offset | float | 0 (:64) | 0 / -1e38 / -1e38 | 없음 | – | 기계 오프셋 |
| ang_offset | float | 0 (:65) | 0 / -1e38 / -1e38 | 없음 | – | 위상 오프셋 [rad] |
| dt | float | 200e-6 (:49) | 0.0002 / 5e-5 / 2e-4 | set_params | **예** | 제어 주기 [s] |
| V_Bat | float | 48.0 (:86) | 48 / 0 / 600 | set_params | **예** | DC 링크 전압 [V] |
| R_airgap | float | 0.05 (:87) | 0.05 / 0.001 / 1.0 | set_params | **예** | 공극 관련 반경 [m] 추정 |
| s_coupling | float | 0.9 (:93) | 0.9 / 0 / 1 | set_params | **예** | 결합 계수 |
| c_coupling | float | 0.65 (:106) | 0.65 / 0 / 1 | set_params | **예** | 상호 결합 계수 |
| HB_P_s | float | 0.9 (:95) | 0.9 / 0 / 10 | set_params | – | 고정자 H브리지 이득 |
| HB_th_s | float | 0.0125 (:94) | 0.0125 / 0 / 10 | set_params | – | 고정자 H브리지 문턱 |
| HB_P_m | float | 0.9 (:103) | 0.9 / 0 / 10 | set_params | – | 이동자 이득 |
| HB_th_m | float | 0.0125 (:102) | 0.0125 / 0 / 10 | set_params | – | 이동자 문턱 |
| i_amp_s | float | 10.0 (:114) | 10 / 0 / 500 | set_params | **예** | 고정자 전류 진폭 [A] |
| i_amp_m | float | 10.0 (:115) | 10 / 0 / 500 | set_params | **예** | 이동자 전류 진폭 [A] |
| i_max_s | float | 250 (:112) | 250 / 0 / 5000 | set_params | **예** | 고정자 최대 전류 [A] — **코드 어디에서도 안 씀** |
| i_max_m | float | 250 (:113) | 250 / 0 / 5000 | set_params | **예** | 이동자 최대 전류 [A] — **안 씀** |
| ssid | char[16] | (소스에 평문 기재, :192) | – | 없음 | – | Wi-Fi SSID |
| pwd | char[16] | (소스에 평문 기재, :193) | – | 없음 | – | Wi-Fi 비밀번호 — 소스·`dap_get` 으로 노출됨 |
| P_pos | float | 0.4 (:52) | 0.4 / 0.004 / 8 | set_PID_controller | **예** | 위치 P 이득 |
| P_vel | float | 2.0 (:54) | 2.0 / 0 / 40 | set_PID_controller | **예** | 속도 P 이득 |
| I_pos | float | 0.0 (:53) | 0 / 0 / 100 | set_PID_controller | **예** | 위치 I 이득 |
| I_vel | float | 0.0 (:55) | 0 / 0 / 100 | set_PID_controller | **예** | 속도 I 이득 |
| resolver_i_src | int | 1 = ADC (:41, dappem_global.h:23-24) | 1 / 0 / 1 | dappem_reset_resolver_pipeline | – | 0=모델 전류, 1=ADC 전류 |
| PHASE | float | 0.0 (:82) | 0 / 0 / 0 | 없음 | – | 위상 보정 [rad] |
| gamma_ (`gamma` 별칭) | float | 0.5 (:84) | 0.5 / 0 / 1 | 없음 | – | 위상 분배 비율 |
| r_stator | float | 1.11 (:92) | 1.11 / 0 / 0 | set_params | **예** | 고정자 저항 [Ω] |
| r_mover | float | 1.11 (:101) | 1.11 / 0 / 0 | set_params | **예** | 이동자 저항 [Ω] |
| l_stator | float | 0.014 (:90) | 0.014 / 0 / 0 | set_params | **예** | 고정자 인덕턴스 [H] |
| l_mover | float | 0.014 (:98) | 0.014 / 0 / 0 | set_params | **예** | 이동자 인덕턴스 [H] |
| mass | float | 5.0 (:108) | 5 / 0 / 0 | set_params | **예** | 질량 [kg] |
| fric | float | 1.0 (:109) | 1 / 0 / 0 | set_params | **예** | 마찰 [N·s/m] |
| sprn | float | 0.0 (:110) | 0 / 0 / 0 | set_params | **예** | 스프링 [N/m] |
| RESTART | NONE | – | – | dappem_restart | – | 상태 벡터 0으로 (`dap_set RESTART x`) |
| RESET | NONE | – | – | dappem_reset | – | RESTART + 소프트스타트 리셋 |

opCntls (`dapp` 명령용, cmd_dapp_item.c:158-185): `ON`(float 1.0, 형식이 CHAR로 잘못 표기), `OFF`(float 0.0, CHAR), `IDLE`(float 1.0, BOOL), `RESTART`, `RESET`. `INIT`, `STATEX`, `STATEI` 는 정의만 있고 목록에 안 들어감. ON/OFF/IDLE 값은 아무 동작에도 연결돼 있지 않다.

`dt` 주의: 값은 저장·변경되지만 실제 제어 타이머는 컴파일 상수 200 µs 고정(`dapp_sim_loop.c:99-103`). `dap_set dt 0.0001` 하면 모델과 실제 주기가 어긋난다. STM32에서 제어 주기를 4 kHz(250 µs)로 바꾸면 `dt` 기본값·상한(2e-4)도 함께 고쳐야 한다.

---

## 5. 보정(캘리브레이션)·운전 모드

공통:
- 모두 제어 태스크의 `dapp_sim_step()` 안에서 매 틱(200 µs) 실행(`dapp_sim_loop.c:176-250`). 우선순위: 저항 > charge > DAB 이 활성이면 그 step만 하고 **정상 제어(`LEDC_HB_task`)와 모델 적분(`dapp_solve_rk1`)·리졸버를 건너뛴다**(:184-227). 즉 PWM을 직접 쓰는 우회 경로.
- 왕복(recip)은 우회가 아니라 정상 제어 바로 앞에서 `cmd_pos` 만 바꾼다(:230-231).
- 모드 시작/정지는 콘솔 태스크에서, step은 제어 태스크에서 → 잠금 없음(함수 이름의 `_locked` 는 실제 잠금이 아님).
- 전류는 `adc_stator[]/adc_mover[]` (2.3절, 틱 시작 때 스냅샷) 사용. 전압 출력은 **전류 피드백 없는 피드포워드**: `v = R·i_ref + L·di_ref/dt` → `HBridge_setVcmd` → duty = |v|/V_B.
- 상태 0으로 끄기 = `HBridge_setSW_I_cal(…, 0, 0)` → PWM 둘 다 0 → (B쪽) 양쪽 LS ON.

### 5.1 저항 보정 (resistance.c)
- 상태기계(:14-26, :259-362), 코일 순서 SA → SB → MA → MB:
  1. APPLY_POS (1틱): 다른 코일 모두 끄고 해당 코일 mode 1 → PWM **duty 8191(사실상 100%)** 정방향 직류 (:88-90, :141-163)
  2. SETTLE_POS 100틱 = 20 ms (:42)
  3. SAMPLE_POS 50틱 = 10 ms 평균 (:43), 끝나면 전부 끔
  4. OFF_GAP 25틱 = 5 ms (:44)
  5. APPLY_NEG / SETTLE_NEG / SAMPLE_NEG (역방향, 같은 시간)
  6. COMPUTE: `R+ = 12.0/|I+|`, `R- = 12.0/|I-|`, `Rest = 평균` (:223-257). **전압이 12.0 V로 하드코딩**(:227, 원래 `fabsf(V_Bat)` 줄은 주석 :226). |I| < 1 mA면 ERROR.
  - 코일당 약 330틱 ≈ 66 ms, 4코일 약 0.26 s.
- 안전: 매 틱 해당 코일 |I| > 80 A면 ERROR → 전부 끔 (:45, :265-271). 
- 결과는 `resistance_calibration_get_result()`로만 조회 가능한데 **호출처 없음** → `r_stator/r_mover` 에 반영 안 됨, 로그로만 봄.
- 문제: 전압 하드코딩(V_Bat 기본 48 V면 저항이 1/4로 나옴), 전류 상승 제한 없이 전체 전압 인가(48 V/1.11 Ω ≈ 43 A → 센서 포화), τ = L/R = 0.014/1.11 ≈ 12.6 ms 인데 20 ms 정착은 약 1.6τ라 전류가 아직 80% 수준 → R 과대평가. 데드타임·스위치 전압강하 무시.

### 5.2 Charge 모드 (charge.c)
- 시작(:256-316): 범위 검사 후 `ramp_down=true`, 현재 고정자 전류 기준(`I_S_ref_VEC`)을 시작점으로 저장.
- 1단계 램프다운(:355-372): `soft_fall` 로 10192틱(≈2.04 s, :31) 동안 시작 기준 → 0, 고정자 2상은 enable과 무관하게 피드포워드로 구동, **이동자는 즉시 0(state 0)** (:147-179).
- 2단계(:374-387): 상마다 `i_ref = soft_rise(amp) × sin(θ)`, θ += 2π f dt, 소프트 상승 10192틱(≈2.04 s). 각 상 독립 주파수. 꺼진 상은 0.
- 이동자 "rectify": `rectify_on && ma_on && sa_on` 이면 이동자 A를 **고정자 A와 같은 전압 v_ff**로 구동(B도 동일) (:220-230). 이름과 달리 정류 제어가 아니라 같은 전압을 거는 것.
- 안전: 고정자 활성 상의 |I| > 80 A면 중단(:28, :345-353). **이동자 전류는 검사 안 함**(rectify로 구동 중에도).
- 정지(`charge_stop`): 전부 state 0, 기준 0, 컨텍스트 지움(:318-327) → 다음 틱부터 정상 제어 재개.

### 5.3 DAB 모드 (dab.c)
- 시작(:264-332): 4코일 각각 on/off, 고정자 진폭 amp_s, 이동자 진폭 amp_m, 주파수, 위상차.
- 램프다운 4096틱(≈0.82 s, :35): 고정자·이동자 현재 기준을 모두 0으로 (:384-407).
- 운전(:410-438): `u = (cos θ, sin θ)`, 이동자 `v = u 를 +phase 만큼 회전` (:416-419), `is = amp_s·u`, `im = amp_m·v`, 각각 소프트 상승 4096틱. 피드포워드 전압은 고정자 r/l, 이동자 r/l 따로(:164-172).
- 안전: 활성 코일 4개 중 |I| > 80 A 하나라도 → 중단(:32, :373-382).
- 정지: charge와 같음(:334-343).

### 5.4 왕복(reciprocation) 모드 (reciprocation.c)
- PWM을 직접 쓰지 않음. 매 틱 `cmd_pos = center + amplitude × w(t)`, `cmd_vel = 0`, `set_cmds()` (:63-69, :140-175). w = sin(2πft) 또는 삼각파(:37-61). 시간은 한 주기마다 fmod.
- 다른 배타 모드가 켜지거나 `dt` 가 0/NaN이면 스스로 중단(:150-160).
- 정지 시 마지막 위치를 유지(:116-133).
- 안전 장치 자체는 없음(정상 제어에 의존).

### 5.5 STM32 이식 시
- 이 모드들은 `set_hb_mw_pwm_all()` 과 `adc_stator/adc_mover` 만 쓰므로 PWM·ADC 층이 1·2절 규격을 지키면 로직은 그대로 옮길 수 있다.
- 다만 8191 duty 장시간 유지(부트스트랩), 80 A 문턱(센서 범위 밖), 12 V 하드코딩, 이동자 전류 미검사, 잠금 없는 start/stop 은 고쳐서 옮기는 것을 권장.

---

## 6. NVS 파라미터 저장 (dapp_param_store.c, doc/DAPP_NVS_Parameter_Store.md)

- 네임스페이스 `dappem` (:16). 키 = 파라미터 이름 그대로(NVS 키 15자 제한 안쪽). 값 = **문자열**(`nvs_set_str`), float는 `%.9g`, double `%.17g`, int `%d`, bool 0/1 (:67-92, :177-188). 문자열 최대 64자(:17).
- 대상: `.persistent=true` 인 20개 — `dt, V_Bat, R_airgap, s_coupling, c_coupling, i_amp_s, i_amp_m, i_max_s, i_max_m, P_pos, P_vel, I_pos, I_vel, r_stator, r_mover, l_stator, l_mover, mass, fric, sprn` (cmd_dapp_item.c:115-143, doc:97-106).
- **버전 관리 없음**: 헤더·버전·CRC 없음. 키 이름이 바뀌면 그냥 "없음"으로 처리.
- 부팅: `app_main` 맨 앞에서 `dapp_param_store_init()` → `dapp_param_load_all()` (main_console_tusb_serial.c:80-81). NVS 파티션이 꽉 찼거나 새 버전이면 **NVS 전체 지우고 다시 초기화**(:225-229). 저장값 있는 키만 RAM 전역에 덮어쓰고, 없는 키는 컴파일 기본값 유지(:315-353). 이때 `set_params()` 는 부르지 않지만, 곧이어 시작되는 제어 태스크의 `init_dappem()` 이 전역값으로 모델을 만든다(doc:143-154).
- 로드 시 숫자 파싱·유한값 검사만 하고(:105-154) **min/max 범위 검사는 없음**. 하나라도 형식이 틀리면 load_all이 중간에 에러 반환(:341-347).
- 자동 저장 없음(사용자가 `dap_save` 해야 함, doc:255-261).

STM32H755 대안(간단히):
- 내부 플래시는 섹터 128 KB, 쓰기 단위 256비트(32바이트) + ECC라 같은 자리 덮어쓰기 불가. 마지막 섹터 두 개를 A/B 로 써서 `{magic, version, length, seq, CRC32} + 20개 float 바이너리 구조체(또는 key=value 문자열)` 레코드를 32바이트 정렬로 이어 쓰고, 가득 차면 다른 섹터로 옮겨 지우는 방식(또는 ST X-CUBE-EEPROM 에뮬레이션)을 권장.
- 실행 코드와 다른 뱅크에 두면 지우는 동안 코드 실행이 멈추지 않는다(섹터 지우기는 수백 ms~초 단위). 모터 운전 중 저장은 막거나 다른 뱅크 사용.
- 의미는 그대로: "저장값 있으면 우선, 없으면 컴파일 기본값". 여기에 버전·CRC·범위 검사를 추가.

---

## 7. 안전 (있는 것 / 없는 것)

있는 것
- 보정 모드 과전류 차단 80 A (charge.c:28, dab.c:32, resistance.c:45) — 소프트웨어, 틱(200 µs) 단위.
- duty NaN/음수 → 0, 1 초과 → 1 클램프 (ledc_hb_task.c:13-17 등).
- 보정 모드끼리 상호 배타.
- ESP 태스크 워치독 5 s(패닉 아님, 경고만, idle 태스크만 감시; 제어 태스크는 등록 안 됨 — `esp_task_wdt` 호출 없음), 인터럽트 워치독 300 ms, 패닉 시 재부팅, 브라운아웃 감지 (sdkconfig:1010, 1151, 1183-1191).

없는 것 / 문제
1. **정상 운전 중 과전류 보호 없음.** `i_max_s/i_max_m` 은 정의·저장만 되고 안 쓰임(dappem_global.c:112-113).
2. 보정 모드의 80 A 문턱은 전류 센서 측정 범위(약 ±30~40 A, 2.2절)보다 커서 **사실상 동작하지 않는다**.
3. **과열 보호 없음** — 온도는 읽어서 UI로 보내기만 함(temperature.c:175 호출처 없음).
4. DC 링크 전압 측정 없음(`V_Bat` 은 사용자가 넣는 상수).
5. 하드웨어 폴트 입력(nTRIP 등) 처리 없음. Enable 핀(GPIO21)도 구동 안 함.
6. **운전 시작/정지(arm/disarm) 개념 없음** — 부팅하면 바로 정상 제어가 i_amp 10 A 목표로 구동(ledc_hb_task.c:99-100, dapp_sim_loop.c:229-231). 보정 모드를 멈춰도 곧바로 정상 제어가 다시 구동.
7. 통신 끊김 감시(타임아웃) 없음.
8. ADC 오프셋 측정(약 0.8 s)이 PWM 구동과 동시에 진행될 수 있다: `vCreate_ledc_pwm_task` → `vCreate_ADC_DMA_Task` → `vCreate_dapp_sim_loop` 순으로 바로 시작(main_console_tusb_serial.c:83-85) → 오프셋에 실제 전류가 섞일 수 있고, 4채널이 다 들어오기 전엔 `adc_*` 가 0이라 보호가 눈먼 상태.
9. 콘솔 태스크가 잠금 없이 `set_params()`(H브리지 객체 재초기화 포함, dappem_global.c:902-908)와 모드 start/abort를 호출 → 제어 루프와 경쟁.

STM32에서 이미 정한 하드웨어 보호(nTRIP → HRTIM FLT / TIM BKIN, 리셋 시 전 출력 LOW)는 위 5번을 해결한다. 추가 권장: ADC 아날로그 워치독(채널별 하드웨어 과전류 → 브레이크 입력), 정상 운전 과전류(i_max) 적용, 온도 한계, arm/disarm 명령, 콘솔 → 제어 루프 메시지 큐(잠금 대신), IWDG(독립 워치독)로 제어 루프 생존 감시.

---

## 8. 버그·의심 코드 (file:line)

PWM / 하드웨어
1. `ledc_fastpath.c:46-48` — duty 상한 검사 없음(8192 초과 값이 들어오면 동작 미정). 호출자가 8191로 클램프하므로 현재는 안전.
2. `ledc_pwm_main.c:189,198,227,236` — Stator A, Mover A 출력 반전의 이유가 코드·문서 어디에도 없음. duty 0일 때 해당 핀이 계속 HIGH(1.4절). 회로도 확인 필요.
3. `ledc_pwm_main.c:115` vs `dappem/dappem_global.h:19` — PWM 4 kHz와 제어 5 kHz 비동기(갱신 누락·지터).
4. `resistance.c:88-90` — duty 8191(사실상 100%) 수십 ms 유지: 새 게이트 드라이버가 부트스트랩이면 문제.
5. `dap_gpio.c:26-71` — 쓰이지 않는 GPIO 설정 코드가 LEDC와 같은 핀을 잡음(호출 시 충돌). GPIO21 enable 미구동.
6. `ledc_pwm_main.c:54-56` — 쓰지 않는 10비트/high-speed 정의 남음(혼동 유발).

ADC
7. `adc_dma_main.c:89` — 공칭 3.3/4095 사용, eFuse 보정·감쇠 비선형 무시.
8. `adc_dma_main.c:233` — 오프셋 측정 시 PWM이 이미 돌 수 있음(7절 8번).
9. `adc_dma_main.c:24, 52` — 4채널 순차 샘플(약 50 µs 간격)·PWM 비동기·필터 없음.
10. `adc_dma_main.c:172-173` — 데이터가 안 오면 최대 20000×100 ms 동안 대기(사실상 멈춤).

보정 모드
11. `resistance.c:227` — 저항 계산 전압 12.0 V 하드코딩.
12. `resistance.c:42-43` — 정착 20 ms가 τ≈12.6 ms 대비 짧아 저항 과대평가.
13. `resistance.c:198` — abort 함수가 있지만 이를 부르는 명령이 없음(멈출 방법 없음). 결과도 어디에도 반영 안 됨(:210).
14. `charge.c:28`, `dab.c:32`, `resistance.c:45` — 80 A 문턱이 센서 범위 밖.
15. `charge.c:345-353` — rectify로 이동자를 구동해도 이동자 전류 미검사.
16. `charge.c:318-327`, `dab.c:334-343` — 콘솔에서 abort 하는 순간 제어 태스크의 step이 진행 중이면 abort 뒤에 PWM을 다시 써 버릴 수 있음(잠금 없음). `_locked` 이름은 실제 잠금이 아님.
17. `calibraion.c:137, 196` — `base = argc - 9`(DAB는 -8): 인자를 하나 덜 주면 명령 이름 자체를 첫 인자로 해석(strtol("charge_start") = 0)해 조용히 잘못 시작. 인자가 많으면 앞쪽을 버림.
18. `calibraion.c:139-147, 198-205` — strtol/strtof 실패 검사 없음(숫자 아닌 값 → 0).
19. `calibraion.c:73` — `argc < 1` 검사는 의미 없음(항상 ≥1).
20. `hbridge.cpp:346` — 소프트 램프 `reset()` 이 ESP_LOGI를 찍음; charge/DAB 전환 때 200 µs 제어 루프 안에서 로그 출력(시간 초과 위험).

콘솔·파라미터
21. `cmd_dapp.c:318-323` — `dap_set` 인자가 홀수(예 `dap_set a 1 b`)면 `argv[i+1]`가 NULL/범위 밖 → `strtof(NULL)`/`strcpy(NULL)` 로 크래시 가능. 없는 키·파싱 실패도 무시하고 0 반환.
22. `cmd_dapp_item.c:108-143` + `:512-540` — min/max 전혀 검사 안 함, `.dfl` 미사용, 숫자 파싱 실패 시 0 대입(예: 오타로 `V_Bat` → 0).
23. `cmd_dapp_item.c:159-160, 518` — `ON/OFF` 는 float 변수인데 형식이 CHAR → `dapp ON <문자열> …` 이면 4바이트 float에 문자열 strcpy(메모리 덮어쓰기). `IDLE`(BOOL)은 설정 코드가 BOOL을 처리 안 함.
24. `cmd_dapp_item.c:514-518` 등 — `char temp[16]` 에 길이 제한 없는 strcpy(긴 문자열 입력 시 스택 넘침). ssid/pwd 도 16바이트 배열.
25. `cmd_dapp.c:583-587` — `dapp` 은 인자 5개가 모두 필수라 `dapp RESET` 은 리셋이 안 되고 조회만 됨. 5개를 주면 `QueCntlSet` 이 set_func를 부른 뒤 :288-289 에서 또 불러 **두 번 실행**.
26. `cmd_dapp_item.c:404` — `QueItemGet_buf` 가 float를 double로 읽음(쓰레기 값). 현재 호출처 없음.
27. `cmd_dapp_item.c:456, 500` — `QueItemSet`/`QueItemSet_buf` 가 잡지 않은 뮤텍스를 `c_unlock()`(잠금 코드는 :434, :470 주석). 현재 호출처 없음(잠재 버그).
28. `cmd_dapp_item.c:326` — 빈 목록이면 NULL 역참조. `:263-276` `QueItemDel` 은 목록에서 실제로 빼지 않음.
29. `cmd_dapp_item.c:115` + `dapp_sim_loop.c:99-103` — `dt` 를 바꾸고 저장할 수 있지만 실제 주기는 200 µs 고정.
30. `dappem_global.c:902-908` — `set_params()` 가 콘솔 태스크에서 H브리지 객체를 재초기화(제어 루프와 경쟁).
31. `dappem_global.c:192-193` — Wi-Fi SSID/비밀번호가 소스에 평문, `dap_get pwd` 로 노출.
32. `console_settings.c:24` vs `UI_cpp/src/MainWindow.cpp:36, 938-956` — UI는 한 줄 220자까지 `dap_set` 쌍을 묶어 보내는데 콘솔 인자 상한은 16개(명령+7쌍). 그 이상은 ESP-IDF 인자 분리 동작상 조용히 잘릴 것으로 보임(ESP-IDF 소스로 확인 필요). STM32 콘솔은 인자 상한을 넉넉히(예: 64) 두거나 UI 묶음 크기를 맞출 것.
33. `dapp_param_store.c:225-229` — NVS 공간 부족/버전 변경 시 경고 없이 저장 파라미터 전체 삭제.
34. `temperature.c` 핀(GPIO14/15/16)과 `dap_gpio/readthis.md:31-34` 의 SPI 핀 기록이 다름(문서가 낡음).

---

## 9. STM32 이식 체크리스트 (이 범위만)

1. `set_hb_mw_pwm_all(duty[8])`: 인덱스 0..7 = SB_L, SB_R, SA_L, SA_R, MB_L, MB_R, MA_L, MA_R; 0..8191 → CCR 0..25000 비례; 레그별 HS=PWM, LS=상보+데드타임; duty 0 = LS 계속 ON; 갱신은 주기 경계에서 8레그 동시.
2. Stator A / Mover A 반전은 핀 반전이 아니라 브리지 극성 플래그(소프트웨어 L/R 교환)로, 회로도·벤치 시험으로 결정.
3. 최대·최소 펄스 클램프(데드타임·부트스트랩 고려).
4. 출력 활성은 ADC 오프셋 측정 후 + 명시적 arm 명령 후. 리셋·폴트·disarm = 16출력 LOW.
5. ADC: 4채널 PWM 센터 동시 샘플, 반환 순서 [MA, MB, SA, SB] A 단위, 새 센서 상수, 하드웨어 과전류(아날로그 워치독→브레이크).
6. 제어 주기를 PWM에 동기화하고 `dt` 기본값·상한 갱신.
7. 콘솔: UART 텍스트, 명령 이름·인자 순서·출력 문구 유지(UI 호환). `dap_set` 여러 쌍, `dap_get *`, `dap_save/load/saved/erase_params`, `cal_resistance`, `recip_*`, `charge_*`, `dab_*`. 인자 상한 넉넉히, 홀수 인자·범위 검사 추가. `nvs_*`, `join`, sleep 명령은 불필요.
8. 파라미터 저장: 20개 persistent 키, 플래시 A/B 섹터 + 버전 + CRC.
9. 온도: MAX6675 SPI 1 Hz, 그리고 이번에는 과열 차단에 연결.
