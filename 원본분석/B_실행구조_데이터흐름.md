# B. 런타임 구조 분석 (태스크 · 타이밍 · 데이터 흐름 · PC 스트리밍)

대상: `C:\Users\hamst\Desktop\CODE\2026.06.24` (ESP32-S3, ESP-IDF 5.5.2, 읽기 전용으로 분석함)
목적: STM32H755 (Cortex-M7 400 MHz, 코어 1개만 사용, FreeRTOS CMSIS-V2, 1 kHz tick) 이식 준비
표기: `파일:줄`은 그 파일 안의 실제 줄 번호다. 경로 앞부분 `components/`는 줄여 쓴 곳이 있다.

---

## 0. 결론 먼저 (한눈 요약)

- **실제로 도는 제어 루프는 `dapp_sim_loop`다.** gptimer(하드웨어 범용 타이머) 하드웨어 인터럽트가 200 µs마다 제어 태스크를 깨우고, 그 태스크가 ① ADC 전류 가져오기 → ② 모드 선택 → ③ `LEDC_HB_task()`(전류 지령 만들기 + H-브리지 PWM 출력) → ④ `dapp_solve_rk1()`(모터 모델 시뮬레이션 1스텝) → ⑤ 4번에 1번 리졸버 스냅샷 발행 → ⑥ `pack_data()`(스트림 버퍼 적재) 순서로 처리한다 (`dapp_sim_loop.c:176-250`).
- **`dapp_control`(LEDC_HB_task)과 `dapp_sim_loop`는 지금 빌드에서 살아 있고 핵심이다.** STM32에 복사되지 않았지만 반드시 다시 만들어야 한다. 이름은 "sim"이지만 실제 PWM을 내보내는 주 제어 루프다.
- **위치 피드백은 실제 센서가 아니라 모델 값이다.** `LEDC_HB_task`는 `x_sensor = x_VEC[1]`(시뮬레이션된 위치)을 쓴다 (`ledc_hb_task.c:83-84`). 실제 ADC로 계산한 리졸버 추정값은 PC로 보내기만 하고 제어에는 쓰이지 않는다.
- 사용자가 말한 "1 ms duty"는 **현재 빌드에 없다.** 1 ms 주기는 빌드에서 빠진 옛 파일 `ledc_pwm/ledc_pwm.c:19`(`TIMER_uSec 1000`)와 `dapp_solve_process()`(`dapp_solve.c:112-151`)의 흔적이다. 지금은 duty가 200 µs마다 바뀐다.
- PC 스트림은 3.2 ms마다(16샘플) DAPP 프레임 + ADC 프레임, 12.8 ms마다 리졸버 프레임, 1초마다 온도 프레임. **합계 약 216~248 kB/s → UART 8N1 기준 약 2.2~2.5 Mbaud 이상이 필요하다.** ST-LINK 가상 COM 속도가 이것을 못 받치면 데이터를 줄여야 한다.
- 펌웨어는 **수신 프레임을 해석하지 않는다.** 프레임 파서(`frame_parser_feed`)는 정의만 있고 아무도 부르지 않는다. 명령은 UART0(115200) 콘솔(linenoise)로 받는다. 따라서 STM32의 `MSG_CONSOLE_CMD 0x50`/`MSG_CONSOLE_TEXT 0x51` 방식은 **새로 만드는 기능**이다.
- 큰 위험: (1) USB 송신에서 프레임이 잘려도 모름 (`tusb_serial_device.c:142`), (2) 프레임 파서가 프레임 중간 SOF를 만나면 다음 프레임까지 버림 (`protocol.cpp:151-154`), (3) 콘솔 명령이 제어 루프가 쓰는 전역 변수를 잠금 없이 바꿈, (4) `pack_data`에 경계 검사가 없어 리셋 경쟁 시 배열 밖으로 쓸 수 있음.

---

## 1. 부팅 순서 (app_main)

`app_main`은 ESP-IDF의 main 태스크에서 돈다: 코어 0 고정(`sdkconfig` `CONFIG_ESP_MAIN_TASK_AFFINITY_CPU0=y`), 스택 7168 B(`CONFIG_ESP_MAIN_TASK_STACK_SIZE=7168`), 우선순위 1. 함수가 끝나면 main 태스크는 사라진다.

> 참고: ESP-IDF의 `xTaskCreate` 스택 크기는 **바이트** 단위다. 표준 FreeRTOS(STM32)의 `xTaskCreate`는 **워드(4바이트)** 단위, CMSIS-V2 `osThreadNew`의 `stack_size`는 **바이트** 단위다. 숫자를 그대로 옮기면 안 된다. `dapp_sim_loop.c:30-31`의 `..._STACK_WORDS` 이름은 틀린 이름이고 실제로는 바이트다.

| 순서 | 호출 (main_console_tusb_serial.c) | 만드는 태스크 | 스택(B) | 우선순위 | 코어 | 깨우는 방식 / 주기 | 하는 일 |
|---|---|---|---|---|---|---|---|
| 1 | `dapp_param_store_init()` :80 | – | – | – | – | – | NVS(플래시 키-값 저장소) 준비 |
| 2 | `dapp_param_load_all()` :81 | – | – | – | – | – | 저장된 파라미터를 전역 변수로 읽음 (제어 시작 전에 끝남) |
| 3 | `vCreate_ledc_pwm_task()` :83 | `ledc_pwm_main` | 4096 | 10 | 무관 | 1회 실행 후 `vTaskDelete` | LEDC(ESP의 PWM 장치) 타이머 13비트·4 kHz 설정, 8채널 설정, `ledc_fastpath_init()` 후 스스로 종료 (`ledc_pwm_main.c:115,139-147,521-523,527`) |
| 4 | `vCreate_ADC_DMA_Task()` :84 | `ADC_DMA_Task` | 8192 | 5 | **1** | ADC DMA 변환완료 ISR → `vTaskNotifyGiveFromISR` | 20 kHz 연속 ADC(4채널), 16바이트(4샘플)마다 깨어나 전류[A]로 변환해 `s_adc_current_packed[4]`에 저장. 시작 시 채널당 4000샘플(약 0.8초)로 오프셋 보정 (`adc_dma_main.c:24,29,123-128,216-270,280`) |
| 5 | `vCreate_dapp_sim_loop()` :85 | `dapp_resolver` | 6144 | 8 | **0** | 제어 태스크의 `xTaskNotify` (4주기마다) | 리졸버 스냅샷 큐를 비울 때까지 `resolver_task()` 실행 (`dapp_sim_loop.c:287-338,484-493`) |
|   |   | `dapp_sim_loop` | 8192 | **15** | **1** | gptimer 200 µs 알람 ISR → `vTaskNotifyGiveFromISR` | 주 제어 루프. 시작 시 `init_dappem()`·각 모드 init·타이머 시작 (`dapp_sim_loop.c:340-470,495-504`) |
| 6 | `vCreate_usb_serial()` :86 | `tusb_serial_main` | 12288 | 10 | 무관 | `xQueueReceive` 1 ms 대기 루프 | 플래시 FAT 마운트+USB MSC(저장장치), 테스트 파일, TinyUSB 설치, CDC-ACM(USB 가상 COM) 초기화. 루프에서 RX 바이트를 되돌려 보내고(에코), TX 큐에서 프레임 1개씩 전송 (`tusb_serial_device.c:260-324,333`) |
|   |   | (TinyUSB 내부 태스크) | 4096 | 5 | **1** | USB 인터럽트 | `TINYUSB_DEFAULT_CONFIG()` 기본값 (`managed_components/espressif__esp_tinyusb/include/tinyusb_default_config.h:56-65`). RX/라인상태 콜백은 이 태스크 문맥에서 실행 |
| 7 | `vCreate_mw_console_process()` :87 | `mw_console_main` | 8192 | 11 | 무관 | UART 한 줄 입력 대기(linenoise) | NVS·파라미터 목록 초기화, FAT `/data` 마운트(명령 기록), UART0 115200 콘솔, 명령 등록(system/nvs/dapp/calibration/wifi) 후 명령 실행 루프 (`mw_console_main.c:43,80-182,188`) |
| 8 | `vCreate_dapp_usb_stream_task()` :88 | `dapp_usb_stream` | 12288 | 4 | 무관 | `data_rdy_sem` (3.2 ms마다) | 반쪽 버퍼(16샘플)를 DAPP/ADC/리졸버 프레임으로 만들어 TX 큐에 넣음 (`dapp_usb_stream.c:16-19,139-164`) |
| 9 | `vCreate_temperature_task()` :89 | `temperature` | 4096 | 2 | **0** | `vTaskDelayUntil` 1000 ms | MAX6675(SPI 1 MHz) 온도 읽기, `MSG_TEMP_DATA` 전송 (`temperature.c:16-26,135-178,199`) |

