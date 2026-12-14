# A. 제어 수학 코어 분석 (dapp / hbridge / phase)

대상 폴더: `C:\Users\hamst\Desktop\CODE\2026.06.24` (읽기만 함, 수정 없음)
범위: `components/dapp/*`, `components/hbridge/*`, `components/phase/*`, `doc/Angle_Wrap_Optimization.md`, `doc/cpp_object_calls_in_c.md`
호출 관계를 보려고 범위 밖 파일(`dapp_control/ledc_hb_task.c`, `dappem/dappem_global.c`, `dapp_sim_loop/dapp_sim_loop.c`, `ledc_pwm/*`, `dap_gpio/*`, `calibration/*`, `cmd_dapp/cmd_dapp_item.c`, `dapp_solve/*`)도 grep 으로 확인했다.
이하 `파일:줄` 은 위 루트 기준 경로다. 사이클 수는 Cortex-M7 기준 **추정치**이며 실측이 아니다.

---

## 0. 먼저 알아둘 결론 (요약)

1. **실제 200 µs 루프에서 쓰이는 것은 일부뿐이다.**
   - 쓰임: `phase` 의 `wrap_angle_0_2pi / wrap_angle_pm_pi / get_phase2_wrapped / get_phase2`, `HBridge::setVcmd`·`setSW_I_cal`·`state`·`VS`, `PID::v`, `soft_::rise/fall/reset`, `iir::avg`, `mAvg::avg`.
   - 초기화 때만 쓰임: C++ `dapp` 클래스 전체(`dapp_create_with_config`, `dapp_init`, `dapp_update_mat`) — `dappem_global.c:864-865, 1027-1029`. 매 스텝 행렬 갱신은 C 로 다시 짠 `dapp_solve/dapp_mat_update.c:5` 가 한다.
   - 전혀 안 쓰임: `dLine` (외부 호출 0건), `HBridge::setSW_I(...)` 5종과 `setSW_I_v1` (외부 호출 0건 — grep 결과 `HBridge_setSW_I*` 는 `_cal` 만 호출됨), `inductor::update_I/get_I_dot/v`, `mLoad::set_stateVec/get_mLoad`.
2. **dap_set 의 `HB_th_s`, `HB_P_s`, `HB_th_m`, `HB_P_m` 은 현재 구동 경로에 아무 영향이 없다.** 이 값은 `HBridge::th / P` 로 들어가는데(`hbridge.cpp:377,380`), 이를 읽는 함수는 `setSW_I*` 뿐이고 실제로 쓰는 `setVcmd`(`hbridge.cpp:818-840`)는 `V_B` 만 쓴다.
3. 옛 하드웨어 가정: **다리(leg) 하나당 PWM 신호 1개**, "한쪽 다리만 PWM, 반대 다리는 duty 0"인 단극(unipolar) 방식. 그리고 **A상(고정자 A, 가동자 A) 4채널은 LEDC 출력 반전(`output_invert=1`)** 이 걸려 있다(`ledc_pwm/ledc_pwm_main.c:189,198,227,236`). STM32 이식 때 이 반전을 어떻게 재현할지 반드시 정해야 한다.
4. 런타임 메모리 누수 2건: `PID::set_PID` 가 부를 때마다 `new`(`hbridge.cpp:201-203`) → dap_set `P_pos` 등 바꿀 때마다 누수. `soft_::init_soft_` 도 같음(`hbridge.cpp:303-305`, 재초기화 때 `charge.c:242`, `dab.c:222` 등에서 호출).
5. `ledc_hb_task.c:95-96` 의 `(float)k_tics * delta_s` 는 시간이 갈수록 float 정밀도를 잃는다(약 56분 뒤 2^24 틱 초과). `phase` 모듈의 wrap 은 이미 망가진 큰 각도를 잘라 줄 뿐이라 해결이 안 된다. 이식 때 위상 누산기(phase accumulator)로 바꿔야 한다.

---

## 1. 클래스·구조체·함수별 설명

용어: **duty**(듀티) = PWM 한 주기 중 켜진 비율(0~1). **H브리지** = 코일 양 끝에 다리(leg, 반쪽 브리지) 두 개를 달아 전압 방향을 바꿀 수 있게 한 회로. **다리(leg)** = 위쪽 스위치(HS, high side)와 아래쪽 스위치(LS, low side) 한 쌍. **데드타임** = HS 와 LS 가 동시에 켜지지 않도록 둘 다 꺼 두는 짧은 시간.

### 1.1 phase 모듈 (`components/phase/phase.c`, `phase.h`)

**테이블 (LUT, look-up table = 미리 계산해 둔 값 표)**
- `N_CosSin = 512` (`phase.c:8`), 각 표는 513칸(0 ~ 2π 양 끝 포함), `static const float` 4개:
  - `Cos_u[k] = cos(θk)` (`phase.c:28`)
  - `Sin_u[k] = sin(θk)` (`phase.c:160`)
  - `Cos_v[k] = cos(θk + π/3)` (`phase.c:292`; 값 확인: k=0 → 0.5, k=128(θ=π/2) → −0.8660 = cos 150°)
  - `Cos_w[k] = cos(θk + 2π/3)` (`phase.c:424`; k=0 → −0.5, k=128 → −0.8660 = cos 210°)
  - 여기서 θk = k·2π/512. 즉 3상 u, v, w 는 **60° 간격**이다(`phase.h:24` 주석 "60 degrees apart"). 보통의 120° 3상이 아니다.
- 메모리: 4 × 513 × 4 B = 8,208 B (const → 플래시).
- `a_inc = TWO_PI / N_CosSin` (`phase.c:16`) = 0.012272 rad.

**함수**
| 함수 | 입력/출력 | 식 |
|---|---|---|
| `wrap_angle_0_2pi(angle)` (`phase.c:564-569`) | rad → [0, 2π) | `a = fmodf(angle, 2π); if (a<0) a += 2π` |
| `wrap_angle_pm_pi(angle)` (`phase.c:571-576`) | rad → [−π, π) | `a = fmodf(angle+π, 2π); if(a<0) a+=2π; return a−π` |
| `get_phase2_wrapped(angle)` (`phase.c:578-594`) | [0,2π) 가정 → `{c, s}` | `f = angle/a_inc; i=(int)f; r=f−i; if(i>=512) i=0; c=(1−r)Cos_u[i]+r·Cos_u[i+1]; s=(1−r)Sin_u[i]+r·Sin_u[i+1]` (선형 보간) |
| `get_phase2(angle)` (`phase.c:596-599`) | 임의 rad | `get_phase2_wrapped(wrap_angle_0_2pi(angle))` |
| `get_phase3_wrapped / get_phase3` (`phase.c:602-623`) | 같은 방식 | `u, v, w` = Cos_u, Cos_v, Cos_w 보간 |
| `get_phase2_(amp, angle)` (`phase.c:626-642`) | 진폭 곱한 버전 | `floorf` 사용. **헤더에 선언 없음, 호출 0건** |
| `test_phase2_/test_phase3_` (`phase.c:645-668`) | printf 시험용 | 50점 출력 |

- 보간 오차(추정): 간격 h=0.01227 에서 선형 보간 최대 오차 ≈ h²/8 ≈ 1.9e-5. float 로 충분.
- 상태: 없음(순수 함수).

**lut_512.c**: `phase.c` 의 표와 값이 동일한 `static const` 표 4개만 있음(diff 결과 빈 줄·주석 차이뿐). `phase/CMakeLists.txt` 는 `SRCS "phase.c"` 만 포함하고, 저장소 전체에서 `lut_512` 을 참조하는 곳은 0건(확인함). 즉 **고아 파일**이다. STM32CubeIDE 는 폴더 안 모든 .c 를 기본으로 빌드하므로, 빌드 제외 처리를 안 하면 쓰지 않는 static 표 경고와 플래시 낭비(링커 gc 가 없으면)가 생길 수 있다. 심볼은 static 이라 중복 정의 오류는 안 난다.

