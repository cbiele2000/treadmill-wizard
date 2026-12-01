# Treadmill Wizard na macOS

Instrukcja kompilacji, podłączenia bieżni i testowania aplikacji. [Opis funkcji](../README.md) znajduje się na stronie głównej repozytorium. Treadmill Wizard korzysta z Rust, egui/eframe, CoreBluetooth i SQLite.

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

   Możesz skopiować `dist/Treadmill Wizard.app` do katalogu Aplikacje. Skrypt buduje paczkę dla architektury Maca, na którym jest uruchamiany.

## Pierwsze połączenie

Zamknij FitShow, jeśli jest połączony z bieżnią. W ustawieniach sprawdź nazwę bieżni (domyślnie `FS-23AC47`), zaznacz sterowanie z komputera, połącz urządzenie i wybierz prędkość START. Nie pojawia się dodatkowy dialog potwierdzania START.

Przy pierwszej próbie połączenia macOS może zapytać o Bluetooth. Zezwól aplikacji Treadmill Wizard. Jeśli odmówisz, zmień zgodę w Ustawienia systemowe → Prywatność i ochrona → Bluetooth. Uruchamianie przez `.app` zapewnia właściwy identyfikator i deklarację uprawnienia; `cargo run` jest przeznaczone głównie do rozwoju i może przypisać zgodę Terminalowi.

## Dane lokalne

Treadmill Wizard zapisuje dane w tym katalogu:


```text
~/Library/Application Support/Gymtek Rust/
    settings.json
    workouts.sqlite3
    gymtek.log
    telemetry-*.csv
```

Opcjonalny `GYMTEK_DATA_DIR=/pełna/ścieżka` wskazuje inny katalog danych i wyłącza automatyczny import. Blokada pliku zapobiega uruchomieniu dwóch instancji na tej samej bazie.

### Import danych z Gymtek Desktop

Jeśli na Macu zostały dane Gymtek Desktop, przy pierwszym uruchomieniu Treadmill Wizard może skopiować bazę `~/GymtekFTMS_logs/workouts.sqlite3` i odczytać ustawienia z `~/Library/Preferences/com.gymtekftms.GymtekDesktop.plist`. Przed importem zamknij Gymtek Desktop, aby zakończył zapis sesji. Zaimportowane dane są odtąd zapisywane w katalogu Treadmill Wizard.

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

Testy obejmują kontrast palet, przełączanie motywów i reakcję na zmianę motywu systemu, zapis wszystkich opcji, a także rzeczywiste przykłady pakietów FTMS, kroki uzupełniające, brakujące dane, sesje START/STOP, reset licznika, północ, import historii, ustawienia, CSV/XLSX oraz sekwencję potwierdzeń FTMS. Testy nie zastępują próby z fizyczną bieżnią; sterowanie silnikiem w nowej implementacji wymaga jeszcze takiego sprawdzenia.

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
- `src/config.rs` — ustawienia i import preferencji Gymtek Desktop.
- `src/export.rs` — eksport CSV/XLSX.

Nazwa aplikacji to Treadmill Wizard. Identyfikator macOS i katalog danych `Gymtek Rust` pozostają dotychczasowe, dzięki czemu ustawienia, historia i tożsamość uprawnień Bluetooth są zachowane.

`GYMTEK_SMOKE_QUIT=1` sprawdza wyjście przez ten sam kanał zdarzeń i identyfikator co pozycja menu „Zakończ”. Wyłącza automatyczne zamknięcie testowe po 3 s; test musi sam zakończyć się przez obsługę menu.
