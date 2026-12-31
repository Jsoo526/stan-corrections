# STAN NAV · ONL2 v1

[Latest orbit set](https://raw.githubusercontent.com/Jsoo526/stan-corrections/nav-live/onl2/latest.json) · Experimental Iridium navigation data for 80 satellites, Earth-fixed position and velocity in SI units.

The live feed on this branch uses orbit pages only. The old `utc/` and `orbit/` trees are historical archives. No receiver-side TLE, clock, frequency or measurement correction download is needed.

## Receiver

Use raw HTTPS under `https://raw.githubusercontent.com/Jsoo526/stan-corrections/nav-live/onl2/`. All times are UTC Unix seconds except `available_ns` (nanoseconds).

1. Fetch `latest.json` on startup and recheck at ten-minute UTC boundaries with cache revalidation. Retry on a miss or when the previous generation is aging. Only advance to a newer validated generation.
2. For the advertised `source_sha256`, fetch `<source_sha256>/manifest.json`, compare SHA-256 with `manifest_sha256` and check the generation times and identity.
3. Start with the current page, then prefetch the next. Offset is `3600 * floor((now - t0) / 3600)` and the path is `<source_sha256>/<offset padded to five digits>.onl2`. Check size, SHA-256, CRC, source, time, satellite list and profile. Keep validated pages in cache.
4. Use the latest received valid page. Intervals include the start and exclude the end. The step is one hour from `t0`, the maximum span is 122 minutes and every page expires by `hard_end = t0 + 43200`. Never extrapolate, renew an old source or mix generations. A receiver can keep using a previous valid page while retrying a failed download.

Each new saved SupGP source produces one atomic publication of 12 immutable pages. The source origin is the first ten-minute UTC boundary strictly after availability. It is distinct from the Git commit time. Hourly transitions do not require new commits. The manifest reports encoding checks against the station grid and does not certify absolute orbit or positioning accuracy.
