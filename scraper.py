# scraper.py
# Scrapes the Allianz Global Wealth Map interactive chart for India
# using Selenium with stealth. Extracts data via Highcharts JS API
# with SVG tspan fallback.

import os
import sys
import time
import logging
import subprocess

import config

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────────────────────
# Chrome version detection (Windows dev + Linux Docker)
# ─────────────────────────────────────────────────────────────────────────────

def get_chrome_version():
    """Detect Chrome major version — works on Windows (dev) and Linux (Docker)."""
    if sys.platform == 'win32':
        try:
            import winreg
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r'Software\Google\Chrome\BLBeacon',
            )
            return winreg.QueryValueEx(key, 'version')[0].split('.')[0]
        except Exception:
            pass
    for cmd in ['google-chrome', 'google-chrome-stable',
                'chromium', 'chromium-browser']:
        try:
            out = subprocess.check_output(
                [cmd, '--version'], stderr=subprocess.DEVNULL
            ).decode()
            return out.strip().split()[-1].split('.')[0]
        except Exception:
            continue
    return None


# ─────────────────────────────────────────────────────────────────────────────
# Wait utilities
# ─────────────────────────────────────────────────────────────────────────────

def _human_delay(lo=0.4, hi=1.2):
    """Small random pause to mimic human speed."""
    import random
    time.sleep(random.uniform(lo, hi))


def _wait_and_click(driver, by, value, timeout=None, description='element'):
    """Wait for an element to be clickable, scroll into view, then click."""
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC

    timeout = timeout or config.WAIT_TIMEOUT
    wait = WebDriverWait(driver, timeout)
    el = wait.until(EC.element_to_be_clickable((by, value)))
    driver.execute_script('arguments[0].scrollIntoView({block:"center"});', el)
    _human_delay()
    el.click()
    logger.debug(f'Clicked: {description}')
    return el


def _wait_for(driver, by, value, timeout=None, description='element'):
    """Wait for element presence and return it."""
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC

    timeout = timeout or config.WAIT_TIMEOUT
    wait = WebDriverWait(driver, timeout)
    el = wait.until(EC.presence_of_element_located((by, value)))
    logger.debug(f'Found: {description}')
    return el


# ─────────────────────────────────────────────────────────────────────────────
# Driver setup
# ─────────────────────────────────────────────────────────────────────────────

def _build_driver():
    """Create a Selenium stealth Chrome driver."""
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    try:
        from selenium_stealth import stealth
    except ImportError:
        stealth = None

    opts = Options()
    if config.HEADLESS_MODE:
        opts.add_argument('--headless=new')
        opts.add_argument('--disable-gpu')

    opts.add_argument('--no-sandbox')
    opts.add_argument('--disable-dev-shm-usage')
    opts.add_argument('--window-size=1920,1080')
    opts.add_argument('--disable-blink-features=AutomationControlled')
    opts.add_argument(
        'user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
        'AppleWebKit/537.36 (KHTML, like Gecko) '
        'Chrome/131.0.0.0 Safari/537.36'
    )

    opts.add_experimental_option('excludeSwitches', ['enable-automation'])
    opts.add_experimental_option('useAutomationExtension', False)

    driver = webdriver.Chrome(options=opts)
    driver.set_page_load_timeout(config.WAIT_TIMEOUT * 2)

    # Apply selenium-stealth if available
    if stealth is not None:
        stealth(
            driver,
            languages=['en-US', 'en'],
            vendor='Google Inc.',
            platform='Win32',
            webgl_vendor='Intel Inc.',
            renderer='Intel Iris OpenGL Engine',
            fix_hairline=True,
        )
        logger.info('Selenium stealth applied')

    # Suppress navigator.webdriver flag
    driver.execute_cdp_cmd(
        'Page.addScriptToEvaluateOnNewDocument',
        {'source': 'Object.defineProperty(navigator,"webdriver",'
                    '{get:()=>undefined})'},
    )

    logger.info('Chrome driver ready')
    return driver


