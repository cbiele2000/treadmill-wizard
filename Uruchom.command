#!/bin/zsh
cd "$(dirname "$0")" || exit 1
if [[ ! -x .venv/bin/python ]]; then
  echo "Najpierw zainstaluj zależności według README.md"
  echo "python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt"
  read '?Naciśnij Enter, by zamknąć okno...'
  exit 1
fi
exec .venv/bin/python main.py
