# STAN | Iridium

[5변수 보정정보와 전체 TLE 보기](https://jsoo526.github.io/stan-corrections/)

보정정보는 1분마다 갱신합니다. `utc`는 게시를 시작한 UTC 시각이고, `phase_s`는 모든 위성에 공통인 시간 이동량(초)입니다. `sat`의 키는 NORAD 번호입니다. 각 배열은 궤도 진행 방향의 사인과 코사인 계수, 궤도면 법선 방향의 사인과 코사인 계수 순서이며 단위는 m입니다.

## 수신

Python 3.10 이상에서 [fetch_stan.py](./fetch_stan.py)를 실행하세요.

```sh
python fetch_stan.py --watch
```

새 보정값을 받은 경우에만 TLE 첫 줄 67바이트를 읽습니다. 저장된 원본의 SHA-256과 같으면 본문을 다시 받지 않습니다. 버전이 달라지면 원본을 내려받아 검증하고, 보정값과 일치하는 파일명을 `stan_cache/current.json`에 함께 저장합니다. 새 자료가 없으면 출력을 건너뜁니다. 보정값만 받으려면 `--corrections-only`를 추가하세요.

직접 요청할 때는 [data 브랜치](https://github.com/Jsoo526/stan-corrections/tree/data)의 UTC 분별 주소를 사용하세요. 같은 분의 두 파일을 함께 게시합니다.

```text
https://raw.githubusercontent.com/Jsoo526/stan-corrections/data/utc/YYYYMMDD/HH/MM.json
https://raw.githubusercontent.com/Jsoo526/stan-corrections/data/utc/YYYYMMDD/HH/MM.tle
```

고정 주소 `latest.json`과 `latest.tle`에는 캐시 때문에 이전 값이 보일 수 있습니다. 시계는 UTC로 맞추고, 보정값을 적용할 때는 수신 이후의 관측에만 사용하세요. 예제 수신기는 게시 시각에서 120초가 지나면 새로 적용하지 않습니다.

궤도력 출처는 [CelesTrak SupGP Iridium-E](https://celestrak.org/NORAD/elements/supplemental/)입니다.