시스템 태스크(참고): esp_timer 태스크(코어 0), IPC 태스크 2개, idle 2개, FreeRTOS 타이머 태스크(우선순위 1). Task WDT 5초, idle 태스크 감시 켜짐(`sdkconfig:1186-1191`).

부팅 순서상 주의:
- `console_mutex`, `data_rdy_sem`은 `app_main`이 아니라 **제어 태스크 안의 `init_dappem()`에서 만들어진다** (`dappem_global.c:999-1004`). 그래서 스트림 태스크는 `data_rdy_sem != NULL`이 될 때까지 1 ms씩 기다린다 (`dapp_usb_stream.c:143-145`).
- ADC 오프셋 보정(약 0.8초) 동안 `adc_dma_get_latest_current_packed()`가 false를 돌려주므로 (`adc_dma_main.c:110-121`) 제어 루프는 그동안 ADC 스냅샷을 갱신하지 않고 0을 쓴다 (`dapp_sim_loop.c:66-75`).
- `main/_main_/`는 ESP-IDF 콘솔 예제 원본(`console_example_main.c`에 자체 `app_main` 있음)이다. `main/CMakeLists.txt:1-5`가 `main_console_tusb_serial.c`만 SRCS로 넣으므로 **빌드되지 않는다.** `main/main/`은 빈 폴더다.
- `main/Kconfig.projbuild`는 콘솔 예제 설정 2개(`CONSOLE_STORE_HISTORY`, `CONSOLE_IGNORE_EMPTY_LINES`)뿐이다. STM32에는 필요 없다.
- `components/tusb_serial/tusb_serial.c`는 빈 함수 `func()`만 있고 CMake SRCS에도 없다 (`tusb_serial/CMakeLists.txt:2-3`). 무시해도 된다.

### 1-1. 데이터 흐름 그림

```
[하드웨어 gptimer, 1 MHz, 알람 200, 자동 재장전]
      │ ISR: dapp_control_timer_cb (IRAM)  ── s_control_tick_count++ , vTaskNotifyGiveFromISR
      ▼
[dapp_sim_loop 태스크, 우선순위 15, 코어 1]  (200 µs마다, dapp_sim_step)
  1) adc_dma_get_latest_current_packed() ──► dappem_update_cycle_adc_snapshot()
        (adc_mover/adc_stator ← 새 값, *_old ← 이전 값)
  2) 모드 선택: 저항보정 / 충전 / DAB / (기본) 왕복운동+제어
        보정·충전·DAB 모드: *_step() 안에서 직접 set_hb_mw_pwm_all() → pack_data() → 끝
  3) reciprocation_mode_step()  (cmd 값 조정)
     LEDC_HB_task(): PID → 위상/진폭 → I_ref → 전압지령 → HBridge 모델 → duty
                     → set_hb_mw_pwm_all(8채널) ──► [LEDC 하드웨어 PWM 4 kHz, 13비트]
  4) dapp_solve_rk1(): 모델 적분 (x_VEC, I_S_VEC, I_M_VEC, M/F 행렬 갱신)
  5) cycle_id % 4 == 0 (ADC모드) 이면:
        dappem_publish_resolver_snapshot() ──► [스냅샷 링 16칸, portMUX 보호]
        xTaskNotify(dapp_resolver, RUN)
  6) pack_data(&DAPP_DATA) ──► [DAPP_DATA 32칸 = 반쪽 16칸 x 2]
        16칸 찰 때마다 xSemaphoreGive(data_rdy_sem)

[ADC 하드웨어 20 kHz, 4채널 → 채널당 5 kHz, DMA 16바이트 단위]
      │ ISR: s_conv_done_cb → vTaskNotifyGiveFromISR
      ▼
[ADC_DMA_Task, 우선순위 5, 코어 1]  raw → 전압 → (V - 오프셋)/0.066 → s_adc_current_packed[4]
      (제어 루프와 동기 안 됨. 1)에서 "가장 최근 값"을 가져갈 뿐)

[dapp_resolver 태스크, 우선순위 8, 코어 0]
   스냅샷 꺼냄 → resolver_task(): v~ = Vs - R*I - L*dI/dt, 상관(p,q) IIR 평균, atan2 → x_hat
   → dappem_append_resolver_estimate(pos, vel) ──► [DAPP_RESOLVER_DATA 링 32칸, portMUX 보호]

[dapp_usb_stream 태스크, 우선순위 4]  data_rdy_sem 받으면
   DAPP_DATA 반쪽(16샘플) → MSG_DAPP_STREAM(0x42) 프레임, MSG_ADC_DATA(0x40) 프레임
   4번에 1번(ADC모드): 리졸버 링에서 최대 16개 → MSG_RESOLVER_DATA(0x43) 프레임
   → tusb_serial_tx_frame_store() ──► [TX 큐 16칸 x 2055B, 뮤텍스 보호]

[temperature 태스크, 1 s] → MSG_TEMP_DATA(0x44) → tusb_serial_tx_frame_store()

[tusb_serial_main 태스크, 우선순위 10]  루프 1회에 프레임 1개
   tinyusb_cdcacm_write_queue() + write_flush(비차단) ──► USB CDC ──► PC

[PC → USB RX] TinyUSB 콜백 → app_queue(5칸, 32B씩) → tusb_serial_main이
   받은 바이트를 그대로 MSG_HB_DATA(0x41) 프레임에 싸서 되돌려 보냄(에코). 명령 해석 없음.
[PC → UART0 115200] mw_console(linenoise) → esp_console 명령 → 전역 변수 직접 수정
```

---

## 2. 타이밍