### 1.2 hbridge 모듈 (`components/hbridge/hbridge.hpp`, `hbridge.cpp`)

#### dLine (지연선, delay line) — `hbridge.hpp:37-52`, `hbridge.cpp:21-67`
- 목적: 입력을 n_delay 스텝 늦춰 돌려줌.
- 상태: `s_data[n_data]`(heap), `r_idx`, `n_delay`.
- 식 (`hbridge.cpp:21-26`):
  `y = s[r]; s[(r + n_delay) % N] = x; r = (r+1) % N; return y` → `y[k] = x[k − n_delay]` (n_delay < N 일 때).
- **버그**: 생성자 3개 모두 `nDelay` 인자를 무시한다(`hbridge.cpp:39-49, 51-62`). n_delay 는 항상 기본값 1(`hbridge.hpp:43`).
- 외부 호출 0건(래퍼 `dLine_*` 도 미사용).

#### mAvg (이동평균, moving average) — `hbridge.hpp:76-93`, `hbridge.cpp:74-130`
- 상태: `s_data[N]`(heap), `sum`, `sum2`, `idx`.
- 식: `sum += x − s[idx]; sum2 += x² − s[idx]²; s[idx]=x; idx=(idx+1)%N; avg = sum/N` (`hbridge.cpp:76-82`), 분산 `σ² = sum2/N − (sum/N)²` (`hbridge.cpp:88`).
- 사용처: 리졸버(`resolver_task.c:58`, N=8, `dappem_global.c:768-769`).
- 수치 주의: float 누적 합에 더하고 빼기를 무한 반복 → 반올림 오차가 계속 쌓임(장시간 드리프트). `mask` 는 계산만 하고 안 씀.

#### iir (1차 저역통과/평균기) — `hbridge.hpp:58-73`, `hbridge.cpp:134-180`
- 식 (`hbridge.cpp:173-174`): `y = α·x + (1−α)·y`, `s2 = β·(x−y)² + (1−β)·s2`.
- 사용처: 리졸버 `iir_avg` (`resolver_task.c:40-41`), α=0.095, β=0.105 (`dappem_global.c:747-759`).
- 수치: `1.` 리터럴 때문에 double 연산으로 승격된다(§3 참고).

#### soft_ (소프트 스타트 이득표) — `hbridge.hpp:101-119`, `hbridge.cpp:298-369`
- 초기화 (`hbridge.cpp:298-313`): `gain[k] = 0.5·(erf(−2 + 4k/n) + 1)`, k=0..n−1 → 0.0023 에서 1 근처까지 S자 곡선. `new` 로 표 할당.
- `rise(v)` (`hbridge.cpp:350-358`): `n_idx < n` 이면 `gain[n_idx++]·v`, 아니면 `v`.
- `fall(v)` (`hbridge.cpp:361-369`): `n_idx < n` 이면 `gain[n − (++n_idx)]·v`, 다 내려가면 0.
- `reset()` (`hbridge.cpp:343-347`): `n_idx = 0`. rise 와 fall 이 같은 `n_idx` 를 공유하므로 전환 시 반드시 reset 필요.
- 사용처: 구동 진폭(`ledc_hb_task.c:99-100`, n=32 → 32×200 µs = 6.4 ms 램프), 보정 모드(`charge.c`, `dab.c`).
- **누수**: `init_soft_` 가 기존 `gain_tbl` 을 지우지 않고 다시 `new` (`hbridge.cpp:303-305`). `soft_init` 재호출 경로(`charge.c:242,248`, `dab.c:222,228,...`)에서 재초기화마다 누수.

#### PID — `hbridge.hpp:135-186`, `hbridge.cpp:190-293`
- **이름은 PID 지만 진짜 적분기가 아니다.** I 항은 최근 n_data 개 오차의 "창(window) 합"이고, D 항은 한 샘플 차이다. dt 를 곱하지 않는다(단위: 샘플당).
- 식 (`hbridge.cpp:211-220`):
  `d = e − e[k−1]` ( `s[(idx+mask)%N]` = 직전 값)
  `sum = sum + e − s[idx]` (가장 오래된 값을 빼서 최근 N개 합 유지)
  `s[idx]=e; idx=(idx+1)%N`
  `out = P·e + I·sum + D·d`
- 설정: `set_PID` (`hbridge.cpp:190-209`) — P, I, D, n_data 대입, sum=0, **`s_data = new float[n]` (이전 배열 delete 없음 → 누수), `idx` 는 리셋 안 함**.
- 사용처: `pid_pos`, `pid_vel`, n_data=64 (`dappem_global.c:871-894`), 매 스텝 `PID_v` (`ledc_hb_task.c:87-88`).

#### HBridge — `hbridge.hpp:209-296`, `hbridge.cpp:372-845`
- 멤버(float 빌드): `state`(0~3), `V_B`(직류 링크 전압, V), `VS`(브리지가 코일에 거는 평균 전압, V), `slope`(A/s 예상 전류 기울기), `dt`(s), `max_slope`(A/s), `th`(문턱), `P/I/D`, 오차 버퍼 `er_data[8]`, 전압 버퍼 `v_data[16]`, `sum_er`, `sum_v`(**int**), `v_old`, `hV_old`, 미사용: `I_max`, `isActive`, `t_old`, `hV_dot`, `v_sat`, `name`(이름 없는 생성자에서 미초기화).
- **state 의미** (`hbridge.cpp:501-516` 주석·코드):
  - 0: VS=0, "아래 스위치 on" (양쪽 LS → 저측 환류)
  - 1: VS=+V_B (왼쪽 다리 PWM)
  - 2: VS=−V_B (오른쪽 다리 PWM)
  - 3: VS=0, "위 스위치 on" (양쪽 HS → 고측 환류)
- `set_hb(p)` (`hbridge.cpp:372-409`): V_B, dt, P, th, max_slope 복사, **I=D=0 고정**, 버퍼 0 클리어(할당은 생성자에서), state=0, VS=0, I_max=100.
- 생성자: `HBridge()` 는 n_v=32 로 할당 후 V_B=48 등 기본값(`hbridge.cpp:411-453`); `HBridge(p)`/`HBridge(p,id)` 는 기본 멤버값(n_er=8, n_v=16)으로 할당 후 set_hb (`hbridge.cpp:455-485`). 소멸자는 delete[] (`hbridge.cpp:486-491`). 복사 생성자 없음(원시 포인터 소유 → 복사하면 이중 해제 위험).

**현재 실제로 쓰는 함수**

- `setVcmd(v_cmd)` (`hbridge.cpp:818-840`) — **평균 전압 명령 → duty/state/VS**
  ```
  duty = |v_cmd| / |V_B|
  v_cmd > 0 : state=1, VS = +|V_B|·duty, slope = +max_slope·duty
  v_cmd ≤ 0 : state=2, VS = −|V_B|·duty, slope = −max_slope·duty
  v_old = VS ; return duty
  ```
  - duty 상한 클램프 없음(호출 측 `ledc_hb_task.c:13-17` 에서 0~1 로 자름). 그래서 `VS` 는 |v_cmd| 가 V_B 보다 크면 V_B 를 넘는 값이 그대로 남는다(시뮬레이터가 이 VS 를 씀: `ledc_hb_task.c:135-138`).
  - V_B=0 이면 0으로 나누기 → inf/NaN (`hbridge.cpp:823`).
  - v_cmd = 0 이면 state=2, duty=0 (state 0 은 절대 안 나옴).
  - `v_old` 에 VS 를 넣는데, setSW_I* 에서는 v_old 가 "이전 기준 전류"라는 다른 의미 → 모드를 섞어 쓰면 의미 충돌.
