# Treadmill Wizard — Rust / macOS

Samodzielna aplikacja Rust do bieżni Gymtek z modułem FitShow FTMS. Nie wymaga Pythona, PyQt ani Node.js. Interfejs: egui/eframe, Bluetooth: btleplug/CoreBluetooth, historia: SQLite, pasek menu: tray-icon/AppKit.

## Kompilacja na Macu krok po kroku

1. Narzędzia Apple (jednorazowo):

   ```sh
   xcode-select --install
   ```

   Jeśli system informuje, że są już zainstalowane, przejdź dalej. Pełny Xcode nie jest potrzebny.

2. Rust i Cargo z oficjalnego instalatora https://rust-lang.org/install (jednorazowo):

   ```sh
   curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs -o /tmp/rustup-init.sh
   sh /tmp/rustup-init.sh -y --profile minimal --default-toolchain stable
   source "$HOME/.cargo/env"
   cargo --version
   ```

3. W katalogu głównym sklonowanego repozytorium wpisz:

   ```sh
   cd rust
   ./scripts/build-macos.sh
   ```

   Pierwsza kompilacja pobiera biblioteki; kolejne wykorzystują pamięć podręczną. `Cargo.lock` jest dołączony, a skrypt używa `--locked`.

4. Uruchom aplikację:

   ```sh
   open "dist/Treadmill Wizard.app"
   ```

   Możesz skopiować `dist/Treadmill Wizard.app` do katalogu Aplikacje. Kompilacja tworzy aplikację dla architektury aktualnego Maca (na tym Macu: Apple Silicon/arm64), nie uniwersalną paczkę Intel + ARM.

## Pierwsze połączenie

Zakończ wersję Python przez jej menu „Zakończ Gymtek Desktop” i zamknij FitShow przed połączeniem wersji Rust. W ustawieniach sprawdź nazwę bieżni (domyślnie `FS-23AC47`), zaznacz sterowanie z komputera, połącz urządzenie i wybierz prędkość START. Nie pojawia się dodatkowy dialog potwierdzania START.

Przy pierwszej próbie połączenia macOS może zapytać o Bluetooth. Zezwól aplikacji Treadmill Wizard. Jeśli odmówisz, zmień zgodę w Ustawienia systemowe → Prywatność i ochrona → Bluetooth. Uruchamianie przez `.app` zapewnia właściwy identyfikator i deklarację uprawnienia; `cargo run` jest przeznaczone głównie do rozwoju i może przypisać zgodę Terminalowi.

## Funkcje

- Odczyt FTMS `2ACD`, w tym pakiety uzupełniające bez pola prędkości i rozszerzenie kroków Gymtek bit 13.
- START, STOP, zmiana prędkości, zakres odczytywany z bieżni, skróty 2 / 2,5 / 3 km/h. Przed ruchem skrót zapamiętuje prędkość START; podczas ruchu wysyła zmianę.
- Potwierdzenia FTMS przed kolejną komendą, limit oczekiwania na odpowiedź, anulowanie rozruchu po STOP. Po starcie ponowne zadanie prędkości, jeśli firmware bieżni najpierw ustawi 1 km/h.
- Dzisiejsze kroki, dystans i czas oraz osobno bieżący trening. Zatrzymanie kończy trening, wynik zostaje do kolejnego rozpoczęcia ruchu.
- Historia, tydzień/miesiąc/7 dni/30 dni/całość, dzienne słupki z czasem, dystansem i krokami, szczegóły sesji.
- Eksport wybranego okresu do CSV i **Excel `.xlsx`**. To świadoma zmiana względem starego formatu `.xls` w Pythonie. Nie zapisujemy plików udających XLS.
- SQLite, odzyskiwanie przerwanych sesji, rozdzielenie dziennych sum o północy, szacowanie dystansu i kroków przy braku czujnika.
- Dzienny cel kroków i dźwięk przy jego przekroczeniu, najwyżej raz na dzień.
- Polski i angielski, zmiana po zapisaniu bez restartu; motywy oryginalny, jasny, ciemny, systemowy.
- Start zminimalizowany, automatyczne połączenie, zapamiętane odblokowanie sterowania.
- Tekstowe statystyki na pasku menu: maksymalnie 3 z 6, bez ikon i etykiet. Lewy przycisk pokazuje/ukrywa okno, prawy otwiera menu. Zamknięcie okna chowa aplikację; zakończenie przez menu „Quit Treadmill Wizard”.
- Statyczny ekran startowy przez 2 sekundy; pomijany przy starcie zminimalizowanym.
- Dziennik aplikacji i pliki CSV z surową telemetrią BLE w folderze danych.

Interfejs korzysta z kompaktowych kart, osobnych grubych czcionek dla wartości i nagłówków oraz wspólnej palety dla pulpitu, historii i ustawień. Na macOS odczytuje systemowe Arial / Arial Bold / Arial Black; jeśli ich brakuje, używa czcionek egui. Fonty systemowe nie są dołączane do paczki.