# ─────────────────────────────────────────────────────────────────────────────
# Step helpers
# ─────────────────────────────────────────────────────────────────────────────

def _handle_cookies(driver):
    """Accept all cookies if the consent bar appears (on main page)."""
    from selenium.webdriver.common.by import By
    from selenium.common.exceptions import TimeoutException

    logger.info('Handling cookie consent...')
    try:
        _wait_and_click(
            driver, By.CSS_SELECTOR,
            config.SELECTORS['cookie_accept'],
            timeout=15,
            description='Accept all cookies',
        )
        _human_delay(1.5, 2.5)
        logger.info('Cookie consent accepted')
    except TimeoutException:
        logger.info('No cookie consent bar — continuing')
    except Exception as e:
        logger.warning(f'Cookie handling error (non-fatal): {e}')


def _switch_to_iframe(driver):
    """Switch to the Allianz wealth map widget iframe."""
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC

    logger.info('Switching to widget iframe...')
    wait = WebDriverWait(driver, config.WAIT_TIMEOUT)

    # Wait for iframe element (may match via src or data-gdpr-source)
    iframe = wait.until(EC.presence_of_element_located(
        (By.CSS_SELECTOR, config.SELECTORS['iframe'])
    ))

    # Ensure iframe src is populated (GDPR may gate loading)
    src = iframe.get_attribute('src')
    if not src:
        logger.info('Waiting for iframe to load after GDPR consent...')
        WebDriverWait(driver, config.WAIT_TIMEOUT).until(
            lambda d: iframe.get_attribute('src')
        )

    driver.switch_to.frame(iframe)
    _human_delay(2.0, 3.0)
    logger.info('Switched to widget iframe')


def _select_country(driver):
    """Select India using the native <select> element via JavaScript."""
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC

    logger.info(f'Selecting country: {config.COUNTRY}')

    wait = WebDriverWait(driver, config.WAIT_TIMEOUT)

    # Wait for the native select element to be present
    wait.until(EC.presence_of_element_located(
        (By.CSS_SELECTOR, 'select[name="country"]')
    ))

    # Set the value via JS and dispatch change event
    # This works regardless of custom dropdown overlay
    js = """
    var select = document.querySelector('select[name="country"]');
    if (!select) return 'select_not_found';
    select.value = arguments[0];
    select.dispatchEvent(new Event('change', {bubbles: true}));
    select.dispatchEvent(new Event('input', {bubbles: true}));
    // Also click the matching custom option if it exists
    var customOpt = document.querySelector(
        '.c-select__option[data-value="' + arguments[0] + '"]'
    );
    if (customOpt) customOpt.click();
    return select.value;
    """
    result = driver.execute_script(js, config.COUNTRY_DATA_VALUE)

    if result == 'select_not_found':
        raise RuntimeError('Country select element not found in iframe')

    logger.info(f'Country select set to: {result}')
    _human_delay(3.0, 5.0)  # Wait for map/charts to update after selection


def _click_sidebar_tab(driver, tab_name):
    """Click a sidebar tab by matching its text content."""
    from selenium.webdriver.common.by import By

    logger.info(f'Clicking sidebar tab: "{tab_name}"')

    # Find all .tab elements and match by text
    tabs = driver.find_elements(By.CSS_SELECTOR, config.SELECTORS['sidebar_tab'])
    for tab_el in tabs:
        try:
            text = tab_el.text.strip()
            if text.lower() == tab_name.lower():
                driver.execute_script(
                    'arguments[0].scrollIntoView({block:"center"});', tab_el
                )
                _human_delay()
                tab_el.click()
                _human_delay(2.0, 3.0)
                logger.info(f'Clicked tab: "{tab_name}"')
                return
        except Exception:
            continue

    # Fallback: find any element whose text matches
    logger.debug('Trying XPath fallback for sidebar tab...')
    xpath = f'//*[normalize-space(text())="{tab_name}"]'
    matches = driver.find_elements(By.XPATH, xpath)
    for el in matches:
        try:
            if el.is_displayed():
                driver.execute_script(
                    'arguments[0].scrollIntoView({block:"center"});', el
                )
                _human_delay()
                el.click()
                _human_delay(2.0, 3.0)
                logger.info(f'Clicked tab (XPath): "{tab_name}"')
                return
        except Exception:
            continue

    raise RuntimeError(f'Sidebar tab not found: "{tab_name}"')