- `setDuty(v)` (`hbridge.cpp:842-845`) = setVcmd 별칭.
- `setSW_I_cal(v_ref, mode)` (`hbridge.cpp:510-519`): `state = mode & 3`, VS = {0, +V_B, −V_B, 0}. 보정 모드(저항 측정 등)와 "전부 끄기"(mode 0)에서 사용 (`charge.c:139-142`, `resistance.c:134-156`).

**현재 안 쓰는 전류 히스테리시스(bang-bang) 함수들** — 모두 공통 골격:
```
err  = (측정 또는 예측 전류) − i_ref
edif = err − er_data[idx]           // 8 샘플 전 오차와의 차
sum_er += edif                      // = 최근 8개 오차 합 (망원 합)
er_data[idx] = err; idx = (idx+1)&7
cntl = P·err + I·sum_er + D·edif    // set_hb 가 I=D=0 → cntl = P·err
```
그 뒤 기준값 변화 방향 `d_ref = i_ref − v_old` 로 분기(`hbridge.cpp:543-561` 등):
| d_ref | 조건 | 결과 |
|---|---|---|
| > 0 (기준 상승) | cntl ≥ −th | state 0, VS 0, slope 0 |
| | cntl < −th | state 1, VS +V_B, slope +max_slope |
| < 0 (기준 하강) | cntl ≤ th | state 0 |
| | cntl > th | state 2, VS −V_B, slope −max_slope |
| = 0 | cntl ≤ −th | state 0, VS 0, **slope = +max_slope** (모순) |
| | cntl > th | state 0 |
| | 그 사이 | 이전 상태 유지(히스테리시스 띠) |

- 실효 전류 문턱 = th / P. 기본값 0.0125/0.9 ≈ 13.9 mA.
- 각 변형:
  - `setSW_I(v_ref)` (`hbridge.cpp:525-567`): 개루프. 예측 전류 `hV = hV_old + slope·dt`. `sum_v` 가 int 라서 float 기준값이 잘림(`hbridge.hpp:224`, `hbridge.cpp:539`).
  - `setSW_I(v_ref, v_HB)` (`hbridge.cpp:572-613`): `err = v_HB + slope·dt − v_ref` (한 스텝 앞 예측).
  - `setSW_I(v_ref, *v)` (`hbridge.cpp:686-726`): `err = *v − v_ref`.
  - `setSW_I(v_ref, *v, *dvdt)` (`hbridge.cpp:730-770`): `err = *v + (*dvdt)·dt − v_ref`.
  - `setSW_I(i_ref, i, didt, V_Ref)` (`hbridge.cpp:774-815`): 방향을 d_ref 대신 V_Ref 부호로 결정. `d_ref` 계산만 하고 안 씀(`:791`).
  - `setSW_I_v1(v_ref, v_HB, dv_ref_dt)` (`hbridge.cpp:617-682`): err/cntl 계산하지만 결과 안 씀(`:620-627`). 순수 부호 비교 bang-bang.

### 1.3 dapp 모듈 (`components/dapp/dapp.hpp`, `dapp.cpp`, `dapp_types.h`, `dappWrapper.*`)

모델: 2상 고정자(stator) 코일 + 2상 가동자(mover) 코일 + 기계 부하. 이름 dapp 는 이 이중 여자(stator/mover 둘 다 전류 공급) 구조.

#### 설정 구조체 (두 군데 중복 정의)
- `dapp.hpp:32-44, 109-125, 179-198, 267-293` 와 `dapp_types.h:16-90` 에 `mLoad_config_t / inductor_config_t / phaseCoil_config_t / dapp_config_t` 가 **각각 따로** 정의되어 있다. 필드 순서는 지금 동일(확인함). C 파일은 `dapp_types.h`, C++ 은 `dapp.hpp` 를 보므로 한쪽만 고치면 메모리 배치가 어긋난다. 같은 번역 단위에 둘 다 포함하면 재정의 오류.
- 전역 배열 선언 (`dapp_types.h:156-178`): `A_MAT[2][2], B_MAT[2], x_VEC[2]={vel,pos}, x_dot_VEC[2]={acc,vel}`, `L_S_MAT, R_S_MAT, I_S_VEC, ...`, `M_MAT, F_MAT, LPM_I_SS/MM/SM_MAT`, `cmd_VEC`. 크기는 `S_N_P = M_N_P = 2` 고정(`dapp_types.h:13-14`).

#### mLoad (기계 부하) — `dapp.hpp:47-106`, `dapp.cpp:21-90`
- 상태방정식 ẋ = A·x + B·f, x = [속도 v, 위치 p].
- `set_mLoad(p)` (`dapp.cpp:21-44`):
  ```
  A = [ −fric/mass   −k_spr/mass ]      B = [ 1/mass ]
      [  1             0         ]          [ 0      ]
  ```
  단위: mass kg, fric N·s/m, k_spr N/m. mass=0 이면 inf (보호 없음).
- 멤버 mass/fric/k_spr 은 **대입되지 않음** → 소멸자 로그가 쓰레기값 출력(`dapp.cpp:89`). `f_EXT, f_EM, dt` 포인터도 미설정.
- `set_stateVec(acc, vel, pos)` (`dapp.cpp:63-67`): x=[vel,pos], ẋ=[acc,vel].
- `get_mLoad` (`dapp.cpp:54-60`): `memcpy(p, this, sizeof(mLoad_config_t))` — 클래스 앞에 `name[12]` 가 있어 배치가 다름 → 엉뚱한 값 복사(버그).

#### inductor (코일 1개 + H브리지 1개) — `dapp.hpp:128-176`, `dapp.cpp:93-197`
- `set_inductor(p)` (`dapp.cpp:93-111`): l, r, I(포인터), VS(포인터), dt, HB_config 복사 → `HB.set_hb`. `l_inv = 1/l`, `dt_i = 1/dt`, `IS_old = NULL`. (I_dot, V, adc_chan, name 은 복사 안 함)
- `update_I(*VS)` (`dapp.cpp:180-184`): 오일러 1차 이산화 `I ← I + (VS − R·I)·(1/L)·dt`.
- `get_I_dot(*VS)` (`dapp.cpp:187-190`): `(VS − R·I)/L`.
- `v(*IS)` (`dapp.cpp:193-197`): 전류원 구동 시 `V = R·I + L·(IS − IS_old)/dt`, `IS_old = IS`. **IS_old 가 NULL 로 초기화된 채라 호출 즉시 NULL 역참조**. 또 저항항에 IS 가 아니라 I 를 씀(의도 불명).
- `get_inductor` (`dapp.cpp:113-116`): `sizeof(inductor_config_t *)`(포인터 크기 4B)만 복사 — 버그.
- 기본 생성자들은 HB 기본값 V_B=16, dt=1e-4, th=0.025, P=0.1, max_slope=0(미지정) (`dapp.cpp:120-128, 139-149`).

#### phaseCoil (다상 코일 묶음) — `dapp.hpp:200-264`, `dapp.cpp:200-344`
- `set_phaseCoil(p)` (`dapp.cpp:200-254`):
  - `n_pp = n_slots / (2·n_ph)` (정수 나눗셈; 36/4 = 9 극쌍) (`:217`)
  - `k = n_pp / r_airgap` [rad/m] — 파수(wave number). 주석 그대로 k = 2π / (2π·r/n_pp). 기본 r=0.05 → k = 180 rad/m (`:218`)
  - 코일별 `set_inductor` (`:221-225`)
  - 2상: `L = diag(l0, l1)`, `R = diag(r0, r1)` (서로 결합 없음) (`:230-235`)
  - 3상: `L[m][n] = s_coupling·√(l_m·l_n)·cos(π(m−n)/3)`, 대각은 l_m (`:236-244`). 60° 간격 가정. R 은 대각만 쓰고 비대각은 0으로 안 지움.
  - `I_VEC = ConfigCoil[0].I` (`:247`). `:249-250` 의 `i_vec_nxt` 는 지역변수에 대입만 하는 죽은 코드.
  - **I_dot_VEC, VS_VEC, I_ref_VEC, IS_VEC, IS_dot_VEC 는 설정 안 됨** → 미초기화 포인터.
