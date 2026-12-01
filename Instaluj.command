#!/bin/zsh
cd "$(dirname "$0")" || exit 1
if ! command -v python3 >/dev/null 2>&1; then
  echo "Brak python3. Zainstaluj Pythona, np. przez Homebrew."
  read '?Naciśnij Enter, by zamknąć...'
  exit 1
fi
python3 -m venv .venv || exit 1
.venv/bin/python -m pip install -r requirements.txt
if [[ $? -eq 0 ]]; then
  echo "Instalacja zakończona. Uruchamiam Gymtek Desktop..."
  .venv/bin/python main.py
else
  echo "Instalacja nie powiodła się. Sprawdź połączenie z Internetem."
  read '?Naciśnij Enter, by zamknąć...'
fi
