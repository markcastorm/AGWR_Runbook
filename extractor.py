# extractor.py
# Parses raw chart data from scraper and maps to master CSV series codes.

import logging

import config

logger = logging.getLogger(__name__)


def extract(raw_data):
    """
    Parse raw chart data from scraper and produce structured data
    for the latest year.

    Args:
        raw_data: dict with 'total_assets' and 'asset_classes' keys,
                  each having 'categories' (year strings) and 'series'.

    Returns:
        dict: {year_int: {series_code: value, ...}} for the latest year,
        or None if no data could be extracted.
    """
    logger.info('Extracting and mapping chart data...')

    all_years = {}

    # ── Total financial assets (single-series bar chart, EUR bn) ─────
    ta_data = raw_data.get('total_assets')
    if ta_data:
        categories = ta_data.get('categories', [])
        series_list = ta_data.get('series', [])

        if series_list:
            values = series_list[0]['data']

            for i, year_str in enumerate(categories):
                year = int(year_str)
                if year not in all_years:
                    all_years[year] = {}
                if i < len(values) and values[i] is not None:
                    all_years[year][config.TOTAL_ASSETS_CODE] = values[i]

        logger.info(
            f'Total assets: {len(categories)} years '
            f'({categories[0]}–{categories[-1]})' if categories else
            'Total assets: no categories'
        )
    else:
        logger.warning('No total_assets data in raw input')

    # ── Asset classes (4-series stacked bar chart, percentages) ───────
    ac_data = raw_data.get('asset_classes')
    if ac_data:
        categories = ac_data.get('categories', [])
        series_list = ac_data.get('series', [])

        for series in series_list:
            series_name = series['name']
            series_code = config.ASSET_CLASS_SERIES_MAP.get(series_name)

            if not series_code:
                logger.warning(
                    f'Unknown chart series name: "{series_name}" — skipping'
                )
                continue

            values = series['data']
            for i, year_str in enumerate(categories):
                year = int(year_str)
                if year not in all_years:
                    all_years[year] = {}
                if i < len(values) and values[i] is not None:
                    all_years[year][series_code] = values[i]

        logger.info(
            f'Asset classes: {len(series_list)} series, '
            f'{len(categories)} years '
            f'({categories[0]}–{categories[-1]})' if categories else
            'Asset classes: no categories'
        )
    else:
        logger.warning('No asset_classes data in raw input')

    if not all_years:
        logger.error('No data extracted from charts')
        return None

    # Return only the latest year's data
    latest_year = max(all_years.keys())
    latest_data = {latest_year: all_years[latest_year]}

    logger.info(f'Latest year extracted: {latest_year}')
    for code, value in all_years[latest_year].items():
        logger.info(f'  {code} = {value}')

    return latest_data
