# Treadmill Wizard

[English version](README.md)

Treadmill Wizard to aplikacja na macOS do monitorowania treningów i sterowania bieżnią przez Bluetooth. W głównym oknie zobaczysz osobno wyniki z dzisiaj i z bieżącej sesji.

![Główne okno Treadmill Wizard w trybie demo](docs/treadmill-wizard-dashboard.png)

## Zgodność z bieżniami

Aplikację opracowano i testowano z bieżnią Gymtek z modułem Bluetooth FTMS (FitShow). **Inne bieżnie udostępniające FTMS przez Bluetooth Low Energy również mogą działać.** Zgodność z innymi modelami wymaga potwierdzenia. Do zapisu treningu potrzebna jest charakterystyka FTMS Treadmill Data. START, STOP i zmiana prędkości zależą od poleceń, które bieżnia obsługuje przez FTMS Control Point.

## Pobierz aplikację

Na [stronie wydania v1.0.0](https://github.com/cbiele2000/treadmill-wizard/releases/tag/v1.0.0) znajdziesz w sekcji **Assets** plik `Treadmill-Wizard-1.0.0-macOS-arm64.dmg` dla Maców z Apple Silicon. Repozytorium jest prywatne, więc zaloguj się na konto GitHub z dostępem.

Otwórz DMG w Finderze i przeciągnij **Treadmill Wizard** na ikonę **Applications (Aplikacje)**. W informacjach o wydaniu znajdziesz też wskazówki dotyczące pierwszego uruchomienia paczki testowej.

## Co możesz zrobić

- **Monitorować trening** — sprawdzaj prędkość, kroki, dystans i czas ruchu. Aplikacja automatycznie zapisuje sesję, gdy wykryje ruch pasa.
- **Sterować bieżnią** — po odblokowaniu sterowania możesz użyć START, ustawić prędkość początkową lub ją zmienić. STOP jest dostępny po nawiązaniu połączenia obsługującego sterowanie.
- **Przeglądać i eksportować historię** — wybierz tydzień, miesiąc, ostatnie 7 lub 30 dni albo całą historię. Wykres pokazuje dzienny czas ruchu, dystans i kroki. Wybrany okres możesz zapisać do CSV lub Excel (`.xlsx`).
- **Korzystać z paska menu** — wybierz do trzech statystyk z dzisiaj lub z bieżącej sesji. Lewy klik pokazuje lub chowa okno, a prawy otwiera menu sterowania.
- **Dopasować aplikację** — ustaw dzienny cel kroków z sygnałem dźwiękowym, wybierz język polski lub angielski oraz motyw jasny, ciemny, oryginalny lub systemowy. Możesz też włączyć automatyczne łączenie i start z ukrytym oknem.

## Uruchomienie na macOS

Zainstaluj narzędzia wiersza poleceń Xcode i Rust. Następnie w głównym katalogu sklonowanego repozytorium wykonaj:

```sh
cd rust
./scripts/build-macos.sh
open "dist/Treadmill Wizard.app"
```

W ustawieniach wpisz nazwę Bluetooth bieżni. Kliknij **Połącz bieżnię** i zezwól aplikacji na dostęp do Bluetooth, jeśli macOS o to poprosi. Zamknięcie głównego okna ukrywa aplikację. Aby zakończyć jej działanie, wybierz **Zakończ Treadmill Wizard** w menu na pasku.

Historia i ustawienia są przechowywane lokalnie. Bieżące wydanie jest przeznaczone dla **macOS**.

[Szczegółowa instrukcja kompilacji, dane lokalne i testy (po angielsku)](rust/README.md) · [Licencja MIT](LICENSE.txt)