- `get_phaseCoil` (`dapp.cpp:256-261`): mLoad 와 같은 `memcpy(this)` 배치 불일치 버그.
- 미사용 멤버: `wiresPerSlot, slotLength, type` (일부만 대입).

#### dapp (전체 모델) — `dapp.hpp:295-410`, `dapp.cpp:348-597`
- `init_DAPP(p)` (`dapp.cpp:348-436`):
  ```
  m_c   = c_coupling·√(l_s·l_m)           고정자-가동자 최대 상호 인덕턴스 [H]
  k     = stator.k                          [rad/m]
  k_m_c = k·m_c                             [H/m]
  D     = l_s·l_m − m_c²
  a_s   = l_m/D,  a_m = l_s/D,  b = −m_c/D
  LPM_I_SS = a_s·I₂,  LPM_I_MM = a_m·I₂
  ```
  (LPM_I = 전체 인덕턴스 행렬 [[L_s·I, M],[Mᵀ, L_m·I]] 의 역행렬 블록. M 이 m_c 배 회전행렬이라 M·Mᵀ = m_c²·I 가 성립해서 역행렬이 위처럼 닫힌 꼴이 된다. 검산 완료.)
  초기 행렬 (x=0): `M[m][n] = m_c·cos(m·π/n_ph − n·π/n_ph)`, `F[m][n] = −k_m_c·sin(...)`, `LPM_I_SM[m][n] = b·cos(...)` (`:418-430`). 2상에서 update_MAT 의 x=0 값과 일치함을 확인.
  - 0 나누기 보호 없음: c_coupling=0 → `m_c_i = inf` (`:371`), D=0 → `D_i = inf` (`:404`). C 쪽(`dappem_global.c:19-22 safe_inv`)은 보호함.
- `update_MAT()` (`dapp.cpp:561-597`), 2상 (θ = k·x, x = `mload.x_VEC[1]` 위치[m]):
  ```
  M(θ)        = m_c · [  cosθ   sinθ ]
                      [ −sinθ   cosθ ]
  F(θ) = dM/dx = k·m_c · [ −sinθ   cosθ ]
                         [ −cosθ  −sinθ ]
  LPM_I_SM(θ) = b · [  cosθ  sinθ ]
                    [ −sinθ  cosθ ]
  ```
  F 가 M 을 x 로 미분한 것임을 검산함. 3상 분기는 `get_phase3(θ)`, `get_phase3(θ+π/2)` 로 순환 행렬을 채우지만 원 코드 주석에도 "rework needed"(`dapp.cpp:503`) — 미완성.
  각도 wrap 은 `get_phase2` 내부 `fmodf` 로 처리(C 버전 `dapp_mat_update.c:7-10` 은 명시적 wrap + `_wrapped` 사용).
- 미사용 멤버(미완성 흔적): `dt, dt_i, ang_s, freq_s, ang_m, freq_m, w_s, w_m, delta_s, delta_m` (`dapp.hpp:308-330`), `cmd_vec`, `I_S_old_VEC, I_S_dot_old_VEC, I_M_old_VEC, I_M_dot_old_VEC` (`dapp.hpp:351-361`), 주석 처리된 `f_EM, solve_I, update_Ivec_dot` 등(`dapp.hpp:398-409`). 이 기능들은 C 쪽(`dapp_solve`, `dappem_global`)으로 옮겨졌다.

#### dappWrapper (C 에서 C++ 객체 쓰기) — `dappWrapper.cpp`, `dappWrapper.h`
- `doc/cpp_object_calls_in_c.md` 가 설명하는 그대로의 패턴: `void*` 핸들 + `extern "C"` 함수 + `new/delete` + `try/catch(...)`.
- 기본 설정 접근: `myDAPP_config, stator_conf, mover_conf, mLoad_conf` 를 weak 참조로 선언하고 주소가 null 인지 검사(`dappWrapper.cpp:6-25`). 실제 정의는 `dappem_global.c:404-554`.
- 주의: ESP-IDF 는 기본적으로 C++ 예외가 꺼져 있을 수 있고, STM32 에서도 `-fno-exceptions` 면 `try/catch` 는 의미가 없다(`new` 실패 시 abort/HardFault). nullptr 반환에 기대지 말 것.

`hbridgeWrapper.cpp/h` 도 같은 패턴으로 dLine/mAvg/iir/soft_/PID/HBridge 를 감싼다. `HBridge_get_state`, `HBridge_get_vs` 는 멤버를 직접 읽음(`hbridgeWrapper.cpp:365-377`).

---

## 2. 한 제어 스텝의 흐름과 파라미터 영향

### 2.1 호출 순서 (200 µs 마다, `dapp_sim_loop.c:229-246`)
보정 모드(저항/충전/DAB)가 켜져 있으면 그 step 만 하고 끝(`dapp_sim_loop.c:184-226`). 아니면:

1. `reciprocation_mode_step()` (범위 밖)
2. `LEDC_HB_task()` (`ledc_hb_task.c:63-164`)
   1. `cmd_pos += cmd_vel·dt` (`:81`)
   2. `x_sensor = x_VEC[1]`, `x_dot_sensor = x_VEC[0]` (`:83-84`) — 현재는 시뮬레이터 상태를 센서로 씀
   3. `v_cntl = PID_v(pid_vel, cmd_vel − ẋ)`, `p_cntl = PID_v(pid_pos, cmd_pos − x)` (`:85-88`) → **PID::v**
   4. `am = √(1+v_cntl²)`, `v_ang = atan(v_cntl)` (`:89-90`)
   5. `phase_cntl = 0.5·k·p_cntl + v_ang + PHASE`, `Phase_ = k·x + phase_cntl` (`:92-94`)
   6. `ang_s = wrap(k_tics·δ_s − (1−γ)·Phase_ + ang_offset)`, `ang_m = wrap(k_tics·δ_m + γ·Phase_ + ang_offset)` (`:95-96`) → **wrap_angle_0_2pi**
   7. `amp_s = soft_rise(i_amp_s)·am`, `amp_m = ...` (`:99-100`) → **soft_::rise**
   8. `I_S_ref = amp_s·[cos ang_s, sin ang_s]`, `İ_S_ref = w_s·[−I_S_ref[1], I_S_ref[0]]` (가동자도 동일) (`:107-117`) → **get_phase2_wrapped**
   9. `compute_voltage_cmd` (`:35-61`) — 피드포워드 전압:
      `V_S = R_s·I_S + ẋ·F·I_M + L_s·İ_S + M·İ_M`
      `V_M = R_m·I_M + ẋ·Fᵀ·I_S + L_m·İ_M + Mᵀ·İ_S`
      (= R·I + d(L·I)/dt, 여기서 d(M·I_M)/dt = M·İ_M + (dM/dx)·ẋ·I_M). M, F 는 직전 스텝의 `dapp_mat_update` 결과.
   10. `HBridge_setVcmd` ×4 → duty, state, VS (`:121-138`) → **HBridge::setVcmd**
   11. `state_to_pwm` 으로 (state, duty) → (duty_L, duty_R) 13비트 (`:9-28, 140-154`)
   12. `set_hb_mw_pwm_all(pwm_duty[8])` (`:156`) → `ledc_fastpath_apply8` (`ledc_pwm/ledc_fastpath.c:38-56`)
   13. 텔레메트리: `HB_state = sb | sa<<2 | mb<<4 | ma<<6` (`:158`)
3. `dapp_solve_rk1()` — 시뮬레이터(범위 밖). `VS_S_VEC/VS_M_VEC`(HBridge 의 VS)를 입력으로 쓰고 `dapp_mat_update()`(phase 사용), `wrap_angle_pm_pi`, `sinf` 호출(`dapp_solve.c:65-67`).
4. decimation(솎아내기) 주기마다 리졸버 태스크 → `iir_avg`, `mAvg_avg`, `get_phase2` (`resolver_task.c:40-61`).