| 항목 | 값 | 근거 |
|---|---|---|
| CPU | 240 MHz, 듀얼코어, SMP 아님(ESP 전용 FreeRTOS) | `sdkconfig:1107-1108`, `1352-1353` (`FREERTOS_UNICORE` 꺼짐) |
| FreeRTOS tick | 1000 Hz (1 ms) | `sdkconfig:1354` |
| 제어 주기 | 200 µs (5 kHz) | `dappem_global.h:19` `DAPPEM_TIMER_USEC 200`; `dapp_sim_loop.c:99-124` gptimer 1 MHz, `alarm_count=200`, 자동 재장전 |
| 제어 dt | `dt = 200e-6`, `dt_i = 1/dt` | `dappem_global.c:49-50`, `670` |
| PWM 반송파 | **4 kHz**(주기 250 µs), 13비트(최대 8191) | `ledc_pwm_main.c:115,139-147`; `dappem_global.h:22` |
| duty 갱신 | 200 µs마다 (`LEDC_HB_task` 안) | `ledc_hb_task.c:156`, `dapp_sim_loop.c:231` |
| ADC | 전체 20 kHz, 4채널 순환 → 채널당 5 kHz, DMA 프레임 16B(=4샘플)마다 ISR | `adc_dma_main.c:24,29,52,136-141` |
| 리졸버 실행 | ADC모드: 4주기마다(800 µs, 1250 Hz). 모델모드: 매 주기 | `dapp_sim_loop.c:35,167-174,236-239` |
| 스트림 배치 | 16샘플 = 3.2 ms마다 (초당 312.5회) | `dappem_global.h:21` (32칸), `pack_data.c:26-40`, `protocol.h:212` |
| 리졸버 전송 | ADC모드: 배치 4번에 1번(12.8 ms). 모델모드: 매 배치 | `dapp_usb_stream.c:19,43-50,106-107` |
| 온도 | 1000 ms | `temperature.c:25` |
| 통계 창 | 4000주기(0.8 s)마다 `cntl_run_sum`, `cntl_max_dif` 갱신 | `dapp_sim_loop.c:32,425-428` |

**ISR(인터럽트) 문맥에서 도는 것** (모두 "깨우기"만 함):
- `dapp_control_timer_cb` (`dapp_sim_loop.c:77-95`): 카운터 증가 + 제어 태스크 알림. `CONFIG_GPTIMER_ISR_HANDLER_IN_IRAM=y`(`sdkconfig:794`), `intr_priority=0`(기본 우선순위).
- `s_conv_done_cb` (`adc_dma_main.c:123-128`): ADC 태스크 알림.
- TinyUSB 하드웨어 ISR(라이브러리 내부) → TinyUSB 태스크.
- esp_timer는 현재 쓰는 곳 없음(`esp_timer_get_time()`만 시간 측정용으로 씀). LEDC 테스트용 esp_timer는 `LEDC_PWM_ENABLE_TEST_LOOP 0`이라 꺼져 있음 (`ledc_pwm_main.c:116,121-133`).

**태스크 문맥에서 도는 것**: 제어 계산 전부(`dapp_sim_step`), 리졸버, ADC 변환, 프레임 생성, USB 송신, 콘솔 명령, 온도.

**과부하(오버런) 처리**: `ulTaskNotifyTake(pdTRUE, …)`가 밀린 tick 수를 돌려주면, 몇 개가 밀렸든 **한 번만** 실행하고 나머지는 버린다 (`dapp_sim_loop.c:367,387-392`). `k_tics`는 실행할 때만 1 증가하므로(`ledc_hb_task.c:95-97`) 밀린 만큼 전기각 시간축이 실제 시간보다 늦어진다. "마감 초과" 판정은 실행시간 > 200 µs만 보고, 깨어나기까지의 지연은 보지 않는다 (`dapp_sim_loop.c:401-403`).

**PWM 4 kHz와 제어 5 kHz가 정수배가 아니다.** LEDC는 다음 PWM 주기 경계에서 duty를 반영하므로, 250 µs 주기 안에 200 µs 갱신이 들어와 일부 갱신은 덮어써지고 일부 주기는 같은 값이 두 번 나간다. ADC도 PWM과 동기화되지 않아 PWM 리플의 아무 위상에서나 샘플된다.

---

## 3. 공유 데이터와 동기화

### 3-1. 동기화 도구 목록

| 이름 | 종류 | 만드는 곳 | 주는 쪽(give/쓰기) | 받는 쪽(take/읽기) | 비고 |
|---|---|---|---|---|---|
| `data_rdy_sem` | 바이너리 세마포어 | `dappem_global.c:1002-1004` (제어 태스크) | `pack_data` (`pack_data.c:32-33,39-40`) | 스트림 태스크 (`dapp_usb_stream.c:148`) | 두 번 give 후 한 번 take면 한 배치 소실(아래 6장) |
| `console_mutex` | 뮤텍스 | `dappem_global.c:999-1001` | `c_unlock()` (`cmd_dapp_item.c:456,500`) | `c_lock()` — **모든 호출이 주석 처리됨** (`cmd_dapp_item.c:434,470,517`, `cmd_dapp.c:283`) | 사실상 안 씀. 잡지 않은 뮤텍스를 give만 함 |
| `control_mutex` | weak 전역, 값 NULL | `dappem_global.c:34` | (옛 `ledc_pwm.c:29`, 빌드 안 됨) | `dapp_solve_process` (`dapp_solve.c:123`, 호출하는 곳 없음) | 죽은 코드 |
| `s_resolver_reinit_sem` | 바이너리 세마포어 | `dapp_sim_loop.c:479-482` | 리졸버 태스크 (`:301-303`) | 제어 태스크 재초기화 (`:269-273`) | `dapp_sim_request_reinit()`을 부르는 곳이 저장소 전체에 없음 → 재초기화 경로는 죽은 코드 |
| 태스크 알림(제어) | notify 카운트 | – | gptimer ISR | `dapp_sim_loop` | 밀린 tick 수 확인용 |
| 태스크 알림(리졸버) | notify 비트 RUN/REINIT | – | 제어 태스크 `xTaskNotify(eSetBits)` (`:259`) | 리졸버 태스크 `xTaskNotifyWait` (`:298`) | |
| 태스크 알림(ADC) | notify 카운트 | – | ADC ISR | ADC 태스크 | |
| `s_resolver_snapshot_mux` | portMUX(스핀락+인터럽트 끔) | `dappem_global.c:13` | 제어(발행) | 리졸버(꺼냄), 콘솔(리셋) | 링 16칸, 가득 차면 가장 오래된 것 버림 (`:300-302`) |
| `s_resolver_stream_mux` | portMUX | `dappem_global.c:14` | 리졸버(추가) | 스트림(꺼냄), 콘솔(리셋) | 링 32칸(실사용 31), 가득 차면 오래된 것 버림 (`:377-379`) |
| `s_tx_frame_mutex` | 뮤텍스 | `tusb_serial_device.c:328-331` | 스트림/온도/tusb 루프(넣기), 라인상태 콜백(비우기) | tusb 루프(꺼냄) | 10 ms 대기 후 실패하면 프레임 버림 |
| `app_queue` | 큐 5칸 | `tusb_serial_device.c:282` | TinyUSB RX 콜백 | tusb 루프 | |
| `s_ledc_fastpath_lock` | portMUX | `ledc_fastpath.c:12` | 제어 태스크(PWM 쓰기) | – | 8채널 duty를 한 번에 반영 |
| `s_temp_lock` | portMUX | `temperature.c:32` | 온도 태스크 | `temperature_get_latest_celsius` | |