Motyw oryginalny ma granatowe tło i turkusowy akcent, ciemny — grafit i miętę, a jasny — jasnoszare tło, białe karty i ciemny turkus. Systemowy wybiera jasną lub ciemną paletę i reaguje na zmianę motywu macOS. Zmiana języka i motywu obowiązuje po zapisaniu ustawień, bez restartu.

Historia i ustawienia zajmują cały obszar okna z przyciskiem powrotu. Długie widoki można przewijać; wykres dla dłuższych okresów przewija się poziomo, zachowując czytelne etykiety. Tabela historii ma wyrównane kolumny i zaznaczenie sesji ze szczegółami.

## Historia i ustawienia z Pythona

Wersja Rust zapisuje własne dane tutaj:

```text
~/Library/Application Support/Gymtek Rust/
    settings.json
    workouts.sqlite3
    gymtek.log
    telemetry-*.csv
```

Przy pierwszym uruchomieniu kopiuje historię z `~/GymtekFTMS_logs/workouts.sqlite3` przez SQLite Backup API (uwzględnia WAL) i odczytuje ustawienia z `~/Library/Preferences/com.gymtekftms.GymtekDesktop.plist`. Oryginały pozostają nietknięte. Nie ma późniejszej dwukierunkowej synchronizacji. Dlatego zakończ Pythona przed pierwszym uruchomieniem nowej aplikacji.

Opcjonalny `GYMTEK_DATA_DIR=/pełna/ścieżka` wskazuje inny katalog danych i wyłącza automatyczny import. Blokada pliku zapobiega uruchomieniu dwóch instancji Rust na tej samej bazie.

## Testowanie i rozwój

```sh
cargo test --locked
cargo run --locked -- --demo
cargo run --locked -- --smoke-test
```

`--demo` pokazuje przykładowe wartości, używa katalogu tymczasowego i nie łączy się przez Bluetooth. `--smoke-test` używa oddzielnych danych tymczasowych, bez Bluetooth, uruchamia okno na 3 sekundy i kończy proces. Oba tryby nie odczytują historii użytkownika.

Dodatkowo:

```sh
rustup component add rustfmt clippy
cargo fmt --check
cargo clippy --locked --all-targets -- -D warnings
GYMTEK_SMOKE_MINIMIZED=1 cargo run --locked -- --smoke-test
GYMTEK_SMOKE_QUIT=1 GYMTEK_SMOKE_MINIMIZED=1 cargo run --locked -- --smoke-test
GYMTEK_PREVIEW_THEME=light GYMTEK_PREVIEW=history cargo run --locked -- --smoke-test --demo
GYMTEK_PREVIEW_THEME=original GYMTEK_PREVIEW_LANGUAGE=pl GYMTEK_PREVIEW=settings cargo run --locked -- --smoke-test --demo
```

Testy obejmują kontrast palet, przełączanie motywów i reakcję na zmianę motywu systemu, zapis wszystkich opcji, a także rzeczywiste przykłady pakietów z wersji Python, kroki uzupełniające, brakujące dane, sesje START/STOP, reset licznika, północ, import historii, ustawienia, CSV/XLSX oraz sekwencję potwierdzeń FTMS. Testy nie zastępują próby z fizyczną bieżnią; sterowanie silnikiem w nowej implementacji wymaga jeszcze takiego sprawdzenia.

## Paczka i ograniczenia wydania

`build-macos.sh` tworzy `dist/Treadmill Wizard.app`, dołącza ikonę oraz opis dostępu do Bluetooth i podpisuje aplikację lokalnie (ad-hoc). Nie jest to podpis Developer ID ani notaryzacja Apple. Do publicznego rozpowszechniania potrzebne są osobne podpisanie i notaryzacja.

Nie zweryfikowano wersji Windows/Linux. Ten etap obejmuje macOS. STOP w programie nie zastępuje fizycznego wyłącznika, a rozłączenie lub zakończenie aplikacji nie zatrzymuje pasa.

## Struktura

- `src/app.rs` — interfejs i koordynacja.
- `src/design.rs` — czcionki, palety, wspólny wygląd kontrolek i formatowanie wartości.
- `src/ble.rs` — połączenie CoreBluetooth, powiadomienia, diagnostyka.
- `src/control.rs` — kolejka komend, potwierdzenia i rozruch.
- `src/ftms.rs` — dekoder i integracja dystansu.
- `src/store.rs` — SQLite, sesje, dzienne sumy i import.
- `src/tray.rs` — pasek menu macOS.
- `src/config.rs` — ustawienia, import preferencji Python.
- `src/export.rs` — eksport CSV/XLSX.

Nazwa aplikacji to Treadmill Wizard. Identyfikator macOS i katalog danych `Gymtek Rust` pozostają dotychczasowe, dzięki czemu ustawienia, historia i tożsamość uprawnień Bluetooth są zachowane.

`GYMTEK_SMOKE_QUIT=1` sprawdza wyjście przez ten sam kanał zdarzeń i identyfikator co pozycja menu „Zakończ”. Wyłącza automatyczne zamknięcie testowe po 3 s; test musi sam zakończyć się przez obsługę menu.
