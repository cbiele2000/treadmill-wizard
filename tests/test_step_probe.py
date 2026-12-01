import csv
from pathlib import Path
from analizuj_kroki import summarize

def test_probe_summary(tmp_path):
    p = tmp_path / "sample.csv"
    with p.open("w", encoding="utf-8", newline="") as fh:
        wr = csv.writer(fh)
        wr.writerow(["timestamp", "unix_s", "etap", "characteristic_uuid", "raw_hex", "speed_kmh"])
        wr.writerow(["", 1, "pusty_pas", "0000ffe4", "00 00", 1.5])
        wr.writerow(["", 2, "pusty_pas", "0000ffe4", "00 00", 1.5])
        wr.writerow(["", 3, "chodzenie", "0000ffe4", "01 00", 1.5])
        wr.writerow(["", 4, "chodzenie", "0000ffe4", "02 00", 1.5])
    out=summarize(p)
    assert "pusty_pas: 2 pakietów, 1 różnych" in out
    assert "chodzenie: 2 pakietów, 2 różnych" in out
