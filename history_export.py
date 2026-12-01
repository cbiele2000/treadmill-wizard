"""Snapshot exports in UTF-8 CSV and genuine Excel 97–2003 XLS format."""
import csv
from datetime import datetime
from io import StringIO, BytesIO
import os
from pathlib import Path
import tempfile

from i18n import tr


def export_table(rows):
    headers = [tr('ID sesji'), tr('Początek'), tr('Koniec'), tr('Czas ruchu (s)'),
               tr('Dystans (km)'), tr('Kroki'), tr('Średnia prędkość (km/h)'),
               tr('Maksymalna prędkość (km/h)'), tr('Źródło kroków'), tr('Status'), tr('Bieżnia')]
    statuses = {'active': 'W toku', 'completed': 'Zakończony', 'interrupted': 'Przerwany'}
    sources = {'sensor': 'Czujnik bieżni', 'estimated': 'Szacowane', 'mixed': 'Częściowo szacowane'}
    data = []
    for row in rows:
        data.append([row['id'], datetime.fromtimestamp(row['started']).astimezone().isoformat(timespec='seconds'),
                     datetime.fromtimestamp(row['ended']).astimezone().isoformat(timespec='seconds'),
                     round(row['duration'], 3), round(row['distance'] / 1000, 6), round(row['steps']),
                     round(row['distance'] / row['duration'] * 3.6, 3) if row['duration'] else 0,
                     row['max_speed'], tr(sources[row['source']]), tr(statuses[row['status']]), row['device']])
    return headers, data


def export_history(path, rows, kind):
    headers, data = export_table(rows)
    if kind == 'csv':
        output = StringIO(newline='')
        writer = csv.writer(output)
        writer.writerow(headers)
        for row in data:
            # Device names must remain text when a spreadsheet opens a CSV.
            writer.writerow(["'" + value if isinstance(value, str) and
                             value.lstrip().startswith(('=', '+', '-', '@')) else value for value in row])
        payload = output.getvalue().encode('utf-8-sig')
    elif kind == 'xls':
        import xlwt
        workbook = xlwt.Workbook(encoding='utf-8')
        header_style = xlwt.easyxf('font: bold on, colour white; pattern: pattern solid, fore_colour teal;')
        numeric_style = xlwt.easyxf(num_format_str='0.000')
        # BIFF8 has a hard limit of 65,536 rows per sheet, including the header.
        for offset in range(0, max(1, len(data)), 65535):
            sheet = workbook.add_sheet(f'History {offset // 65535 + 1}')
            sheet.set_panes_frozen(True)
            sheet.set_horz_split_pos(1)
            for col, title in enumerate(headers):
                sheet.write(0, col, title, header_style)
                sheet.col(col).width = (30 if col in (1, 2, 10) else 24) * 256
            for index, row in enumerate(data[offset:offset + 65535], 1):
                for col, value in enumerate(row):
                    sheet.write(index, col, value, numeric_style if col in (3, 4, 6, 7) else xlwt.Style.default_style)
        output = BytesIO()
        workbook.save(output)
        payload = output.getvalue()
    else:
        raise ValueError('Unsupported export format')
    destination = Path(path)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as file:
            temporary = file.name
            file.write(payload)
        os.replace(temporary, destination)
    finally:
        if temporary and os.path.exists(temporary):
            os.unlink(temporary)
