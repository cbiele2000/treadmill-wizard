import csv
from pathlib import Path
import pytest
from history_export import export_history


@pytest.fixture
def rows():
    return [dict(id=1, started=1792224000, ended=1792224060, duration=60., distance=50.,
                 steps=83, max_speed=3., source='mixed', status='completed', device='=1+1')]


def test_csv_roundtrip(tmp_path, rows):
    path = tmp_path / 'history.csv'
    export_history(path, rows, 'csv')
    with path.open(encoding='utf-8-sig', newline='') as file:
        data = list(csv.reader(file))
    assert len(data) == 2
    assert float(data[1][3]) == 60
    assert float(data[1][4]) == .05
    assert int(data[1][5]) == 83
    assert data[1][-1] == "'=1+1"


def test_real_xls_roundtrip(tmp_path, rows):
    xlrd = pytest.importorskip('xlrd')
    path = tmp_path / 'history.xls'
    export_history(path, rows, 'xls')
    workbook = xlrd.open_workbook(path)
    sheet = workbook.sheet_by_index(0)
    assert sheet.nrows == 2
    assert sheet.cell_value(1, 4) == .05
    assert sheet.cell_value(1, 5) == 83
    assert sheet.cell_type(1, 5) == xlrd.XL_CELL_NUMBER
    assert sheet.cell_type(1, 10) == xlrd.XL_CELL_TEXT
    assert sheet.cell_value(1, 10) == '=1+1'


def test_failure_does_not_overwrite_file(tmp_path, rows):
    path = tmp_path / 'existing.csv'
    path.write_text('keep me')
    with pytest.raises(ValueError):
        export_history(path, rows, 'invalid')
    assert path.read_text() == 'keep me'
