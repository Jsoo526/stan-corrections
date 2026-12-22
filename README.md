# Iridium STAN 기준국 보정정보

[기준국 현황](https://jsoo526.github.io/stan-corrections/)에서 위성별 보정값을 확인할 수 있습니다. 프로그램에서는 [최신 JSON](https://raw.githubusercontent.com/Jsoo526/stan-corrections/data/latest.json)을 읽으세요. 파일에 마지막 계산 결과가 남아 있어도 유효 시간이 지났으면 사용을 중단해야 합니다.

## 1분마다 수집하기

Python 3.10 이상에서 [fetch_stan.py](./fetch_stan.py)를 실행합니다. 별도 패키지나 GitHub 계정은 필요 없습니다.

```sh
python fetch_stan.py
python fetch_stan.py --watch > stan.jsonl
python fetch_stan.py --tle iridium_supgp.tle
```

첫 명령은 유효한 패킷 한 건을 출력합니다. 두 번째 명령은 60초마다 확인해 새 패킷만 한 줄씩 기록합니다. 세 번째 명령은 로컬 SupGP 파일의 SHA-256 해시까지 대조합니다. 시계는 UTC에 맞춰 두세요. 직접 요청할 때는 URL 끝에 `?t=<현재 Unix 시각>`을 붙여 캐시의 영향을 줄이고, 응답의 생성 시각과 만료 시각을 확인하세요.

## 패킷 구조

UTF-8 JSON 형식이며 시각은 UTC로 표기합니다. [JSON Schema](./schema.json)에서 각 필드의 자료형과 필수 항목을 확인할 수 있습니다.

| 항목 | 내용 |
|---|---|
| `header` | STAN-5 버전, 상태, 일련번호, 관측 구간, 계산 기준 시각, 생성 시각, 만료 시각, 갱신 주기와 보정 대상 위성 수 |
| `station` | 기준국 ID, 수신기와 채널, 기준 시계 잠금 상태, 중심 주파수, 샘플링 주파수, WGS84 위도와 경도(°), 타원체고(m), ECEF 좌표 X, Y, Z(m) |
| `orbit` | 기준국이 사용한 SupGP 출처, 수신 시각, 파일 해시, 카탈로그 번호, 전파 모델과 좌표계 |
| `model` | 공통 시간 이동량, 추정 표준편차, 5변수의 순서와 단위 |
| `quality` | 추정에 사용한 관측 수, 마지막 관측 시각, 적합 소요 시간과 선별 기준 |
| `satellites[]` | NORAD 번호, TLE 기준 시각(YYDDD.dddddddd), 위성별 계수 4개, 관측 수와 마지막 관측 시각 |

기준국은 매분 정각(`cutoff_utc`) 직전 7,200초 동안 관측한 TL 도플러를 사용합니다. 관측 후 2초가 지난 자료만 포함합니다. `sequence`는 Unix 기준 시각을 분 단위로 나타낸 값입니다. `generated_utc`는 계산이 끝난 시각이며, GitHub 게시와 인터넷 전송에 시간이 더 걸릴 수 있습니다.

## 수신기에서 적용하기

1. `READY` 상태인 패킷 중 관측 시각까지 실제로 받은 가장 최근 패킷을 고릅니다. `generated_utc ≤ 수신 시각 ≤ 관측 시각 < valid_until_utc`를 확인합니다. 만료 시각은 계산 기준 시각으로부터 120초 뒤입니다. 이 값은 오래된 자료를 걸러내기 위한 운영 기준이며 예측 정확도를 보장하지 않습니다.
2. `orbit.sha256`과 수신기가 사용하는 SupGP 원본 파일의 SHA-256이 일치해야 합니다. [CelesTrak SupGP](https://celestrak.org/NORAD/elements/supplemental/)의 최신 파일은 기준국 파일과 다를 수 있습니다. 원본 바이트를 그대로 보관하고 해시가 다르면 적용을 보류하세요.
3. 공통 시간 이동량 `phase_s`에 같은 NORAD 번호의 `A_sin_m`, `A_cos_m`, `C_sin_m`, `C_cos_m`을 결합합니다. 위성 N기의 독립 계수는 1+4N개입니다. 목록에 없는 같은 카탈로그의 위성에는 공통항만 적용합니다. 기준국 수신기의 주파수 편차나 시계 오차는 전송하지 않습니다.

SGP4로 구한 공칭 ECEF 위치와 속도를 각각 r, v로 둡니다. u는 승교점부터 잰 위도 인수입니다. 지구 자전 벡터를 Ω로 두면 R은 r 방향, C는 r × (v + Ω × r) 방향의 단위벡터이며 A = C × R입니다.

```text
a(u) = A_sin_m sin(u) + A_cos_m cos(u)
c(u) = C_sin_m sin(u) + C_cos_m cos(u)
Δr   = v phase_s + A a(u) + C c(u)
r'   = r + Δr
v'   = v + d(Δr)/dt
```

속도 보정에는 궤도 위상과 A, C 기저의 시간 변화도 포함합니다. 기존 STAN 코드에서는 `fetch_stan.station_model(packet, tle, measurement_utc, received_utc)`의 반환값을 `station_fit.apply_packet`에 전달합니다. 두 시각은 Unix 초입니다. 이 모델은 관측에 맞춘 겉보기 궤도 보정이며 정밀 궤도력과 물리적인 위성 시계 오차를 따로 추정하지 않습니다.