def _ensure_development_tab(driver):
    """Ensure the 'Development' sub-tab is active (not 'Regional comparison')."""
    from selenium.webdriver.common.by import By

    sub_tabs = driver.find_elements(By.CSS_SELECTOR, config.SELECTORS['sub_tab'])
    for tab in sub_tabs:
        try:
            text = tab.text.strip().lower()
            if 'development' in text:
                classes = tab.get_attribute('class') or ''
                if 'active' not in classes and 'selected' not in classes:
                    tab.click()
                    _human_delay(2.0, 3.0)
                    logger.info('Switched to Development sub-tab')
                else:
                    logger.debug('Development sub-tab already active')
                return
        except Exception:
            continue

    logger.debug('Development sub-tab not found — assuming default')


# ─────────────────────────────────────────────────────────────────────────────
# Chart data extraction
# ─────────────────────────────────────────────────────────────────────────────

_HIGHCHARTS_JS = """
return (function() {
    if (typeof Highcharts === 'undefined') return null;
    var containers = document.querySelectorAll('.chart-container.chart-temporal');
    for (var i = 0; i < containers.length; i++) {
        var c = containers[i];
        var rect = c.getBoundingClientRect();
        if (rect.width === 0 || rect.height === 0) continue;
        var chartIdx = c.getAttribute('data-highcharts-chart');
        if (chartIdx === null) continue;
        var chart = Highcharts.charts[parseInt(chartIdx)];
        if (!chart) continue;
        var categories = [];
        if (chart.xAxis && chart.xAxis[0] && chart.xAxis[0].categories) {
            categories = chart.xAxis[0].categories.slice();
        }
        var series = [];
        for (var j = 0; j < chart.series.length; j++) {
            var s = chart.series[j];
            if (!s.visible) continue;
            var data = [];
            if (s.yData) {
                data = s.yData.slice();
            } else if (s.data) {
                for (var k = 0; k < s.data.length; k++) {
                    var p = s.data[k];
                    data.push(p.y !== undefined ? p.y : p);
                }
            }
            series.push({name: s.name, data: data});
        }
        return {categories: categories, series: series};
    }
    return null;
})();
"""


def _extract_chart_data(driver, expected_series=None, max_retries=3):
    """
    Extract data from the visible Highcharts temporal chart via JS API.
    Retries if the chart hasn't loaded the expected number of series.

    Args:
        driver: Selenium WebDriver
        expected_series: expected minimum number of series (optional)
        max_retries: number of retry attempts

    Returns:
        dict with 'categories' and 'series', or None on failure.
    """
    logger.info('Extracting chart data via Highcharts JS API...')

    for attempt in range(max_retries):
        try:
            result = driver.execute_script(_HIGHCHARTS_JS)
            if result and result.get('series'):
                num_series = len(result['series'])
                num_cats = len(result.get('categories', []))

                if expected_series and num_series < expected_series:
                    logger.debug(
                        f'Attempt {attempt + 1}: got {num_series} series, '
                        f'expected {expected_series} — retrying'
                    )
                    _human_delay(2.0, 3.0)
                    continue

                logger.info(
                    f'Chart data extracted: {num_cats} categories, '
                    f'{num_series} series'
                )
                for s in result['series']:
                    logger.debug(
                        f'  Series: "{s["name"]}" ({len(s["data"])} points)'
                    )
                return result
        except Exception as e:
            logger.warning(f'JS extraction attempt {attempt + 1} failed: {e}')

        _human_delay(2.0, 3.0)

    logger.warning('Highcharts JS extraction failed — trying SVG fallback')
    return None


