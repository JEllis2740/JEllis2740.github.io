# Flex Fuel E85 station data

Public U.S. E85 station snapshot used by the Flex Fuel iOS app (Find E85 Nearby).

- `e85-stations.json` — the station list
- `manifest.json` — date, station count, and SHA-256 of that file, so the app can skip an unchanged download

Source: U.S. DOE Alternative Fuels Data Center. The app may fetch these files about once a week with a plain GET. No location or identifiers are sent.

Regenerate from the Flex Fuel repo (do not push this site until you are ready to publish):

```bash
python3 ../flex-fuel/scripts/update_e85_stations.py --pages-dir flex-fuel/data
```