### 3-2. 잠금 없이 공유되는 주요 전역 변수

| 변수 | 쓰는 쪽 | 읽는 쪽 | 위험 |
|---|---|---|---|
| `s_adc_current_packed[4]`, `s_adc_seen_mask` (`adc_dma_main.c:58-60`) | ADC 태스크(코어1, 우선순위5) | 제어 태스크(코어1, 15) | 4채널이 서로 다른 시점 값일 수 있음(채널 간 시간 어긋남). float 1개는 원자적이라 값 자체가 깨지진 않음 |
| `x_hat_s/m`, `x_hat_*_dot`, `x_hat_*_old` (`dappem_global.c:183-188`) | 리졸버 태스크(코어0), 콘솔(`dappem_reset_resolver_pipeline` `:352-357`), 제어(`dappem_restart` `:947-952`) | `pack_data` (`pack_data.c:21-22`) | 쓰는 쪽이 셋. 리셋이 계산 도중 끼어들 수 있음 |
| 모델/제어 파라미터 전부 (`P_pos`, `i_amp_s`, `freq_s`, `l_stator`… `dappem_global.c:52-118`) | 콘솔 태스크(`QueItemSet`가 직접 대입 후 `set_func` 호출, `cmd_dapp_item.c:438-455`) | 제어 태스크 매 주기 | 값 여러 개가 반쯤 바뀐 상태로 한 주기가 돌 수 있음 |
| `myDAPP`, `g_dappem_runtime`의 HBridge/PID/필터 객체 | 콘솔 `set_params()` → `dapp_init`, `HBridge_set`, `PID_set` (`dappem_global.c:863-866,884-895,902-908`) | 제어 태스크(`HBridge_setVcmd`, `PID_v`) | 객체 내부 상태를 다른 코어에서 동시에 바꿈 |
| `DAPP_DATA`, `DAPP_RESOLVER_DATA`, 상태 벡터 전부 | 콘솔 `RESET`/`RESTART` → `dappem_restart()`의 `memset` (`cmd_dapp.c:288-289`, `dappem_global.c:910-965`) | 제어 태스크 | 6장 "pack_data 배열 밖 쓰기" 참고 |
| `resolver_i_src` (`dappem_global.c:41`) | 콘솔 | 제어, 리졸버, 스트림 | int 1개라 원자적. 단 리졸버는 바뀐 것을 스스로 감지해 상태를 리셋함(`resolver_task.c:98-107`)과 동시에 콘솔 set_func도 리셋함(중복) |
| `DAPP_DATA.r_idx`/반쪽 버퍼 | 제어(`pack_data`) | 스트림 태스크 | 스트림이 3.2 ms 안에 못 읽으면 읽는 중인 반쪽을 제어가 덮어씀 |
| `cntl_run_sum`, `cntl_max_dif`, `hb_loop_count` | 제어 | 콘솔(표시용) | 표시용이라 영향 작음 |

### 3-3. ESP 듀얼코어 전제 → 단일코어 M7에서 바뀌는 점

1. **코어 분리로 얻던 병렬성이 없어진다.** 지금은 제어(코어1)와 리졸버(코어0)가 동시에 돈다. M7에서는 리졸버(atan2f, IIR, 이동평균 2쌍)가 제어 태스크의 빈 시간에 돌아야 한다. 400 MHz M7(단정밀 FPU)이 240 MHz LX7보다 빠르므로 대체로 들어가겠지만 **DWT 사이클 카운터로 실측해야 한다.**
2. **같은 코어 1에 제어(15)·ADC(5)·TinyUSB(5)가 몰려 있다.** 지금도 ADC 태스크는 제어가 끝난 뒤에만 돈다. M7에서는 ADC를 태스크로 받지 말고 DMA+하드웨어 트리거로 바꾸는 것이 맞다(7장).
3. **portMUX(스핀락) → `taskENTER_CRITICAL()`/`taskEXIT_CRITICAL()`**(인자 없음). ISR에서 쓰면 `taskENTER_CRITICAL_FROM_ISR()`. portMUX_TYPE 변수는 지운다.
4. **경쟁 조건의 모양이 바뀐다.** 듀얼코어에서는 "동시 실행"이고, 단일코어에서는 "선점(우선순위 높은 태스크가 끼어듦)"이다. 제어 태스크가 가장 높으면 제어 한 주기 안에서는 다른 태스크가 끼어들 수 없으므로 제어가 읽는 값은 한 주기 동안 일관된다. 하지만 **콘솔이 파라미터를 반쯤 쓴 상태에서 제어가 끼어드는 문제는 그대로 남는다.** → 명령은 큐로 넘기고 제어 태스크가 주기 사이에 적용하게 바꾼다.
5. `xTaskCreatePinnedToCore` → `xTaskCreate`/`osThreadNew`. 코어 번호 인자 제거.
6. ESP의 `IRAM_ATTR`(내부 RAM에 함수 두기)는 의미가 없다. M7에서는 필요하면 ITCM에 둔다(선택).
7. `esp_timer_get_time()`(µs, 64비트) → DWT->CYCCNT(400 MHz, 32비트라 10.7초마다 넘침, 차이 계산만 하면 문제없음) 또는 1 MHz로 도는 32비트 TIM2.

---

## 4. dapp_sim_loop 과 dapp_control

### dapp_control (`components/dapp_control/ledc_hb_task.c`)
- 함수 1개 `LEDC_HB_task()` (`ledc_hb_task.c:63-164`). 이름에 task가 있지만 **태스크가 아니라 함수**다. 제어 태스크가 매 주기 부른다 (`dapp_sim_loop.c:231`).
- 하는 일:
  1. `cmd_pos += cmd_vel*dt`, 위치/속도 오차 → 속도 PID, 위치 PID (`:81-88`)
  2. 진폭 보정 `am = sqrt(1+v_cntl²)`, 위상 `v_ang = atan(v_cntl)`, 제어 위상 `Phase_` (`:89-94`)
  3. 고정자/이동자 전기각 `ang_s/ang_m = k_tics*delta ± 위상` (`:95-97`)
  4. 소프트스타트 진폭 → 2상 전류 지령 `I_S_ref`, `I_M_ref`와 미분값 (`:99-117`)
  5. 전압 지령 `V = R*I + v*F*I + L*dI + M*dI_상대` (`:35-61,119`)
  6. H-브리지 모델 4개에 전압 지령 → duty·상태·실제 출력전압 `VS_*` (`:121-138`)
  7. 상태 1이면 왼쪽 PWM, 2면 오른쪽 PWM, 그 외 둘 다 0 (`:9-28`) → 8채널 배열 → `set_hb_mw_pwm_all()` (`:140-156`)
     채널 순서: `[0,1]=고정자B L/R, [2,3]=고정자A L/R, [4,5]=이동자B L/R, [6,7]=이동자A L/R` (`ledc_hb_task.c:140-154`, `ledc_pwm_main.c:91-110`)
  8. 상태 이력 `HB_state[]`, `VS_B[][]` 32칸 링 (`:158-163`) — 스트림에는 안 쓰임
