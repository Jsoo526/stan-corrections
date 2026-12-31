# STAN NAV

Experimental navigation data for the STAN receiver. The `nav-live` branch is independent of the legacy feed. The station computes a numerical orbit from saved SupGP elements. Receivers do not download TLE files.

| Payload | UTC path | Update | Validity |
| --- | --- | --- | --- |
| FC51 Doppler correction | `utc/YYYYMMDD/HH/MMSS.fc5` | 30 s | 120 s |
| ONL1 physical orbit | `orbit/YYYYMMDD/HH/MMSS.onl` | 600 s | 720 s |

Use the raw content URL under `https://raw.githubusercontent.com/Jsoo526/stan-corrections/nav-live/`. Round UTC down to the relevant interval. Each filename holds the minute and second within its UTC hour. The slot time is a reference epoch. The data becomes available only after processing and publication.

1. Fetch a new FC51 once per slot. If a file is missing, retry with a fresh query string. Do not treat a missing slot as a zero correction.
2. Use the matching ONL1 page. Cache it across slots. Retry a missing orbit even if a previous compatible page still covers the measurement.
3. Validate CRC, epoch, expiry and orbit family before use. Both packets must have arrived and still be valid at measurement time. Never combine different families.
4. For ranges use the physical Earth-fixed position and velocity. Apply the shared phase and four satellite coefficients only to supported TL Doppler observations.

Commit messages mark partial observation windows as `WARMUP`. Nominal processing uses up to 110 minutes of prior observations. A full window does not guarantee position accuracy. Historical packets expire and are unsuitable for live navigation.
