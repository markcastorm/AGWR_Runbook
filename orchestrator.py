# orchestrator.py
# Wires the full AGWR pipeline: scrape → extract → compare → update master → generate output.

import os
import sys
import json
import logging

import config
from scraper import scrape
from extractor import extract
from file_generator import FileGenerator

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# Run history — tracks last scraped data to skip when nothing changed
# ─────────────────────────────────────────────────────────────────────────────

def _load_run_history():
    """Load the last run's data from run_history.json."""
    if not os.path.exists(config.RUN_HISTORY_FILE):
        return None
    try:
        with open(config.RUN_HISTORY_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError) as e:
        logger.warning(f'Could not read run history: {e}')
        return None


def _save_run_history(extracted_data):
    """Save current run's data to run_history.json."""
    # Convert int keys to strings for JSON serialisation
    serialisable = {}
    for year, values in extracted_data.items():
        serialisable[str(year)] = values

    history = {
        'last_run': config.RUN_TIMESTAMP,
        'last_data': serialisable,
    }
    with open(config.RUN_HISTORY_FILE, 'w', encoding='utf-8') as f:
        json.dump(history, f, indent=2)
    logger.info(f'Run history saved: {config.RUN_HISTORY_FILE}')


def _data_has_changed(extracted_data, history):
    """
    Compare extracted data with the last run's data.
    Returns True if there is new or changed data.
    """
    if not history or 'last_data' not in history:
        logger.info('No previous run history — treating as new data')
        return True

    last_data = history['last_data']

    for year, values in extracted_data.items():
        year_str = str(year)

        if year_str not in last_data:
            logger.info(f'New year detected: {year}')
            return True

        old_values = last_data[year_str]
        for code, new_val in values.items():
            old_val = old_values.get(code)
            if old_val is None and new_val is not None:
                logger.info(f'New value for {code} ({year}): {new_val}')
                return True
            if old_val is not None and new_val is not None:
                if float(old_val) != float(new_val):
                    logger.info(
                        f'Changed value for {code} ({year}): '
                        f'{old_val} → {new_val}'
                    )
                    return True

    logger.info('No changes detected compared to last run')
    return False


# ─────────────────────────────────────────────────────────────────────────────
# Main pipeline
# ─────────────────────────────────────────────────────────────────────────────

def main():
    """Run the full pipeline. Returns 0 on success, 1 on failure."""
    logging.basicConfig(
        stream=sys.stdout,
        level=logging.INFO,
        format='%(asctime)s [%(levelname)s] %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S',
    )

    # Silence noisy third-party loggers
    for noisy in ('selenium', 'selenium.webdriver', 'urllib3',
                   'urllib3.connectionpool'):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    try:
        logger.info('=== AGWR pipeline started ===')
        logger.info(f'Timestamp: {config.RUN_TIMESTAMP}')
        logger.info(f'Source:    {config.BASE_URL}')
        logger.info(f'Country:   {config.COUNTRY}')
        logger.info(f'Master:    {config.MASTER_DATA_FILE}')

        # ── Step 1: Scrape chart data ─────────────────────────────────
        logger.info('Step 1: Scraping Allianz Global Wealth Map...')
        raw_data = scrape()
        logger.info('Chart data scraped successfully')

        # ── Step 2: Extract and map to series codes ───────────────────
        logger.info('Step 2: Extracting and mapping data...')
        extracted_data = extract(raw_data)

        if not extracted_data:
            logger.error('No data extracted — aborting')
            return 1

        # ── Step 3: Compare with last run ─────────────────────────────
        logger.info('Step 3: Checking for new data...')
        history = _load_run_history()

        if not _data_has_changed(extracted_data, history):
            last_run = history.get('last_run', 'unknown')
            logger.info(
                f'=== No new data since last run ({last_run}) — '
                f'skipping file generation ==='
            )
            return 0

        # ── Step 4: Update master and generate output files ───────────
        logger.info('Step 4: Updating master and generating output...')
        generator = FileGenerator()
        master_rows = generator.update_master(extracted_data)
        output_files = generator.generate_files(
            master_rows, config.OUTPUT_RUN_DIR
        )

        # ── Step 5: Save run history ──────────────────────────────────
        _save_run_history(extracted_data)

        # ── Summary ──────────────────────────────────────────────────
        logger.info('=== AGWR pipeline completed successfully ===')
        logger.info(f'Output dir:  {config.OUTPUT_RUN_DIR}')
        logger.info(f'Latest dir:  {config.LATEST_OUTPUT_DIR}')
        logger.info(f'Master:      {config.MASTER_DATA_FILE}')
        logger.info(f'XLS: {output_files["xls_file"]}')
        logger.info(f'ZIP: {output_files["zip_file"]}')

        return 0

    except Exception as e:
        logger.exception(f'Pipeline failed: {e}')
        return 1