- **활성 여부: 활성.** STM32에 **필요하다.** 단 `set_hb_mw_pwm_all()`(ESP LEDC 전용) 부분만 STM32 타이머 CCR 쓰기로 바꾸면 되고, 나머지 계산은 그대로 옮길 수 있다. `ledc_pwm_main.h` 포함(`:6`)도 바꿔야 한다.

### dapp_sim_loop (`components/dapp_sim_loop/dapp_sim_loop.c`)
- 태스크 2개(제어, 리졸버)와 200 µs 하드웨어 타이머를 만들고, 매 주기 무엇을 할지 고르는 **실행 틀(스케줄러)**이다.
- 모드 우선순위: 저항 보정 → 충전 → DAB → 기본(왕복운동+LEDC_HB_task+모델) (`:184-250`). 앞의 세 모드는 `calibration/*.c`의 `*_step()`이 직접 `set_hb_mw_pwm_all()`을 부른다 (`calibration/charge.c:110`, `dab.c:118`, `resistance.c:129`).
- 시간 측정(hb/solver/pack 각각 µs, 최대값, 밀린 tick, 마감 초과) 기능 포함. 로그 출력은 모두 주석 처리됨 (`:326-330,430-457`).
- **활성 여부: 활성(main.c:85).** STM32에 **필요하다.** STM32로 이미 복사한 calibration 계산 파일들의 `*_step()`/`*_is_active()`를 부르는 곳이 이 파일뿐이라, 이것이 없으면 보정 모드가 돌지 않는다. gptimer·`esp_timer`·`xTaskCreatePinnedToCore`·portMUX 부분만 바꾸고 `dapp_sim_step()` 논리는 그대로 옮기는 것을 권한다.

### 쓰이지 않는 함수 (참고)
- `dapp_solve_process()` (`dapp_solve.c:112-151`): 옛 `control_mutex` 방식 루프. 호출 없음 → 버린다.
- `dapp_solve_rk2_m0/m1()` (`dapp_solve.c:100-110`): 호출 없음.
- `sim_adc()`, `sim_motion()` (`dapp_solve.c:153-171`): 호출 없음.
- `resolver_task_()` (`resolver_task.c:127-141`, 개루프 판): 호출 없음.
- `dapp_sim_request_reinit()` (`dapp_sim_loop.c:472-475`): 호출 없음 → 재초기화 경로 전체가 죽은 코드.
- `pack_data`의 `I_`, `VS`, `resolver` 필드 (`pack_data.c:18-22`)는 버퍼에 넣지만 스트림에는 안 나간다(`dapp_usb_stream.c:67-82`는 `x`, `I_ref`, `V_tld`만 씀). `V_tld` 필드에 실제로 들어가는 것은 ADC 전류값이다 (`pack_data.c:20`).

---

## 5. 프로토콜과 tusb_serial

### 5-1. 프레임 형식 (`protocol.h:5-20`, `protocol.cpp:90-126`)
```
SOF 0xAA | TYPE(1) | SEQ(1) | LEN(2, 리틀엔디언) | PAYLOAD(LEN) | CRC16(2, 리틀엔디언) | EOF 0x55
```
- 바이트 스터핑(데이터 안에 표시 바이트가 나오면 바꿔 쓰기): TYPE~CRC 구간에서 0xAA/0x55/0xBB가 나오면 `0xBB, (b ^ 0x20)` 두 바이트로 보냄.
- CRC: 다항식 0x1021, 초기값 0xFFFF, 표(LUT) 방식, 스터핑 **전** 바이트(TYPE+SEQ+LEN+PAYLOAD) 기준.
- **CRC 표가 표준 CRC-16/CCITT와 다르다.** `protocol.cpp:27`부터의 행(0x4884,0x58A5…)이 표준표(0x48C4,0x58E5…)와 다르고, `protocol.md:85-97`도 "123456789"의 결과가 표준 0x29B1이 아니라 0x5A80이라고 명시한다. → **STM32의 하드웨어 CRC 장치나 일반 CRC 라이브러리를 쓰면 PC와 안 맞는다. 표를 그대로 복사해야 한다.**
- 실제 고정 오버헤드는 **8바이트**(1+1+1+2+2+1)다. 주석·문서의 "7바이트"는 틀렸다 (`protocol.h:23`, `protocol.md:46`). `PROTO_HEADER_SIZE`도 5로 되어 있으나 실제 4바이트다 (`protocol.h:51-53`).

### 5-2. 실제로 쓰는 메시지 (펌웨어 → PC 방향만)

| 타입 | 값 | 보내는 곳 | 페이로드 | 크기 |
|---|---|---|---|---|
| `MSG_DAPP_STREAM` | 0x42 | 스트림 태스크 (`dapp_usb_stream.c:84-90`) | `PayloadDappSample` x16: pos(=x_VEC[1]), vel(=x_VEC[0]), i_m0, i_m1, i_s0, i_s1 (지령 전류) (`protocol.h:239-250`, `dapp_usb_stream.c:71-76`) | 24B x16 = 384B |
| `MSG_ADC_DATA` | 0x40 | 스트림 태스크 (`:93-99`) | `PayloadAdcSample` x16: ch0=이동자A, ch1=이동자B, ch2=고정자A, ch3=고정자B 전류[A] (`protocol.h:215-224`, `pack_data.c:20`) | 16B x16 = 256B |
| `MSG_RESOLVER_DATA` | 0x43 | 스트림 태스크 (`:119-125`) | `PayloadResolverSample` x(최대 16): pos, vel. NaN/무한대면 직전 값으로 대체 (`:34-41,108-116`) | 8B x16 = 128B |
| `MSG_TEMP_DATA` | 0x44 | 온도 태스크 (`temperature.c:113-129`) | float 섭씨 | 4B |
| `MSG_HB_DATA` | 0x41 | tusb 루프 (`tusb_serial_device.c:63-82,311`) | **PC가 보낸 RX 바이트를 그대로 되돌려 보냄(에코)**. 이름과 달리 H-브리지 데이터가 아님. `PayloadHbData`(`protocol.h:227-236`)는 정의만 있고 안 쓰임 | ≤32B |

나머지 타입(ACK/NAK/HEARTBEAT/BAUD_PROBE/LOGIN/HVAC 관련 0x10~0x36)은 다른 프로젝트(HVAC)에서 가져온 정의로, **이 펌웨어에서는 아무도 보내거나 받지 않는다.** `types.h` 전체가 HVAC 자료형이며 쓰이지 않는다. `ringbuffer.h`(C++ 전용)도 쓰는 곳이 없다.

### 5-3. 대역폭 (초당)

| 프레임 | 프레임 길이(스터핑 전) | 초당 횟수 | 바이트/초 |
|---|---|---|---|
| DAPP | 384+8 = 392 | 312.5 | 122,500 |
| ADC | 256+8 = 264 | 312.5 | 82,500 |
| 리졸버 (ADC모드) | 128+8 = 136 | 78.1 | 10,625 |
| 리졸버 (모델모드) | 136 | 312.5 | 42,500 |
| 온도 | 12 | 1 | 12 |
| **합계 ADC모드** | | 약 704 프레임/s | **약 215.6 kB/s** |
| **합계 모델모드** | | 약 938 프레임/s | **약 247.5 kB/s** |