def _extract_chart_data_svg_fallback(driver):
    """
    Fallback: extract chart data by parsing SVG tspan elements.
    Used when Highcharts JS API is not accessible.

    Returns:
        dict with 'categories' and 'series', or None on failure.
    """
    from selenium.webdriver.common.by import By

    logger.info('Attempting SVG fallback extraction...')

    try:
        # Find visible chart container
        containers = driver.find_elements(
            By.CSS_SELECTOR, config.SELECTORS['chart_temporal']
        )

        chart_container = None
        for c in containers:
            if c.is_displayed():
                chart_container = c
                break

        if not chart_container:
            logger.warning('No visible chart container found')
            return None

        # Extract x-axis labels (years)
        xaxis_labels = chart_container.find_elements(
            By.CSS_SELECTOR,
            '.highcharts-xaxis-labels text tspan'
        )
        categories = [t.text.strip() for t in xaxis_labels if t.text.strip()]

        # Extract data labels by series
        series = []
        series_idx = 0
        while True:
            label_group = chart_container.find_elements(
                By.CSS_SELECTOR,
                f'.highcharts-data-labels.highcharts-series-{series_idx} '
                f'text tspan'
            )
            if not label_group:
                break

            values = []
            for tspan in label_group:
                text = tspan.text.strip().replace(',', '')
                if text:
                    try:
                        values.append(float(text))
                    except ValueError:
                        values.append(None)
                else:
                    values.append(None)

            # Try to get series name from legend
            name = f'Series {series_idx}'
            legend_items = chart_container.find_elements(
                By.CSS_SELECTOR, '.highcharts-legend-item text tspan'
            )
            if series_idx < len(legend_items):
                name = legend_items[series_idx].text.strip()

            series.append({'name': name, 'data': values})
            series_idx += 1

        if categories and series:
            logger.info(
                f'SVG fallback: {len(categories)} categories, '
                f'{len(series)} series'
            )
            return {'categories': categories, 'series': series}

        logger.warning('SVG fallback: no data found')
        return None

    except Exception as e:
        logger.warning(f'SVG fallback failed: {e}')
        return None


# ─────────────────────────────────────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────────────────────────────────────

def scrape():
    """
    Full scraping workflow for Allianz Global Wealth Map (India).

    Returns:
        dict with 'total_assets' and 'asset_classes' chart data,
        each containing 'categories' (list of year strings) and
        'series' (list of {name, data} dicts).
    """
    driver = None
    try:
        driver = _build_driver()

        # Navigate to main page
        logger.info(f'Navigating to: {config.BASE_URL}')
        driver.get(config.BASE_URL)
        time.sleep(config.PAGE_LOAD_DELAY)
        logger.info('Page loaded')

        # Accept cookies (on main page, before switching to iframe)
        _handle_cookies(driver)

        # Switch to widget iframe
        _switch_to_iframe(driver)

        # Select India from the country dropdown
        _select_country(driver)

        # ── Tab 1: Total financial assets ─────────────────────────────
        _click_sidebar_tab(driver, config.TAB_TOTAL_ASSETS)
        _ensure_development_tab(driver)

        total_assets_data = _extract_chart_data(driver, expected_series=1)
        if not total_assets_data:
            total_assets_data = _extract_chart_data_svg_fallback(driver)
        if not total_assets_data:
            raise RuntimeError(
                'Failed to extract Total financial assets chart data'
            )

        # ── Tab 2: Asset classes as percent of total financial assets ──
        _click_sidebar_tab(driver, config.TAB_ASSET_CLASSES)
        _ensure_development_tab(driver)

        asset_classes_data = _extract_chart_data(driver, expected_series=4)
        if not asset_classes_data:
            asset_classes_data = _extract_chart_data_svg_fallback(driver)
        if not asset_classes_data:
            raise RuntimeError(
                'Failed to extract Asset classes chart data'
            )

        logger.info('All chart data scraped successfully')
        return {
            'total_assets': total_assets_data,
            'asset_classes': asset_classes_data,
        }

    finally:
        if driver:
            driver.quit()
            logger.info('Browser closed')