※ 코드상으로는 duty 가 **매 200 µs 스텝마다** 계산·기록된다(`dapp_sim_loop.c:231`). 이식 전제인 "duty 갱신 1 ms" 와 다르니 어느 쪽이 맞는지 확인 필요. 또 PWM 주기(4 kHz = 250 µs)보다 갱신(200 µs)이 빨라 일부 갱신은 PWM 에 반영되지 않고 덮인다.

### 2.2 dap_set 파라미터 → 영향 (`cmd_dapp/cmd_dapp_item.c:108-148`)
| 파라미터 | set 함수 | 이 범위 안에서 닿는 곳 | 실제 효과 |
|---|---|---|---|
| `P_pos, I_pos, P_vel, I_vel` | `set_PID_controller` | `PID::set_PID` (재할당·누수) | 위치/속도 보정 → 위상(Phase_)·진폭 배수(am) |
| `gamma_` | 없음(값만 바뀜) | — | Phase_ 를 고정자 −(1−γ), 가동자 +γ 로 나눔 (`ledc_hb_task.c:95-96`) |
| `PHASE` | 없음 (min=max=0) | — | 위상 오프셋 |
| `V_Bat` | `set_params` | `HBridge::V_B` | **duty = |V|/V_B 의 분모. 핵심** |
| `l_stator, l_mover` | `set_params` | inductor l, phaseCoil L_MAT, dapp l_s/l_m/D/a_s/a_m/b, `HB_max_slope = 0.5·V_Bat/l` (`dappem_global.c:687-688`) | 피드포워드 L·İ 항, 모델 |
| `r_stator, r_mover` | `set_params` | inductor r, R_MAT | 피드포워드 R·I 항 |
| `c_coupling` | `set_params` | dapp m_c, M, F, LPM_I_SM | 결합 항, 힘 크기 |
| `R_airgap` | `set_params` | phaseCoil `k = n_pp/r_airgap` | 기계각 θ=k·x, F 크기 |
| `s_coupling` | `set_params` | phaseCoil 3상 L_MAT 에만 | **2상에서는 효과 없음** |
| `HB_th_s/m, HB_P_s/m` | `set_params` | `HBridge::th, P` | **현재 경로(setVcmd)에서 효과 없음** |
| `dt` | `set_params` | HBridge dt(setSW_I 전용), inductor dt, δ_s=w_s·dt | 위상 증가량 |
| `freq_s, freq_m` | `set_cmds` | — | w_s, δ_s → 기준 전류 회전 속도 |
| `i_amp_s, i_amp_m` | `set_params` | soft_::rise 입력 | 기준 전류 진폭 |
| `mass, fric, sprn` | `set_params` | mLoad A/B (C 쪽 `dappem_global.c:782-787` 이 실제 사용) | 시뮬레이터 |
| `i_max_s/m` | `set_params` | (HBridge::I_max 는 100 고정, 미사용) | 이 범위 안에선 없음 |

`set_params` (`dappem_global.c:954-960`) 는 모델 재계산 + `dapp_init`(C++ 객체 재초기화) + PID 재생성 + HBridge `set_hb` 를 모두 한다. 콘솔 태스크에서 호출되며, 제어 루프가 같은 전역 행렬을 읽는 중에 덮어쓸 수 있다(뮤텍스 보호 여부는 범위 밖이라 확인 못 함).

---

## 3. 수치·실시간 관련 주의점

### 3.1 float / double
- 기본 빌드는 float. `_DOUBLE_` 를 켜면 **컴파일/링크가 깨진다**:
  - `soft_::gain_tbl` 은 `float*` 인데 `new double[]` 대입 (`hbridge.hpp:105` vs `hbridge.cpp:303`) → 컴파일 오류.
  - `_DOUBLE_` 에서는 `PID(double,...)` 만 정의되고(`hbridge.cpp:253-268`) 래퍼는 `PID(float,...)` 를 부름(`hbridgeWrapper.cpp:226,237`) → 링크 오류(또는 모호성).
  → `_DOUBLE_` 경로는 관리되지 않는 것으로 보고 끄고 쓸 것.
- 숨은 double 승격(리터럴 `1.`, `0.0`, `1.0/`):
  - 매 스텝: `iir::avg` 의 `(1.- alpha)`, `(1.- beta)` (`hbridge.cpp:173-174`) — 리졸버 경로.
  - 초기화 때만: `1./l`, `1./dt` (`dapp.cpp:105-106`), `sqrt/cos/sin` double 판 (`dapp.cpp:239, 370, 423-425`), `erf` (`hbridge.cpp:310`), `1.0/p->mass` (`dapp.cpp:39`).
  - STM32H755 의 M7 은 배정밀 FPU(FPv5-D16)가 있어 하드웨어로 처리되지만, **빌드 옵션이 `-mfpu=fpv5-sp-d16` 이면 double 이 소프트웨어 에뮬레이션(수백 사이클)** 으로 떨어진다. `-mfpu=fpv5-d16 -mfloat-abi=hard` 확인과 `-Wdouble-promotion` 켜기를 권장.
- 누적 오차: `mAvg::sum/sum2`, `PID::sum` 은 float 에 더하고 빼기를 무한 반복 → 장시간 드리프트. 주기적 재합산 또는 double 누산 권장.
- **각도 정밀도**: `(float)k_tics * delta_s` (`ledc_hb_task.c:95-96`). k_tics 가 2^24(=16,777,216, 200 µs 기준 약 56분)를 넘으면 float 로 정확히 못 나타내고, 곱한 각도(예: δ_s = 2π·50·200e-6 = 0.0628 rad → 56분 뒤 약 1e6 rad)의 float 간격이 0.06 rad 수준이 되어 한 스텝 증가량과 비슷해진다. `int k_tics` 는 약 4.97일 뒤 오버플로(정의되지 않은 동작). `doc/Angle_Wrap_Optimization.md` 는 "bounded"라고 하지만, wrap 은 곱셈 **뒤에** 적용되므로 이 문제는 해결되지 않는다. → 위상 누산기 `ang += δ; if (ang ≥ 2π) ang −= 2π` 또는 32비트 정수 위상(2^32 = 2π)으로 바꿔야 한다.
- 같은 이유로 `k·x_VEC[1]` (θ = 180·x) 도 x 가 계속 커지는 회전형 구동이면 정밀도 저하.

### 3.2 LUT 경계·안전성
- `get_phase2_wrapped` 에 음수 각도가 −a_inc 보다 작게 들어오면 `idx` 가 음수 → **배열 범위 밖 읽기** (`phase.c:582-589`). `_wrapped` 함수는 입력이 [0,2π) 라는 약속에만 기댐.
- `wrap_angle_0_2pi` 결과가 반올림으로 정확히 2π 가 될 수 있으나 `idx>=512 → 0` 처리(`phase.c:586`)로 안전(frac≈0).
- NaN 입력: ARM 의 float→int 변환은 NaN→0 이라 범위 밖 접근은 없고 출력이 NaN 이 된다. +inf 는 INT_MAX→idx=0, −inf 는 INT_MIN → 음수 idx → 범위 밖 읽기. `get_phase2`(wrap 포함)를 거치면 fmodf(inf)=NaN 이라 안전.
- 매 호출 `angle / a_inc` 나눗셈(약 14 사이클). 역수 상수 곱으로 바꾸면 1 사이클.