- float 데이터는 바이트 값이 고르게 퍼져 있다고 보면 스터핑으로 약 1.2%(3/256) 늘어난다 → 약 218~251 kB/s.
- UART 8N1(바이트당 10비트)로 바꾸면 **약 2.2 Mbaud(ADC모드) ~ 2.5 Mbaud(모델모드)**. 여유 30%를 두면 **3 Mbaud 이상**이 필요하다. 여기에 콘솔 텍스트(0x51)가 더해진다.
- ESP32-S3의 USB CDC(Full-Speed 12 Mbps)는 충분하지만, 아래 5-5의 송신 루프 구조 때문에 실제로는 초당 약 1000프레임이 한계에 가깝다.
- `PROTO_BAUD 4000000`(`protocol.h:45`)은 정의만 있고 쓰는 곳이 없다(문서 `protocol.md:107`은 115200이라고 적혀 있어 서로 다르다). USB CDC는 baud 설정과 무관하게 동작했다.

### 5-4. 오류 처리 · baud 탐색
- **수신 파서를 쓰지 않는다.** `frame_parser_init`/`frame_parser_feed`를 부르는 곳이 저장소에 없다(검색 확인). ACK/재전송/하트비트/중복 제거도 구현되어 있지 않다.
- **자동 baud 탐색(autobaud)도 구현이 없다.** 후보 표(`protocol.cpp:259-264`)와 구조체(`protocol.h:127-148`)만 있다.
- 송신 쪽 오류 처리는 "버리기"뿐이다: TX 큐가 차거나, 10 ms 안에 뮤텍스를 못 잡거나, PC가 DTR(포트 열림 신호)을 안 켰으면 `tusb_serial_tx_frame_store()`가 false (`tusb_serial_device.c:84-112`). 스트림 태스크는 결과를 버린다 (`dapp_usb_stream.c:152`).
- SEQ는 메시지 종류별로 따로 센다(`s_dapp_tx_seq`, `s_adc_tx_seq`, `s_resolver_tx_seq`, `s_temp_tx_seq`, `s_tx_seq`). PC는 종류별 SEQ 빈틈으로 큐 단계 손실은 알 수 있지만, **세마포어 단계에서 배치가 통째로 빠진 것은 알 수 없다**(6장 B-3).
- `doc/Comm_Failure_Analysis.md`는 통신 실패 유형(정상, 송신 실패, 일부만 도착, 중복, 지연, 순서 꼬임, 비트 오류)과 판단 기준(Received/Accepted/Applied/Confirmed/On time)을 정리한 **설계 메모**다. 코드에 반영된 부분은 없다. STM32의 명령 채널(0x50/0x51)을 설계할 때 체크리스트로 쓰기 좋다: 명령마다 SEQ 기반 중복 제거, 결과 응답(ACK/ERR) 필수, 명령 유효시간.

### 5-5. tusb_serial 이 하는 일 (STM32에서 버릴 것과 남길 것)
- **버릴 것(ESP 전용)**: TinyUSB 설치, CDC-ACM 콜백, SPI 플래시 FAT + wear-levelling + USB MSC(PC에 USB 저장장치로 보이게 함), 테스트 파일 쓰기 (`tusb_serial_device.c:162-220,262-303`). 같은 `storage` 파티션을 콘솔도 `/data`로 따로 마운트한다(`mw_console_main.c:57-69`, `partitions_example.csv`) — ESP 쪽 문제지만 STM32와는 무관.
- **남길 개념**: "여러 생산자(스트림/온도/콘솔 응답)가 완성된 프레임을 한 TX 큐에 넣고, 한 곳에서만 송신한다"는 구조 (`tusb_serial_tx_frame_store`, `tusb_serial_tx_frame_send_pending`, `:84-153`). 이 API 이름을 유지하면 `dapp_usb_stream.c`를 거의 그대로 옮길 수 있다.
- DTR 기반 포트 열림 판단(`:240-258`)은 ST-LINK 가상 COM에서는 대상 MCU로 DTR이 전달되지 않으므로 쓸 수 없다. → "스트림 시작/정지" 명령으로 대신한다.
- TX 큐 메모리: 16칸 x 2055B ≈ 33 KB (`:40-61`). 실제 최대 프레임은 약 800B(392B가 전부 스터핑돼도 784B)이므로 STM32에서는 바이트 링버퍼 하나(예: 8~16 KB)로 줄이는 것이 낫다.

---

## 6. 버그 · 의심 코드

### A. 통신
1. **USB 송신 프레임이 잘려도 모른다** — `tusb_serial_device.c:142`. `tinyusb_cdcacm_write_queue()`는 FIFO 빈 공간만큼만 쓰고(`managed_components/espressif__esp_tinyusb/tinyusb_cdc_acm.c:242-249`, TX 버퍼 512B `sdkconfig` `CONFIG_TINYUSB_CDC_TX_BUFSIZE=512`) 쓴 바이트 수를 돌려주는데, 반환값을 무시한다. 392B 프레임이 앞 프레임 잔량과 겹치면 뒷부분이 버려지고 PC는 CRC 오류로 본다.
2. **송신 루프가 1회에 프레임 1개, 비면 1 ms 대기** — `tusb_serial_device.c:306-323`. 최대 약 1000프레임/s. 실제 생산 약 704~938프레임/s라 여유가 거의 없다. 한 번에 큐를 모두 비우도록 바꿔야 했다.
3. **파서가 프레임 중간의 SOF를 만나면 그 SOF까지 버린다** — `protocol.cpp:151-154`. `parser_reset()`이 상태를 `PARSE_WAIT_SOF`로 돌려서, 방금 들어온 SOF로 시작하는 **새 프레임도 놓친다.** EOF 자리에서 SOF가 와도 같다 (`protocol.cpp:234-238`). 고칠 방법: SOF를 받으면 `parser_reset()` 후 `state = PARSE_TYPE`. STM32에서 명령 수신용으로 이 파서를 처음 쓰게 되므로 꼭 고칠 것.
4. `PROTO_MAX_FRAME_WIRE = 7 + 1024*2`(`protocol.h:49`)는 헤더·CRC 스터핑과 실제 오버헤드 8B를 빼먹었다(최악 2062B). 빌더가 범위 검사를 하므로 넘치지는 않고 `false`를 돌려줄 뿐이다 (`protocol.cpp:73-84`).
5. 오버헤드 상수 오류: `PROTO_HEADER_SIZE 5`(실제 4), `PROTO_OVERHEAD` 9(실제 8), 주석 "7 bytes" (`protocol.h:23,51-53`).
6. `MSG_HB_DATA`(0x41)를 RX 에코 용도로 씀 (`tusb_serial_device.c:78`). PC 쪽에서 HB 데이터로 오해할 수 있다.
7. `types.h:189-199`의 `clock_gettime(CLOCK_MONOTONIC/REALTIME)`은 STM32 newlib(arm-none-eabi)에서 선언·정의가 없을 수 있다. 이미 STM32로 복사했다면 컴파일되는지 확인 필요(쓰이지 않으므로 지워도 됨).

