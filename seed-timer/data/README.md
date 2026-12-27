# Seed Timer crop catalog data

Public copy of the crop and variety data used by the Seed Timer iOS app.

- `manifest.json` — schema version, catalog version, crop and variety counts, and the SHA-256 and byte size of each data file, so the app can skip an unchanged download
- `crops.json` — crop-level germination and scheduling timings
- `varieties.json` — named varieties linked to crops by `cropId`

The app may fetch the manifest about once a day with a plain GET. No personal or device information is sent.

Source of truth: the private `JEllis2740/garden-crop-timings` repository. Regenerate there with `python3 scripts/validate.py`, then copy `manifest.json`, `crops.json`, and `varieties.json` here (data files first, manifest last).
