# AGWR — Allianz Global Wealth Report (India)

SIMBA Automation Pipeline for the **Allianz Global Wealth Map** interactive widget. Scrapes the latest financial asset data for India and produces SIMBA-standard DATA and ZIP output files.

Extracts annual data from two Highcharts charts: **Total financial assets** (EUR bn) and **Asset classes as percent of total financial assets** (Deposits, Securities, Insurance and pensions, Other).

## Series (5)

| Code | Description |
|------|-------------|
| AGWR.TOTALFINANCIALASSETS.A | Development, Total financial assets |
| AGWR.DEPOSITS.A | Development, Deposits |
| AGWR.SECURITIES.A | Development, Securities |
| AGWR.INSURANCEANDPENSIONS.A | Development, Insurance and pensions |
| AGWR.OTHER.A | Development, Other |

## Pipeline

```
main.py -> orchestrator.py
             |-- Step 1: scraper.py        -- Scrape Highcharts chart data
             |-- Step 2: extractor.py      -- Map to series codes, extract latest year
             |-- Step 3: Compare with run_history.json (skip if no new data)
             |-- Step 4: file_generator.py -- Update master CSV, generate XLS + ZIP
             +-- Step 5: Save run_history.json
```

### Step 1 — Scraper (`scraper.py`)
- Uses Selenium with `selenium-stealth` to navigate the Allianz page
- Accepts cookie consent on the main page
- Switches into the embedded iframe (`allianzmaps.hundgapi.com`)
- Selects India from the country dropdown via JavaScript
- Clicks two sidebar tabs and extracts chart data via `Highcharts.charts[N].series[M].yData` JS API
- Falls back to SVG `<tspan>` parsing if the JS API is inaccessible
- Supports headless (Docker) and visible (local dev) modes via `config.HEADLESS_MODE`

### Step 2 — Extractor (`extractor.py`)
- Maps chart series names to master CSV column codes using `config.ASSET_CLASS_SERIES_MAP`
- Dynamically identifies the latest year from the chart categories
- No hardcoded years — adapts when Allianz publishes new data

### Step 3 — Run History (`orchestrator.py`)
- Loads `run_history.json` and compares scraped data with the last run
- Detects new years, changed values, or newly filled fields
- Skips file generation entirely if data is unchanged — prevents duplicate output

### Step 4 — File Generator (`file_generator.py`)
- Updates the master CSV using the `csv` module (preserves the exact 2-header-row format)
- Only the latest year row is updated or appended — historical data is never modified
- **XLS file** (`.xls`): Copy of the full master data via `xlwt`
- **ZIP file**: Bundles the XLS
- Saves to timestamped output folder and copies to `output/latest/`

## File Structure

```
AGWR_Runbook/
|-- main.py              # Entry point
|-- orchestrator.py      # Pipeline wiring + run history tracking
|-- config.py            # All constants, paths, selectors, series definitions
|-- scraper.py           # Selenium + Highcharts data extraction
|-- extractor.py         # Chart data mapping
|-- file_generator.py    # Master CSV update + XLS/ZIP generator
|-- run_history.json     # Tracks last scraped data (auto-generated)
|-- Master Data/
|   +-- Master_Data_AGWR_DATA.csv   # Source of truth (2-header-row CSV)
|-- output/
|   |-- YYYYMMDD_HHMMSS/            # Timestamped run output
|   +-- latest/                     # Most recent output (always overwritten)
+-- Project_information/            # Reference files, screenshots, samples
```

## Master CSV Format

```
,AGWR.TOTALFINANCIALASSETS.A,AGWR.DEPOSITS.A,...    <- Row 0: series codes
,"Development, Total financial assets",...           <- Row 1: descriptions
2000,122,59,4,17,20                                 <- Row 2+: year data
...
2024,4921.1,54,13.3,32.5,0.2
```

## Configuration (`config.py`)

All settings are centralised in `config.py`:

- **Paths**: `BASE_DIR`, `OUTPUT_DIR`, `MASTER_DATA_FILE`, `RUN_HISTORY_FILE`
- **Source**: `BASE_URL`, `IFRAME_URL`, `COUNTRY`, `COUNTRY_DATA_VALUE`
- **Browser**: `HEADLESS_MODE`, timeouts, delays
- **Series**: `SERIES_DEFINITIONS` — 5 entries with codes, descriptions, source tabs
- **Selectors**: `SELECTORS` — CSS selectors for cookie consent, iframe, dropdown, tabs, charts
- **Mappings**: `ASSET_CLASS_SERIES_MAP`, `TOTAL_ASSETS_CODE`

## Usage

```bash
python main.py
```

Output (when new data is found):
```
output/<timestamp>/AGWR_DATA_<timestamp>.xls
output/<timestamp>/AGWR_DATA_<timestamp>.zip
output/latest/AGWR_DATA_latest.xls
output/latest/AGWR_DATA_latest.zip
```

Output (when no new data):
```
=== No new data since last run (YYYYMMDD_HHMMSS) -- skipping file generation ===
```

## Dependencies

- `selenium`
- `selenium-stealth`
- `xlwt`
- Google Chrome + ChromeDriver

## Dynamic Behaviour

- **Years**: New data years are automatically picked up from the chart categories
- **Values**: Changed or newly filled values are detected by comparing with `run_history.json`
- **Series names**: Matched by name from the Highcharts legend — order-independent
- **Duplicate prevention**: No output files generated when data hasn't changed