### B. 동기화 · 경쟁
1. **`pack_data` 배열 밖 쓰기 가능성** — `pack_data.c:10-40`. 인덱스를 `==`로만 비교하고 `>=` 검사가 없다. 콘솔의 `RESET`/`RESTART`(`cmd_dapp.c:288-289`)가 `dappem_restart()`에서 `memset(&DAPP_DATA,0,…)` 후 `n_samples`를 다시 넣는 사이(`dappem_global.c:940-943`)에, 다른 코어의 제어 태스크가 `w_idx=31`을 읽고 `n_samples=0`을 보면 `w_idx=32`가 남고 이후 `dap_samples[32], [33]…`로 계속 넘쳐 뒤의 메모리(`DAPP_RESOLVER_DATA` 등)를 망가뜨린다. 확률은 낮지만 치명적. 고칠 방법: `if (idx >= n_samples)` 로 감싸고, 리셋은 제어 태스크 안에서 하게 한다.
2. **콘솔 명령이 제어 중인 전역·객체를 잠금 없이 바꾼다** — `cmd_dapp_item.c:438-455`(값 대입 + `set_func`), `dappem_global.c:902-908`(`set_params`: `dapp_init`, `HBridge_set`, `PID_set`). `c_lock()`은 모두 주석 처리돼 있다.
3. **바이너리 세마포어라 배치 손실이 조용히 일어난다** — `pack_data.c:33,40`. 스트림 태스크(우선순위 4, 가장 낮은 축)가 3.2 ms 안에 못 받으면 give가 한 번 사라지고 `r_idx`가 덮어써져 한 반쪽이 안 나간다. 그동안 제어가 읽는 중인 반쪽을 덮어써 **섞인 데이터**가 나갈 수도 있다 (`dapp_usb_stream.c:57,67-82`). 배치마다 증가하는 번호(배치 SEQ)가 없어 PC가 알 수 없다.
4. `c_unlock()`만 하고 `c_lock()`은 안 함 — `cmd_dapp_item.c:456,500`. 지금은 give가 실패할 뿐이지만(잡은 적 없는 뮤텍스) STM32 CMSIS `osMutexRelease`는 오류를 돌려준다. 짝을 맞추거나 지운다.
5. `x_hat_*` 리졸버 상태를 세 곳에서 씀 (리졸버 태스크 `resolver_task.c:58,64-69,98-104,114-115` / 콘솔 `dappem_global.c:352-357` / 제어 `dappem_global.c:947-952`). 리졸버 필터 객체(`g_dappem_runtime.ph_avg_*` 등)는 `init_dappem()`에서 지우고 다시 만드는데(`dappem_global.c:736-770`), 재초기화 경로가 죽은 코드라 지금은 부팅 때만 일어난다.
6. ADC 4채널 값이 한 시점 값이 아님 — `adc_dma_main.c:247-255`. 채널 단위로 덮어쓰므로 제어가 읽을 때 채널마다 최대 200 µs 차이가 날 수 있다.

### C. 타이밍 · 기타
1. 오버런 시 밀린 tick을 버리고 `k_tics`는 1만 증가 → 전기각 시간 미끄러짐 (`dapp_sim_loop.c:367,387-392`, `ledc_hb_task.c:95-97`).
2. PWM 4 kHz vs 제어 5 kHz 비정수배, ADC 비동기 샘플 (2장 끝 참고).
3. `dt_i = 4000.0f` 초기값이 `1/dt = 5000`과 다름 (`dappem_global.c:50`). `init_dappem()`→`set_cmds()`에서 고쳐지므로(`:670,1007`) 실해는 없음.
4. **소스에 Wi-Fi SSID와 비밀번호가 평문으로 있다** — `dappem_global.c:192-193`. STM32로 복사한 `dappem_global.c`에서도 지우는 것을 권한다(값은 이 보고서에 적지 않음).
5. 스택 이름 오류: `DAPP_SIM_*_STACK_WORDS`는 실제로 바이트 (`dapp_sim_loop.c:30-31`). STM32 `xTaskCreate`에 그대로 넣으면 4배(32 KB, 24 KB)가 잡힌다.
6. `mw_console_main()`은 루프를 빠져나오면 `vTaskDelete` 없이 return 한다 (`mw_console_main.c:180-182`). FreeRTOS에서 태스크 함수 return은 금지. 지금은 `CONSOLE_IGNORE_EMPTY_LINES=y`라 빠져나오지 않음.
7. 요청에 있던 "SemaphoreHandle을 정수와 비교" 패턴은 범위 안 파일과 저장소 전체에서 찾지 못했다(정규식 검색으로 확인). 세마포어 비교는 모두 `!= NULL`, `== pdTRUE`로 올바르다.
8. `volatile` 누락: 대부분의 공유 변수는 세마포어·함수 호출을 사이에 두고 읽으므로 컴파일러 최적화 문제는 실제로 드러나지 않는다. 단 `adc_dma_main.c:58-60`(ISR이 아니라 태스크가 씀), `dappem_global.c`의 파라미터들은 `volatile`이 아니다. STM32에서 ISR과 공유하거나 바쁜 대기(busy-wait)로 읽는 변수는 `volatile`을 붙이고, DMA 버퍼는 캐시 처리(7장)를 해야 한다.
9. C++ 예외: ESP 설정은 C++ 예외 켜짐(`sdkconfig:624-625` `CONFIG_COMPILER_CXX_EXCEPTIONS=y`), RTTI 꺼짐(`:626`). STM32로 복사한 `dapp/dappWrapper.cpp:30-122`가 `try { new … } catch (...)`를 쓰므로, STM32에서 `-fno-exceptions`로 빌드하면 컴파일 오류가 난다. → `-fexceptions`를 켜거나(코드 크기 증가) `new (std::nothrow)`로 바꾼다. `protocol.cpp`는 C++로 컴파일되지만 C 문법만 쓰므로 `.c`로 바꿔도 된다.

---

## 7. STM32 이식 메모 (구체안)

### 7-1. 바꿀 것 대응표

