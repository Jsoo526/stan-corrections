# STAN NAV · ONL2 active satellites

[Current generation](https://raw.githubusercontent.com/Jsoo526/stan-corrections/nav-live/onl2/latest.json) · Earth-fixed numerical orbit pages in SI units for Iridium satellites observed at the station.

## Receiver contract

- Start at `onl2/latest.json` under `https://raw.githubusercontent.com/Jsoo526/stan-corrections/nav-live/`. The index is version 2. Read `count` and `manifest_path` from that index. Paths are relative to the branch root.
- Verify the exact manifest bytes against `manifest_sha256`. Check `source_sha256`, `t0`, `hard_end`, `count` and the sorted NORAD list `ids`. Page filenames are relative to the manifest directory, `onl2/active/<source_sha256>/`.
- The binary magic is still `ONL2`. Decode the little-endian header `<4sqq32sIHHHBB`. Field 7 (zero-based, uint16 at byte offset 60) is the satellite count. Accept 1–80 rows. Check the packet length and CRC-32, manifest SHA-256 for each page, and the exact ID list. Fit orders, units, time scale, row encoding and orbit evaluation are unchanged. Fixed 80-row decoders require an update.
- At the one-time transition discard cached fixed-count pages and their decoding ledger. Key the new cache by index version, source and manifest hash. Never mix two profiles. Do not reset the source age on migration.
- All times use UTC Unix seconds except `available_ns`. Select the latest received valid page. Start with `floor((now - t0) / 3600)` in the zero-based manifest list. Prefetch the next page. Starts are inclusive, ends exclusive. Recheck the index at ten-minute UTC boundaries and retry on a miss. Never extrapolate beyond `hard_end`.
- A fresh source yields 12 pages in one commit. Pages advance hourly with up to 122 minutes of coverage. All expire within 12 hours of the first ten-minute boundary strictly after source availability. Earlier fixed-count paths are historical only.

The station retains signals confirmed by local observations. A missing satellite is not a global service status determination. Quality metrics are conservative checks from the full station grid before unchanged rows are selected. They do not establish absolute orbit or positioning accuracy.

