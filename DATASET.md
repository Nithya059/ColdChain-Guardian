# Historical dataset provenance and validation boundaries

## Primary transport dataset: six strawberry shipments

**Dataset:** [NifferLi/cold-chain-strawberry-sensors](https://huggingface.co/datasets/NifferLi/cold-chain-strawberry-sensors)  
**License:** CC BY 4.0 (attribute the dataset and associated source work).  
**Underlying field dataset:** Abdella, A., Brecht, J. K., & Uysal, I. (2021), *A Time-Temperature Dataset for the Strawberry Cold Chain Across Multiple Shipments and Locations*, Journal of Food Engineering 298:110477, arXiv:2103.12895, https://doi.org/10.1016/j.jfoodeng.2021.110477.

The original study describes six strawberry shipments across the continental United States. Nine logger positions measured temperatures in refrigerated shipping containers, at approximately 5–10 minute intervals, with readings periodically uploaded over cellular radios. The processed Hugging Face release contains six shipment splits (S1–S6), 10-minute aligned measurements, nine sensor channels, and derived window-level labels/features. The processed release's card identifies it as derived from the original 2021 dataset.

This is genuine historical refrigerated-transport data. It is not a live feed and it is not representative of every commodity, route, carrier, or truck. The released risk labels are study-specific and must not be treated as universal food-safety rules. The processed release does not include explicit timezone metadata in the displayed timestamp strings. The downloader therefore requires the operator to supply a verified source IANA timezone for each shipment; do not assume all six shipments shared one timezone. Confirm each timezone against the original study/data provider before using absolute timestamps operationally. Relative durations within a shipment are not affected by a constant timezone offset.

### Download and normalize

Install the optional Parquet reader with `python -m pip install -r requirements-dataset.txt`. Copy `data/strawberry_timezone_map.example.json` to `data/strawberry_timezone_map.json`, replace each placeholder with the verified IANA timezone for that shipment, then run:

```powershell
python scripts/download_strawberry_truck_dataset.py --timezone-map data/strawberry_timezone_map.json
```

The script downloads all six Parquet split files, records SHA-256 hashes and source row counts in `manifest.json`, counts missing sensor values, and emits one normalized CSV per shipment. It does not fabricate missing readings. `pyarrow` (installed by `requirements-dataset.txt`) is required to read Parquet. The timezone map is per shipment because the six routes span multiple US regions. The example file contains invalid placeholders and intentionally fails until each entry is replaced with verified metadata.

Import each generated CSV into its matching analysis shipment in the web app. For this strawberry study, the source's risk definitions use 0–4 °C as the ideal range, but shipment thresholds and duration must be chosen based on the actual product specification and qualified food-safety guidance. Do not use the research label as an automatic product-release decision.

## Secondary dataset: cold-storage room only

The earlier project downloader references Zenodo record 15130001, *Temperature and Humidity Time Series of Cold Storage Room Monitoring*, DOI https://doi.org/10.5281/zenodo.15130001. It contains physical DHT22 measurements from a cold-storage room, not truck transport data. It is retained only as an optional storage-room dataset and must never be described as truck telemetry.

## Dataset test status

The project includes an importer and timestamp parsing tests. In the current build environment, outbound DNS/network access to Hugging Face is unavailable, so the full Parquet files could not be downloaded and replayed during this build. Therefore, this build does **not** claim a completed full-dataset execution, a real-data precision/recall score, or successful import of all six shipment splits. Those checks must be run on a machine with internet access using the command above, and the generated manifest and imported row counts must be retained as evidence.

The automated unit/API tests use explicitly synthetic fixtures. They validate logic and endpoint behavior, not the authenticity of those fixtures.

## Small source-preview excerpt included for reproducible smoke testing

`data/strawberry_public_preview_excerpt.csv` contains 42 non-null sensor readings copied from the public Hugging Face dataset viewer's S1 preview rows for 2019-03-12 12:30 through 13:20. The preview shows nine sensor positions (some missing) at 10-minute intervals. This is a small published preview excerpt, **not the full dataset**. The test suite imports this excerpt and confirms that multi-sensor readings at each timestamp are grouped correctly and that a configured 30-minute out-of-range segment creates an incident. Its displayed timestamp strings have no timezone; the test validates elapsed time only and does not claim an absolute UTC timestamp.