| ESP | STM32H755 (CM7) |
|---|---|
| gptimer 1 MHz, 알람 200 (`dapp_sim_loop.c:97-145`) | **권장**: 모터 PWM 타이머(TIM1/TIM8, 중앙정렬)가 TRGO로 ADC를 PWM 한가운데서 트리거 → ADC DMA 완료 인터럽트에서 `vTaskNotifyGiveFromISR(제어태스크)`. PWM 주파수를 제어 주파수의 정수배로(예: PWM 20 kHz, 제어 5 kHz = 4번에 1번 트리거, 또는 RCR 반복 카운터 사용). **간단안**: TIM6/TIM7 기본 타이머 5 kHz 업데이트 인터럽트에서 알림 |
| `vTaskNotifyGiveFromISR` | 그대로 사용 가능(CMSIS-V2 아래가 FreeRTOS). 해당 ISR의 NVIC 우선순위는 `configLIBRARY_MAX_SYSCALL_INTERRUPT_PRIORITY`보다 숫자가 크거나 같아야 FromISR API를 부를 수 있음 |
| ADC 연속 DMA + ADC 태스크(`adc_dma_main.c`) | ADC 태스크 제거. 하드웨어 트리거 + DMA로 4채널을 **같은 시점**에 읽고, 제어 태스크가 DMA 버퍼에서 직접 읽음. 오프셋 보정(채널당 평균)은 부팅 시 PWM 끈 상태에서 1회 |
| LEDC `set_hb_mw_pwm_all(duty[8])` 13비트 | 타이머 CCR 8개 쓰기 함수로 같은 이름·같은 채널 순서 유지. duty 스케일(0~8191)을 ARR에 맞게 변환. 프리로드(ARPE/OCxPE) 켜서 주기 경계에서 반영 |
| `esp_timer_get_time()` | DWT->CYCCNT / 400 (µs) |
| `portMUX` + `portENTER_CRITICAL(&mux)` | `taskENTER_CRITICAL()` / ISR에서는 `taskENTER_CRITICAL_FROM_ISR()` |
| `xTaskCreatePinnedToCore` | `osThreadNew` (stack_size는 바이트) |
| TinyUSB CDC + MSC + FAT | USART3 + DMA(TX), DMA 순환 RX + IDLE 인터럽트 |
| UART0 콘솔(linenoise, esp_console, 115200) | 같은 USART3 링크에서 `MSG_CONSOLE_CMD 0x50` 프레임으로 받은 문자열을 명령 처리기에 넘기고, 결과 문자열을 `MSG_CONSOLE_TEXT 0x51` 프레임으로 회신 |
| `ESP_LOGI` / `printf` | **같은 UART에 생 텍스트를 쓰면 바이너리 스트림이 깨진다.** `_write`를 0x51 프레임으로 감싸 TX 큐에 넣거나 로그를 끔. 제어 태스크·ISR 안에서는 로그 금지 (`dappem_global.c:359-361`의 `ESP_LOGI`는 콘솔 set_func에서 불림, `Matrix_verification()`은 `init_dappem()`에서 불림 `:1032`) |
| NVS 파라미터 저장 | 이 범위 밖(cmd_dapp). 필요하면 내장 플래시 섹터나 외부 EEPROM |

### 7-2. 태스크 배치 제안 (코어 1개)

| 태스크 | CMSIS 우선순위 | 깨우는 방식 | 내용 |
|---|---|---|---|
| (ISR) ADC-DMA 완료 또는 TIMx | NVIC 5 정도 | 하드웨어 5 kHz | 제어 태스크 알림만. (지연을 더 줄이고 싶으면 제어 계산 자체를 ISR에서 해도 됨. M7 FPU는 ISR에서 지연 스태킹으로 문제없음) |
| `ctrl` | `osPriorityRealtime` | 태스크 알림 | `dapp_sim_step()` 그대로: ADC 스냅샷 → 모드 → `LEDC_HB_task` → PWM CCR → `dapp_solve_rk1` → 리졸버 스냅샷(4주기마다) → `pack_data`. **주기 시작 시 명령 큐를 비워 파라미터 변경을 적용**(6장 B-1, B-2 해결). 실행시간·밀린 tick 측정 유지 |
| `resolver` | `osPriorityHigh` | 태스크 알림(RUN) | `resolver_task()` 반복 |
| `stream` | `osPriorityAboveNormal` | `data_rdy_sem` (카운팅 세마포어 또는 알림 카운트로 바꿔 배치 손실 감지) | 프레임 생성 → TX 링버퍼. 배치 번호 추가 권장 |
| `comm_tx` | `osPriorityAboveNormal`(또는 stream이 직접 DMA 시작) | TX DMA 완료 | 링버퍼 → USART3 TX DMA |
| `comm_rx` / `console` | `osPriorityNormal` | RX DMA IDLE/반쪽/완료 인터럽트 | `frame_parser_feed`(SOF 버그 수정본) → 0x50이면 명령 실행 → 0x51 응답. 파라미터 변경은 직접 쓰지 말고 `ctrl`로 큐 전달 |
| `temperature` | `osPriorityLow` | 1 s | 하드웨어가 있으면 |

- 제어 한 주기 실행시간 목표: 200 µs의 50% 이하(리졸버·스트림·통신이 나머지에서 돌아야 함). 먼저 DWT로 `dapp_sim_step()`과 `resolver_task()`를 재서 확인.
- FreeRTOS tick은 1 kHz 그대로 두고, 200 µs 주기는 하드웨어 타이머가 맡는다(tick으로 200 µs를 만들 수 없음).
- STM32Cube + FreeRTOS에서는 HAL 시간 기준(timebase)을 SysTick이 아닌 별도 TIM으로 바꾼다(Cube 기본 경고 사항).
- H755는 CM4 코어도 있다. 쓰지 않으면 CM4 부팅을 끄거나 대기시킨다(옵션 바이트/부트 설정).

### 7-3. UART 대역폭 대책
- 필요량: 약 2.2~2.5 Mbaud + 콘솔 텍스트. **ST-LINK 가상 COM이 실제로 얼마까지 안정적으로 되는지 먼저 측정**해야 한다(보드의 ST-LINK 버전과 지원 baud 목록에 따라 다름. 이 보고서에서는 확인하지 못함).
- 부족하면 줄이는 순서 제안: ① ADC 프레임을 2배치에 1번 ② DAPP 샘플 decimation(5 kHz → 2.5 kHz) ③ float → int16 스케일 값.
- STM32H7 DMA 주의: DMA1/DMA2는 **DTCM(0x2000_0000)에 접근할 수 없다.** TX/RX 버퍼는 AXI SRAM(0x2400_0000)이나 D2 SRAM에 두고, D-캐시를 켰다면 TX 전 `SCB_CleanDCache_by_Addr`, RX 후 `SCB_InvalidateDCache_by_Addr`(32바이트 정렬) 또는 MPU로 해당 영역을 캐시 끔.

### 7-4. 버릴 것
- `tusb_serial` 전체(TinyUSB, MSC, FAT, 파일 테스트), `tusb_serial.c`(빈 파일)
- `dapp_solve_process`, `dapp_solve_rk2_*`, `sim_adc`, `sim_motion`, `resolver_task_` (호출 없음)
- `control_mutex`, `console_mutex`(명령 큐 방식으로 대체 시), `hb_loop_count`의 weak 선언
- `protocol.h`의 HVAC 메시지·구조체, `types.h`, `ringbuffer.h` (유지해도 해는 없지만 0x50/0x51 추가 시 정리 권장)
- `HB_state[]`, `VS_B[][]` 이력 버퍼(스트림에 안 나감. 디버그용이면 유지)
- `dappem_global.c:192-193`의 Wi-Fi 계정 정보
- 재초기화 경로(`dapp_sim_request_reinit`, `s_resolver_reinit_sem`): 쓰는 곳이 없음. 명령으로 재초기화가 필요하면 그때 제대로 연결

### 7-5. 그대로 옮길 수 있는 것
- `pack_data.c`(경계 검사 1줄 추가 권장), `matrix_utils.c`(`ESP_LOGI`만 교체), `dapp_solve.c`의 `dapp_solve_rk1`과 내부 함수, `dapp_mat_update.c`, `resolver_task.c`, `ledc_hb_task.c`(PWM 출력 함수만 교체), `dapp_sim_loop.c`의 `dapp_sim_step()` 본문, `dapp_usb_stream.c`의 `dapp_usb_stream_send_ready_half()`(TX 함수 이름만 맞추면 됨), `protocol.cpp`(파서 SOF 버그 수정, CRC 표 그대로).
