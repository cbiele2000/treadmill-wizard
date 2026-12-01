#!/usr/bin/env python3
"""Only summarizes BLE notifications. Never guesses a step count from raw bytes."""
import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path


def summarize(path):
    rows = list(csv.DictReader(Path(path).open(encoding="utf-8", newline="")))
    monitored = defaultdict(list)
    for r in rows:
        if r.get("etap") in {"pusty_pas", "chodzenie"} and r.get("characteristic_uuid") != "MARKER":
            monitored[(r["characteristic_uuid"], r["etap"])].append(r)
    result = []
    for uid in sorted({uid for uid, _ in monitored}):
        result.append(f"\nKanał {uid}:")
        for phase in ("pusty_pas", "chodzenie"):
            packets = monitored[(uid, phase)]
            if not packets:
                result.append(f"  {phase}: brak pakietów")
                continue
            span = max(float(p["unix_s"]) for p in packets) - min(float(p["unix_s"]) for p in packets)
            distinct = len(set(p["raw_hex"] for p in packets))
            rate = (len(packets)-1) / span if span > 0 else 0
            samples = list(dict.fromkeys(p["raw_hex"] for p in packets))[:3]
            result.append(f"  {phase}: {len(packets)} pakietów, {distinct} różnych; ~{rate:.1f} powiadomień/s")
            result.append(f"  przykłady: {' | '.join(samples)}")
    if not monitored:
        result.append("Brak danych w oznaczonych etapach. Sprawdź, czy kliknięto przyciski podczas treningu.")
    result.append("\nUwaga: zmienne bajty mogą oznaczać czas, prędkość lub dystans, a nie kroki. "
                  "Bez dodatkowej walidacji nie wnioskuj o liczniku kroków.")
    return "\n".join(result)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Użycie: python analizuj_kroki.py SCIEZKA_DO_JEDNEGO_PLIKU_CSV")
    print(summarize(sys.argv[1]))