### 3.3 런타임 메모리 할당
| 위치 | 언제 | 문제 |
|---|---|---|
| `PID::set_PID` `new` (`hbridge.cpp:201-203`) | 생성 + **dap_set P_pos/P_vel/I_*, set_params, dap_load 때마다** | 이전 배열 delete 없음 → 누수, `idx` 미리셋, 제어 루프가 읽는 중 포인터 교체(경쟁) |
| `soft_::init_soft_` `new` (`hbridge.cpp:303-305`) | 생성 + `soft_init` 재호출(재초기화) | 누수 |
| `HBridge` 생성자 `new` ×2 (`hbridge.cpp:432-437, 460-464, 477-481`) | 생성 시 | `dapp` 객체 하나가 내부 inductor 4개 → HBridge 4개 → 8블록 할당. `init_dappem` 마다 dapp 를 delete/new (`dappem_global.c:1026-1029`) → 힙 단편화 |
| `dLine`, `mAvg` 생성자 `new` | 생성 시 | 정상(소멸자 delete) |

→ ISR/200 µs 태스크 안에서 `new` 가 불리는 경로는 없다(모두 콘솔/초기화 경로). 다만 콘솔에서 파라미터를 바꿀 때 제어 루프와 동시에 객체 내부를 바꾸는 경쟁이 있다. STM32 에서는 정적 배열로 바꾸거나, 파라미터 변경을 "다음 스텝 시작 시 적용" 방식(이중 버퍼)으로 바꾸는 것을 권장.

### 3.4 호출당 비용 추정 (Cortex-M7 400 MHz, 캐시 켬, **추정**)
| 함수 | 대략 사이클 | µs |
|---|---|---|
| `get_phase2_wrapped` | 30~40 (나눗셈 1, 곱 4, 표 4회 읽기) | ~0.1 |
| `wrap_angle_0_2pi` (newlib `fmodf`) | 50~수백 (소프트웨어 반복, 입력 크기에 따라) | ≤ ~1 |
| `HBridge::setVcmd` | 25~35 (나눗셈 1) | <0.1 |
| `PID::v` | 30~50 (정수 % 2회, 곱 3) | ~0.1 |
| `soft_::rise` | <10 | — |
| `iir::avg` (double 승격) | 20~40 (DP FPU) | ~0.1 |
| `dapp::update_MAT` (get_phase2 포함) | 100~400 | ≤ 1 |
| `LEDC_HB_task` 전체 (atanf·sqrtf·fmodf 포함, PWM 쓰기 제외) | 1,000 내외 | ~2~3 |
ESP32-S3 실측(`doc/Angle_Wrap_Optimization.md:10-24`)은 hb_task 평균 32~37 µs 였는데 대부분 LEDC 레지스터 쓰기·임계구역·로그 영향으로 보인다(추정). 200 µs 예산에서 이 수학 코어는 문제가 되지 않는다. 표를 DTCM 에 두거나 D-캐시를 켜면 시간 편차가 줄어든다.

### 3.5 실시간에 부적합한 것
- `ESP_LOGI/ESP_LOGD` 가 생성자·`set_hb`·`set_inductor`·`set_phaseCoil`·`init_DAPP`·`soft_::reset`(`hbridge.cpp:346`) 안에 있음. 특히 **`soft_::reset` 은 로그를 찍는데** `dappem_reset` 등에서 호출됨. STM32 에서 로그 shim 이 UART 블로킹이면 제어 루프 안에서 호출되지 않는지 확인 필요.
- `printf` (`phase.c:648-667` 시험 함수) — 실시간 경로에서 쓰지 말 것.
- `strcpy(name, id)` — name[12] 넘침 가능(현재 id 는 모두 11자 이하).

---

## 4. 코드 속 하드웨어 가정

### 4.1 duty/state 가 다리 신호로 바뀌는 방식
- HBridge 는 "논리 상태"(state 0~3, duty, VS)만 만들고, 핀은 건드리지 않는다. `hb_config_t` 에 `gpio_l, gpio_r` 가 있지만(`hbridge_types.h:38-39`) **HBridge 코드는 이를 전혀 읽지 않는다**(grep 확인; 값은 `dappem_global.c:440-441` 등에서 채우기만 함). `state` 주석 "used by gpio_bundle to set gpio"(`hbridge.hpp:212`)는 옛날 GPIO 직접 토글 방식의 흔적이며, 그 경로(`dap_gpio.c:26-48` dedicated GPIO bundle)는 호출되지 않는다.
- 실제 변환은 `ledc_hb_task.c:9-28` `state_to_pwm`:
  - duty 를 0~1 로 자르고 `duty_pwm = (uint32_t)(duty·8191)` (`DAPPEM_PWM_MAX_DUTY = 8191U`, `dappem_global.h:22`; 13비트 LEDC 에서 최대 8191/8192 → 100% 불가)
  - state 1 → 왼쪽 다리 = duty_pwm, 오른쪽 = 0
  - state 2 → 오른쪽 = duty_pwm, 왼쪽 = 0
  - state 0, 3 → 둘 다 0
- 즉 **단극(unipolar) 한쪽 다리 PWM 방식**: 코일 평균 전압 V_L − V_R = ±duty·V_B. 다리 하나당 신호 1개이므로 옛 게이트 드라이버가 입력 1개로 HS/LS 를 상보(complementary)로 만들고 데드타임도 내부에서 넣었다고 추정된다(하드웨어 문서로는 확인 못 함). "duty 0" = 그 다리 LS 상시 on(저측 환류)라는 가정.
- PWM: LEDC 4 kHz, 13비트, `hpoint = 0` (가장자리 정렬, edge-aligned) (`ledc_pwm_main.c:115, 140, 168...`). 새 보드는 중앙 정렬(center-aligned)이므로 평균 전압은 같지만 전류 샘플링 시점 가정이 달라진다.

### 4.2 출력 → 고정자/가동자 A/B 매핑
`ledc_hb_task.c:140-154` + `ledc_pwm_main.c:91-109, 164-236` + `dap_gpio.h:28-38`:
| pwm_duty[i] | HBridge | 다리 | LEDC 채널 | ESP GPIO | output_invert |
|---|---|---|---|---|---|
| 0 | hb_stator[1] (SB) | L | CH0 | 8 (STATOR_B_PWML) | 0 |
| 1 | hb_stator[1] (SB) | R | CH1 | 9 (STATOR_B_PWMR) | 0 |
| 2 | hb_stator[0] (SA) | L | CH2 | 1 (STATOR_A_PWML) | **1** |
| 3 | hb_stator[0] (SA) | R | CH3 | 2 (STATOR_A_PWMR) | **1** |
| 4 | hb_mover[1] (MB) | L | CH4 | 12 (MOVER_B_PWML) | 0 |
| 5 | hb_mover[1] (MB) | R | CH5 | 13 (MOVER_B_PWMR) | 0 |
| 6 | hb_mover[0] (MA) | L | CH6 | 10 (MOVER_A_PWML) | **1** |
| 7 | hb_mover[0] (MA) | R | CH7 | 11 (MOVER_A_PWMR) | **1** |
- 인덱스 규칙: 코일 배열 [0]=A상, [1]=B상 (`dappem_global.c:415-521` 의 gpio_l/gpio_r 값으로 확인). 수학상 A=cos, B=sin 성분(`ledc_hb_task.c:108-109`).
- **A상 4채널 반전의 의미**(추정): 드라이버가 비반전이라면, A상은 duty 0 일 때 출력 High(HS on)이고 양쪽 다리 모두 HS on = 고측 환류(state 3 과 같음). state 1 에서 왼쪽 다리가 duty 비율만큼 Low 가 되므로 실제 코일 전압 부호가 **반대**가 된다. 즉 "A상 코일 극성(또는 전류 센서 극성) 보정"을 PWM 반전으로 한 것으로 보인다. 드라이버 입력이 액티브 Low 였을 가능성도 있음. 새 회로도로 반드시 확인할 것.
- `LEDC_INITIAL_DUTY = 20·8 = 160` 이 CH0/CH1(고정자 B 양쪽 다리)에 초기값으로 들어감(`ledc_pwm_main.c:112-113, 165, 174`) — 양쪽 같은 값이라 평균 전압은 0이지만 스위칭은 함.

