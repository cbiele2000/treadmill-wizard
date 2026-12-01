# Treadmill Wizard

Aplikacja do bieżni Gymtek z Bluetooth FTMS. Aktualna wersja jest napisana w Rust i działa na macOS. Odczytuje kroki, dystans i czas, zapisuje historię treningów i pozwala sterować bieżnią z okna oraz paska menu. Windows i Linux będą kolejnym etapem prac.

## Uruchomienie wersji Rust na macOS

Po sklonowaniu repozytorium i [zainstalowaniu narzędzi](rust/README.md#kompilacja-na-macu-krok-po-kroku) uruchom w katalogu repozytorium:

```sh
cd rust
./scripts/build-macos.sh
open "dist/Treadmill Wizard.app"
```

[Instrukcja, funkcje i testy wersji Rust](rust/README.md)
