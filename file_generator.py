# file_generator.py
# Updates the master CSV with extracted data and generates .xls + .zip output.

import os
import csv
import shutil
import zipfile
import logging

import xlwt

import config

logger = logging.getLogger(__name__)


def _format_value(value):
    """Format a numeric value for CSV — avoid trailing .0 for whole numbers."""
    if value is None or value == '':
        return ''
    if isinstance(value, float) and value == int(value):
        return str(int(value))
    return str(value)


class FileGenerator:
    """Updates master CSV and generates XLS + ZIP output."""

    def __init__(self):
        self.logger = logger

    # ─────────────────────────────────────────────────────────────────────
    # Master CSV update
    # ─────────────────────────────────────────────────────────────────────

    def update_master(self, extracted_data):
        """
        Update the master CSV with extracted chart data.
        Only the latest year is updated or appended.
        Historical data rows are never modified.

        Args:
            extracted_data: dict {year_int: {series_code: value, ...}}

        Returns:
            list of rows (all master data for XLS generation)
        """
        self.logger.info('Updating master data...')
        self.logger.info(f'Master file: {config.MASTER_DATA_FILE}')

        # Read existing master CSV
        with open(config.MASTER_DATA_FILE, 'r', newline='',
                  encoding='utf-8') as f:
            reader = csv.reader(f)
            rows = list(reader)

        if len(rows) < 2:
            raise ValueError('Master CSV must have at least 2 header rows')

        codes_row = rows[0]   # ['', 'AGWR.TOTALFINANCIALASSETS.A', ...]

        # Build column lookup: series_code → column index
        code_to_col = {}
        for col_idx, code in enumerate(codes_row):
            stripped = code.strip()
            if stripped:
                code_to_col[stripped] = col_idx

        self.logger.debug(f'Master columns: {list(code_to_col.keys())}')

        # Process each year in extracted_data
        for year, values in sorted(extracted_data.items()):
            year_str = str(year)

            # Find existing row for this year
            year_row_idx = None
            for idx in range(2, len(rows)):
                if rows[idx] and str(rows[idx][0]).strip() == year_str:
                    year_row_idx = idx
                    break

            if year_row_idx is not None:
                # Update existing row — overwrite with latest chart values
                self.logger.info(f'Year {year}: updating existing row')
                for code, value in values.items():
                    col_idx = code_to_col.get(code)
                    if col_idx is not None:
                        # Ensure row has enough columns
                        while len(rows[year_row_idx]) <= col_idx:
                            rows[year_row_idx].append('')
                        rows[year_row_idx][col_idx] = _format_value(value)
                        self.logger.debug(f'  {code} = {value}')
            else:
                # Append new year row
                self.logger.info(f'Year {year}: appending new row')
                num_cols = len(codes_row)
                new_row = [''] * num_cols
                new_row[0] = year_str
                for code, value in values.items():
                    col_idx = code_to_col.get(code)
                    if col_idx is not None:
                        new_row[col_idx] = _format_value(value)
                rows.append(new_row)

        # Write updated master back
        with open(config.MASTER_DATA_FILE, 'w', newline='',
                  encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerows(rows)

        data_row_count = len(rows) - 2
        self.logger.info(f'Master updated: {data_row_count} data rows')
        return rows

    # ─────────────────────────────────────────────────────────────────────
    # XLS output
    # ─────────────────────────────────────────────────────────────────────

    def create_xls_file(self, master_rows, output_path):
        """
        Create an XLS copy of the master data.

        Args:
            master_rows: list of CSV rows (strings)
            output_path: full path for the .xls file

        Returns:
            output_path on success
        """
        self.logger.info('Creating XLS file...')

        workbook = xlwt.Workbook()
        sheet = workbook.add_sheet('DATA')

        for row_idx, row in enumerate(master_rows):
            for col_idx, cell in enumerate(row):
                # Data rows (row_idx >= 2): write numeric cells as numbers
                if row_idx >= 2 and col_idx >= 1 and cell.strip():
                    try:
                        num = float(cell)
                        sheet.write(row_idx, col_idx, num)
                        continue
                    except (ValueError, TypeError):
                        pass
                sheet.write(row_idx, col_idx, cell)

        workbook.save(output_path)
        self.logger.info(f'XLS saved: {output_path}')
        return output_path

    # ─────────────────────────────────────────────────────────────────────
    # ZIP output
    # ─────────────────────────────────────────────────────────────────────

    def create_zip_file(self, xls_file, zip_path):
        """Bundle XLS file into a ZIP."""
        self.logger.info(f'Creating ZIP: {zip_path}')

        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
            zf.write(xls_file, os.path.basename(xls_file))

        self.logger.info('ZIP created')
        return zip_path

    # ─────────────────────────────────────────────────────────────────────
    # Generate all outputs
    # ─────────────────────────────────────────────────────────────────────

    def generate_files(self, master_rows, output_dir):
        """
        Generate XLS and ZIP output files in *output_dir* and copy
        them to the 'latest' folder.

        Args:
            master_rows: list of CSV rows from update_master()
            output_dir:  timestamped output directory

        Returns:
            dict with paths to all created files
        """
        os.makedirs(output_dir, exist_ok=True)

        timestamp = config.RUN_TIMESTAMP

        xls_filename = config.DATA_FILE_PATTERN.format(timestamp=timestamp)
        zip_filename = config.ZIP_FILE_PATTERN.format(timestamp=timestamp)

        xls_path = os.path.join(output_dir, xls_filename)
        zip_path = os.path.join(output_dir, zip_filename)

        # Create files
        self.create_xls_file(master_rows, xls_path)
        self.create_zip_file(xls_path, zip_path)

        # Copy to 'latest' folder
        latest_dir = config.LATEST_OUTPUT_DIR
        os.makedirs(latest_dir, exist_ok=True)

        latest_xls = os.path.join(latest_dir, 'AGWR_DATA_latest.xls')
        latest_zip = os.path.join(latest_dir, 'AGWR_DATA_latest.zip')

        shutil.copy2(xls_path, latest_xls)
        shutil.copy2(zip_path, latest_zip)

        self.logger.info(f'Files copied to latest: {latest_dir}')

        return {
            'xls_file':   xls_path,
            'zip_file':   zip_path,
            'latest_xls': latest_xls,
            'latest_zip': latest_zip,
        }