### 4.3 Enable 핀·GPIO
- `STATOR_B_ENL = GPIO_NUM_21` (`dap_gpio.h:14`, `ledc_pwm.h:10` 에 중복 정의). `config_dap_gpio_enable()` 이 High 로 설정하지만(`dap_gpio.c:50-66`), 이 함수와 `config_dap_gpio_driver()` 를 **부르는 곳이 저장소에 없다**(grep 확인). 즉 현재 빌드는 이 핀을 구동하지 않는다. 보드에서 풀업/점퍼로 처리했거나 안 쓰는 핀으로 추정. 이름상 "고정자 B 왼쪽 enable"이지만 1개뿐이라 의미 불분명.
- 이 범위의 수학 코드는 GPIO 를 직접 쓰지 않는다. 다만 헤더 의존성은 남아 있다: `hbridge.hpp:12-18` 이 `esp_log.h`, `driver/gpio.h`, `driver/dedic_gpio.h`, `dap_gpio.h` 포함; `hbridge_types.h:5` 가 `gpio_num_t` 때문에 `dap_gpio.h` 포함; `hbridge.cpp:7` 이 쓰지 않는 `adc_dma_main.h` 포함; `dapp.cpp:5` `esp_log.h`.
- ADC 채널 번호 `adc_chan` 3,4,5,6 (`dappem_global.c:432,452,...`) 은 HBridge/inductor 가 저장만 하고 안 씀.

---

## 5. 버그·의심 코드 목록

| # | 위치 | 내용 | 심각도 |
|---|---|---|---|
| 1 | `dapp.cpp:115` | `memcpy(p, this, sizeof(inductor_config_t *))` — 포인터 크기(4B)만 복사, 그리고 클래스 배치와 구조체 배치가 다름 | 중 (호출 0건) |
| 2 | `dapp.cpp:58`, `dapp.cpp:258` | `memcpy(p, this, sizeof(..._config_t))` — 클래스 앞 `name[12]` 등으로 배치 불일치 → 엉뚱한 값 | 중 (`get_mLoad/get_phaseCoil` 호출 0건, 래퍼만 존재) |
| 3 | `dapp.cpp:107, 194-195` | `IS_old = NULL` 후 `inductor::v()` 가 `*IS_old` 역참조 → 즉시 크래시. `I_old` 는 아예 미설정 | 중 (호출 0건) |
| 4 | `dapp.cpp:200-254`, `:384,386,392,394` | phaseCoil 의 `I_dot_VEC, VS_VEC` 미설정 → dapp 가 쓰레기 포인터를 복사 | 중 |
| 5 | `dapp.cpp:249-250` | `i_vec_nxt` 지역 변수 대입 — 아무 효과 없음(죽은 코드) | 하 |
| 6 | `dapp.cpp:423-425` | 행렬 인덱스 `n + stator.n_ph*m` — 열 수는 mover.n_ph 여야 함. 상 수가 다르면 틀림 | 하 (지금은 2=2) |
| 7 | `dapp.cpp:410-414`, `:229-244`, `:585-595`, `dapp_types.h:13-14` | 3상(`_ThreePhase_`) 경로가 9원소를 쓰는데 전역 배열은 2×2 고정 → **배열 넘침**. LPM_I_SS/MM 은 4원소만 초기화. R_MAT 비대각 미초기화 | 상 (3상 켤 때) |
| 8 | `dapp.cpp:39, 105-106, 371, 376, 404` | 0 나누기 보호 없음(mass, l, dt, m_c, k_m_c, D) | 중 |
| 9 | `dapp.cpp:89`, `dapp.hpp:52-62` | mLoad 멤버 mass/fric/k_spr/f_EXT/f_EM/dt 미초기화, 소멸자에서 읽음 | 하 |
| 10 | `dapp.cpp:71`, `:307`, `:464` | 기본 생성자가 미초기화 포인터를 로그로 찍음 | 하 |
| 11 | `dapp.cpp:366-368` | 문자열 리터럴을 `char*` 로 전달 (ISO C++ 위반, `-Wwrite-strings` 경고) | 하 |
| 12 | `dapp.hpp:32-44 등` vs `dapp_types.h:16-90` | 같은 구조체 이중 정의 — 한쪽만 고치면 C/C++ 사이 배치 불일치 | 중 (유지보수) |
| 13 | `dapp.hpp:10-13`, `hbridge.hpp:5-7` | 클래스 선언과 ESP 헤더 include 를 `extern "C"` 블록 안에 둠 — 동작은 하지만 비정상적 | 하 |
| 14 | `hbridge.cpp:39-62` | dLine 생성자가 `nDelay` 무시 → 지연 항상 1 | 하 (미사용) |
| 15 | `hbridge.cpp:201-203` | `PID::set_PID` 가 매번 `new`, 이전 배열 누수, `idx` 미리셋 | **상** (dap_set 마다) |
| 16 | `hbridge.cpp:303-305` | `soft_::init_soft_` 재호출 누수 | 중 |
| 17 | `hbridge.hpp:105` vs `hbridge.cpp:303` | `_DOUBLE_` 시 float* ← new double[] 컴파일 오류 | 하 (옵션) |
| 18 | `hbridge.hpp:177-181` vs `hbridge.cpp:253-286` | 선언된 PID 생성자 중 한쪽만 정의 → `_DOUBLE_` 시 래퍼 링크 오류 | 하 (옵션) |
| 19 | `hbridge.hpp:224`, `hbridge.cpp:539` | `int sum_v` 에 float 누적 → 잘림 | 하 (미사용) |
| 20 | `hbridge.cpp:559, 605, 718, 762` | d_ref==0 & cntl ≤ −th 에서 `slope = max_slope` 인데 `VS = 0, state = 0` — 모순 | 하 (미사용) |
| 21 | `hbridge.cpp:794` | `else if (cntl < th)` — 앞 조건 때문에 항상 참; `:800` 음수 쪽 조건 `cntl<=-th` 는 양수 쪽과 비대칭(의도상 `cntl<=th` 로 보임) | 하 (미사용) |
| 22 | `hbridge.cpp:620-627` | setSW_I_v1: err/cntl 계산 후 안 씀. `:635-641` v_HB>0 이고 v_ref==0 이면 상태 갱신 없음 → 이전 +V_B 유지 가능 | 하 (미사용) |
| 23 | `hbridge.cpp:791` | d_ref 계산 후 미사용 | 하 |
| 24 | `hbridge.cpp:818-840` | setVcmd: duty 상한 없음, V_B=0 → inf, VS 가 V_B 초과 가능, v_old 의미 혼용 | 중 |
| 25 | `hbridge.cpp:346` | `soft_::reset` 안에서 ESP_LOGI — 실시간 경로에서 불리면 지연 | 중 |
| 26 | `hbridge.cpp:7` | 쓰지 않는 `adc_dma_main.h` 포함 (불필요한 의존) | 하 |
| 27 | `hbridge.hpp:215, 219-221, 242, 245, 261`; `dapp.hpp:156, 205-210, 308-330, 351-361, 370` | 미사용 멤버/미정의 선언(`set_VS()`) — 미완성 기능 흔적(전류 한도 I_max, 활성 플래그 isActive, 포화 v_sat, 모델 내부 위상 상태, 명령 벡터 등) | 정보 |
| 28 | `phase.c:582-589` | `_wrapped` 함수에 음수 입력 시 배열 범위 밖 읽기 | 중 |
| 29 | `phase.c:626` | `get_phase2_` 비정적인데 헤더 선언 없음, 호출 0건 | 하 |
| 30 | `phase.c:4, 19, 22` | `phase.h` 3회 include (무해) | 정보 |
| 31 | `phase/lut_512.c` | 빌드·참조 없는 고아 파일 | 정보 |
| 32 | `ledc_hb_task.c:95-97` (범위 밖, phase 사용처) | `(float)k_tics·δ` 정밀도 손실 / int 오버플로 | **상** (장시간 구동) |
| 33 | `dappWrapper.cpp:30-35 등` | `try/catch(...)` 는 `-fno-exceptions` 환경에서 무의미 | 하 |

