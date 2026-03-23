# config.py
# AGWR — Allianz Global Wealth Report (India)
# All constants, paths, selectors, and series mappings

import os
from datetime import datetime

# ── Paths ─────────────────────────────────────────────────────────────────────
BASE_DIR         = os.path.dirname(os.path.abspath(__file__))
DOWNLOAD_DIR     = os.path.join(BASE_DIR, 'downloads')
OUTPUT_DIR       = os.path.join(BASE_DIR, 'output')
MASTER_DATA_DIR  = os.path.join(BASE_DIR, 'Master Data')
MASTER_DATA_FILE = os.path.join(MASTER_DATA_DIR, 'Master_Data_AGWR_DATA.csv')
RUN_HISTORY_FILE = os.path.join(BASE_DIR, 'run_history.json')

# ── Timestamped folders ──────────────────────────────────────────────────────
RUN_TIMESTAMP    = datetime.now().strftime('%Y%m%d_%H%M%S')
OUTPUT_RUN_DIR   = os.path.join(OUTPUT_DIR, RUN_TIMESTAMP)
LATEST_OUTPUT_DIR = os.path.join(OUTPUT_DIR, 'latest')

# ── Source ────────────────────────────────────────────────────────────────────
BASE_URL = (
    'https://www.allianz.com/en/economic_research/'
    'interactive-tools/interactive-wealth-map.html'
)
IFRAME_URL = 'https://allianzmaps.hundgapi.com/dist/en/wealth/page.tool.html'

PROVIDER_NAME      = 'Allianz'
DATASET_NAME       = 'AGWR'
COUNTRY            = 'India'
COUNTRY_DATA_VALUE = 'IN'

# ── Browser ───────────────────────────────────────────────────────────────────
HEADLESS_MODE   = True          # always True — Docker has no display
WAIT_TIMEOUT    = 60
PAGE_LOAD_DELAY = 5

# ── Output filenames ──────────────────────────────────────────────────────────
DATA_FILE_PATTERN = 'AGWR_DATA_{timestamp}.xls'
ZIP_FILE_PATTERN  = 'AGWR_DATA_{timestamp}.zip'

# ── CSS Selectors ─────────────────────────────────────────────────────────────
SELECTORS = {
    # Cookie consent (on main page, outside iframe)
    'cookie_accept': '#onetrust-accept-btn-handler',

    # Widget iframe (matches before and after GDPR consent)
    'iframe': (
        'iframe[src*="allianzmaps"], '
        'iframe[data-gdpr-source*="allianzmaps"]'
    ),

    # Country dropdown (inside iframe)
    'country_dropdown_trigger': '.c-select__trigger',
    'country_option': '.c-select__option[data-value="{country_code}"]',

    # Sidebar tabs (inside iframe)
    'sidebar_tab': '.tab',

    # Chart containers (inside iframe)
    'chart_temporal': '.chart-container.chart-temporal',

    # Sub-tabs below chart (Development vs Regional comparison)
    'sub_tab': '.tab-bar .tab',
}

# ── Sidebar tab names ─────────────────────────────────────────────────────────
TAB_TOTAL_ASSETS  = 'Total financial assets'
TAB_ASSET_CLASSES = 'Asset classes as percent of total financial assets'

# =============================================================================
# SERIES DEFINITIONS — column order matches master CSV exactly
# =============================================================================

SERIES_DEFINITIONS = [
    {
        'code': 'AGWR.TOTALFINANCIALASSETS.A',
        'description': 'Development, Total financial assets',
        'source_tab': TAB_TOTAL_ASSETS,
        'chart_series_index': 0,
    },
    {
        'code': 'AGWR.DEPOSITS.A',
        'description': 'Development, Deposits',
        'source_tab': TAB_ASSET_CLASSES,
        'chart_series_name': 'Deposits',
    },
    {
        'code': 'AGWR.SECURITIES.A',
        'description': 'Development, Securities',
        'source_tab': TAB_ASSET_CLASSES,
        'chart_series_name': 'Securities',
    },
    {
        'code': 'AGWR.INSURANCEANDPENSIONS.A',
        'description': 'Development, Insurance and pensions',
        'source_tab': TAB_ASSET_CLASSES,
        'chart_series_name': 'Insurance and pensions',
    },
    {
        'code': 'AGWR.OTHER.A',
        'description': 'Development, Other',
        'source_tab': TAB_ASSET_CLASSES,
        'chart_series_name': 'Other',
    },
]

# Derived lookups
SERIES_CODES        = [s['code'] for s in SERIES_DEFINITIONS]
SERIES_DESCRIPTIONS = [s['description'] for s in SERIES_DEFINITIONS]

# Map chart series name → master CSV column code (for asset classes)
ASSET_CLASS_SERIES_MAP = {
    'Deposits':                'AGWR.DEPOSITS.A',
    'Securities':              'AGWR.SECURITIES.A',
    'Insurance and pensions':  'AGWR.INSURANCEANDPENSIONS.A',
    'Other':                   'AGWR.OTHER.A',
}

# Total financial assets series code
TOTAL_ASSETS_CODE = 'AGWR.TOTALFINANCIALASSETS.A'