---

## 6. 분리된 HS/LS 게이트 + 데드타임으로 이식할 때 할 일

새 조건: 다리 8개 × (HS, LS) = 16 신호, HRTIM + TIM1/TIM8, 4 kHz 중앙 정렬, 하드웨어 데드타임.

### 6.1 바꾸지 않아도 되는 것
- `phase`, `PID`, `soft_`, `iir`, `mAvg`, `dapp`(초기화용), `HBridge::setVcmd` 의 **수학 자체는 하드웨어와 무관**하다. HBridge 는 계속 "논리 출력(state, duty, VS)"만 내게 두는 것이 좋다.

### 6.2 새로 만들어야 하는 층: `state_to_pwm` + `set_hb_mw_pwm_all` 대체
지금의 `ledc_hb_task.c:9-28, 140-156` 자리를 "HBridge 논리 상태 → 16 게이트" 어댑터로 바꾼다. 상보(complementary) 출력 쌍(TIMx CHn/CHnN, HRTIM TA1/TA2 등)을 쓰면 데드타임은 하드웨어가 넣는다.
| state | 왼쪽 다리 | 오른쪽 다리 | 비고 |
|---|---|---|---|
| 1 (+) | HS duty d, LS 1−d (상보) | HS 0%, LS 100% | 옛 방식 그대로 |
| 2 (−) | HS 0%, LS 100% | HS duty d, LS 1−d | |
| 0 | LS 100% / LS 100% | | 저측 환류 |
| 3 | HS 100% / HS 100% | | 고측 환류 (부트스트랩 드라이버면 오래 유지 불가) |
| **새로 필요: OFF** | HS·LS 모두 off (Hi-Z) | 동일 | 옛 코드에는 이 상태가 없다. 고장·정지·초기화 시 필요. MOE/OSSI, HRTIM 출력 disable, BKIN(브레이크 입력)으로 구현 |
- 중앙 정렬에서 CCR = d·ARR (ARR = f_timer / (2·4000)). 0% 와 100% 를 정확히 낼 수 있는지(데드타임이 끼어 0%/100% 에서도 짧은 펄스가 나오지 않는지) 타이머별로 확인.

### 6.3 A상 극성
- 옛 LEDC 의 A상 4채널 반전(§4.2)을 새 보드에서 어떻게 할지 결정해야 한다. 선택지:
  (a) 새 회로도가 A상 코일 방향을 그대로 두었다면 A상 HBridge 출력의 L/R 을 바꾸거나 `v_cmd` 부호를 뒤집는다(소프트웨어 한 곳),
  (b) 타이머 극성 비트(CCxP/CCxNP, HRTIM POL)로 반전 — 단 HS/LS 를 함께 반전하면 "duty 0 = HS 상시 on" 이 되므로 부트스트랩·안전 측면에서 권장하지 않음.
  전류 센서 부호(`adc_gain_stator` 등)와 함께 시험(저항 보정 모드 `setSW_I_cal` 로 한 상씩 +V 인가 → 전류 부호 확인)으로 맞출 것.

### 6.4 duty 한계와 데드타임 영향
- 최소 펄스 폭 ≥ 데드타임 + 드라이버 최소 펄스; 최대 duty < 100% (부트스트랩 커패시터 재충전용, 보통 95~98%). 옛 코드는 0~8191/8192 를 그대로 허용(`ledc_hb_task.c:13-19`). `setVcmd` 또는 어댑터에 `d_min/d_max` 클램프 추가.
- 데드타임 전압 오차(추정): ΔV ≈ V_B · t_dead / T_pwm · sign(i). 48 V, 0.5 µs, 250 µs → 약 0.1 V/다리. 단극 방식에서는 PWM 하는 다리 하나에만 생김. 피드포워드(R·I ≈ 11 V 수준)에 비해 작지만, 저속·저전류에서 필요하면 `v_cmd += sign(I)·V_B·t_dead/T` 보정을 `setVcmd` 앞에 둔다.
- `HBridge::VS = ±duty·V_B` 는 데드타임을 모르는 이상값이다. 시뮬레이터·텔레메트리에 쓸 때 참고.

### 6.5 동기화와 갱신 시점
- 한 코일의 두 다리는 **같은 타이머(같은 카운터)** 에 두어야 두 다리 반송파 위상이 어긋나지 않는다. HRTIM 마스터와 TIM1/TIM8 은 트리거로 동기 시작(같은 주기·위상) 필요.
- 16 출력 CCR 은 프리로드(preload) 레지스터에 쓰고 업데이트 이벤트(카운터 골/산)에서 한꺼번에 반영. 옛 `ledc_fastpath_apply8` 는 채널별 순차 갱신이었다(`ledc_fastpath.c:46-53`).
- 제어 주기 200 µs 와 PWM 250 µs(중앙 정렬 업데이트는 125 µs 마다 가능) 관계를 정하고, duty 계산을 PWM 업데이트에 맞춰 솎아내거나(예: 1 ms 갱신) 타이머 인터럽트에 묶는다. 현재 코드는 200 µs 마다 씀(§2.1).
- 전류 ADC 는 중앙 정렬 PWM 의 카운터 꼭대기/바닥(평균 전류 지점)에서 트리거 — 옛 가장자리 정렬과 다르므로 측정 지연 가정(`setSW_I` 의 `slope·dt` 예측 같은 것)을 다시 볼 것.

### 6.6 Enable/보호
- `STATOR_B_ENL` 은 옛 빌드에서 구동되지 않았다(§4.3). 새 보드의 게이트 드라이버 enable/fault 핀과 타이머 브레이크 입력(BKIN/BKIN2, HRTIM FLT)을 새로 설계해야 한다. `HBridge::I_max`, `isActive` 멤버가 이 용도로 남아 있으나 미구현.

### 6.7 코드 정리(이식 시 같이 할 것)
1. ESP 헤더 의존 제거: `hbridge.hpp:12-18`, `hbridge_types.h:5`(gpio_num_t → `uint16_t` 또는 필드 삭제), `hbridge.cpp:7`, `dapp.cpp:5`. 로그는 비블로킹 매크로로.
2. `PID::set_PID`, `soft_::init_soft_` 누수 수정(기존 배열 재사용 또는 정적 버퍼), `idx` 리셋.
3. 파라미터 변경은 제어 루프 밖에서 준비 → 스텝 경계에서 교체(이중 버퍼/플래그).
4. 위상 누산기로 교체(§3.1), `get_phase2_wrapped` 앞에 범위 보장 또는 `idx` 클램프.
5. `-mfpu=fpv5-d16`, `-Wdouble-promotion` 확인. `1.` 리터럴 → `1.0f`.
6. `lut_512.c` 빌드 제외. `dLine`/`setSW_I*` 는 쓸 계획 없으면 제외, 쓸 계획이면 §5 의 14, 19~23 수정 후 사용.
7. `HB_th_*`, `HB_P_*` 가 실제로 쓰이지 않는다는 점을 콘솔 사용자에게 알리거나 제거.

---

## 확인하지 못한 것
- 옛 보드 회로도(게이트 드라이버 종류, A상 반전의 실제 이유, ENL 핀 연결) — 코드만으로는 추정.
- STM32 프로젝트 쪽 빌드 옵션(FPU, 예외, 로그 shim) — 이 저장소에 없음.
- `set_params` 호출이 제어 루프와 뮤텍스로 보호되는지(`cmd_dapp.c` 범위 밖, 깊게 보지 않음).
- 사이클 수는 모두 추정치(실측 아님).
