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

## Poprzednia wersja w Pythonie

Kod Gymtek Desktop v7 dla macOS znajduje się w katalogu głównym. Poniżej jest dokumentacja tej wersji.

Wersja eksperymentalna na bazie sprawdzonej v6. **Sterownik FTMS, odczyt rzeczywistych kroków, START/STOP i prędkość nie zostały zmienione**. Dodano obsługę paska menu na macOS.

## Co zobaczysz

W górnym pasku menu macOS (obok zegara/Wi‑Fi) pojawi się skrócony wskaźnik, np.:

`👟 350 · 0.22 km · 06:52`

- **350**: kroki z czujnika Gymtek (symbol ≈ oznacza szacunek, gdy brak danych czujnika);
- **0.22 km**: dystans szacowany na podstawie prędkości i czasu;
- **06:52**: czas treningu bieżni.

Kliknięcie wskaźnika rozwija menu: kroki, dystans, czas, prędkość; **▶ START**, **■ STOP**, **−/+ 0,1 km/h**, **Odblokuj sterowanie**, **Połącz**, **Rozłącz**, **Pokaż/Ukryj okno**, **Ustawienia**, **Zakończ**.

Przyciski szybkiego wyboru w oknie ustawiają wartość **2,0 / 2,5 / 3,0 km/h**. Kliknięcie **Ustaw tę prędkość** wysyła polecenie od razu, bez dodatkowego potwierdzenia. **START** korzysta z osobnej opcji **Prędkość START** w ustawieniach (domyślnie **1,0 km/h**), również przy uruchamianiu z paska menu. Ustawienie jest zapamiętywane; prędkość startowa jest ograniczana do zakresu obsługiwanego przez podłączoną bieżnię.

- Okno można ukryć przyciskiem **Do paska menu**, czerwonym przyciskiem zamknięcia lub minimalizacją. Bluetooth pracuje dalej, a liczniki nadal się aktualizują.
- Aby ponownie otworzyć okno, kliknij wskaźnik w pasku menu → **Pokaż główne okno**.
- Przyciski menu używają tych samych metod co okno programu. START i zmiana prędkości wymagają odblokowania. START dodatkowo wymaga potwierdzenia. STOP jest dostępny bez odblokowania po połączeniu.
- **Zakończ Gymtek Desktop** to osobna komenda — kończy proces i rozłącza Bluetooth (ale nie gwarantuje zatrzymania silnika).

**Bezpieczeństwo:** nie traktuj aplikacji jako awaryjnego STOP. Zatrzymanie z komputera wymaga sprawnego Bluetooth. Miej pod ręką fizyczny STOP i pilota. Początkowe testy menu START i zmiany prędkości wykonaj, kiedy na pasie nikogo nie ma.

## Instalacja

Mac z Python 3.14 (Homebrew) lub 3.10+:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

Wymagana dodatkowa biblioteka `pyobjc-framework-Cocoa` (zostanie zainstalowana automatycznie na Macu). Dzięki niej liczby są widoczne **bezpośrednio obok ikony w górnym pasku** — samo Qt domyślnie oferuje tylko małą ikonę. Jeśli biblioteka nie jest dostępna, aplikacja spróbuje przełączyć się na zwykłą ikonę Qt ze statystykami w rozwijanym menu.

`Instaluj.command` i `Uruchom.command` pozostają alternatywną metodą instalacji/uruchomienia.

## Uwagi do testu

Sprawdź kolejno:

1. Czy w górnym pasku pojawiają się **kroki + dystans + czas**, a dane aktualizują się podczas marszu.
2. Czy przycisk `Do paska menu` ukrywa okno, nie zrywając połączenia.
3. Czy możesz z menu zatrzymać bieżnię, a następnie **przy pustym pasie** odblokować sterowanie, uruchomić ponownie i zmienić prędkość.
4. Czy po `Pokaż główne okno` wraca cały dashboard.

**Ważne:** kod był sprawdzany statycznie oraz przez testy formatowania danych. Natywny pasek macOS i jego współpraca z PyQt6 wymagają testu na Twoim komputerze. Kopia v6 pozostaje bez zmian, żeby można było do niej wrócić.

Źródło ogólnej dokumentacji: https://developer.apple.com/documentation/appkit/nsstatusitem

## Historia treningów

Przycisk **Historia treningów** na górze okna otwiera listę sesji, ich szczegóły
oraz podsumowania: ten tydzień (od poniedziałku), ten miesiąc, ostatnie 30 dni
lub cała historia. Wykres przedstawia dzienny czas ruchu z maksymalnie 31 dni.
Podsumowania obejmują także sesje w toku i przerwane, według lokalnej daty rozpoczęcia.

Zapis zaczyna się automatycznie przy odebraniu prędkości powyżej 0,05 km/h,
również po uruchomieniu bieżni pilotem. Zatrzymanie kończy sesję; kolejny start
rozpoczyna nową. Rozłączenie, zamknięcie aplikacji lub przerwa w danych powyżej
10 sekund kończą zapis jako przerwany. Podłączenie w trakcie marszu zapisuje tylko
aktywność od momentu połączenia. Aplikacja rejestruje ruch pasa, nie obecność osoby.

Kroki z czujnika zapisują się jako przyrosty licznika. Przy braku czujnika są
szacowane z dystansu i długości kroku; takie dane są oznaczone symbolem ≈.
Dystans i średnia prędkość są szacowane. Czas ruchu nie obejmuje przerw w
telemetrii dłuższych niż 2,5 sekundy. Nie wyliczamy kalorii bez wiarygodnego pomiaru.

Baza `~/GymtekFTMS_logs/workouts.sqlite3` zapisuje się na bieżąco i pozostaje
na komputerze po wyłączeniu aplikacji. Po awarii ostatni zapis jest zachowany
jako sesja przerwana. Kopię bazy najlepiej wykonywać po zamknięciu aplikacji.
Dotychczasowe pliki diagnostyczne CSV nie są automatycznie importowane do historii.

## Język / Language

Aplikacja domyślnie uruchamia się po angielsku. W **Settings → Language** wybierz
**Polski** lub **English**, kliknij **Save / Zapisz**, a następnie zakończ aplikację
przez menu **Quit Gymtek Desktop / Zakończ Gymtek Desktop** i uruchom ją ponownie.
Samo zamknięcie okna ukrywa aplikację w pasku menu i nie zmienia języka.
Wybór jest zapamiętywany i nie zmienia danych treningów.

The app defaults to English. Select **English** or **Polski** in
**Settings → Language**, save, then quit and relaunch the app. Language changes
apply on the next launch; workouts and Bluetooth connections are not interrupted.
Translations are maintained in `translations.json` and loaded by `i18n.py`.

## Motywy / Themes

W **Settings → Theme / Ustawienia → Motyw** dostępne są:
- **Light / Jasny** — jasnoszare tło, białe karty, ciemny tekst i turkusowe akcenty.
- **Dark / Ciemny** — grafitowe tło i karty, jasny tekst oraz miętowe akcenty.
- **Original / Oryginalny** — dotychczasowy granatowo-miętowy wygląd (domyślny).
- **System / Systemowy** — automatyczny wybór jasnego lub ciemnego wyglądu według systemu,
  również po zmianie motywu systemowego podczas działania aplikacji.

Motyw jest zapamiętywany i stosowany od razu po zapisaniu ustawień, bez restartu.
Obejmuje główne okno, ustawienia, historię, diagnostykę i splash przy kolejnym starcie.

## Eksport historii

W historii treningów przyciski **Export CSV / Eksport CSV** i **Export XLS / Eksport XLS**
zapisują wszystkie sesje z aktualnie wybranego okresu. Aby zapisać wszystko, wybierz
**All history / Cała historia**. Eksport obejmuje także aktualny stan sesji w toku.

CSV używa UTF-8 z BOM i przecinka jako separatora. XLS to format Excel 97–2003;
wymaga pakietu `xlwt` z `requirements.txt`. Czas ruchu jest eksportowany w sekundach,
dystans w kilometrach, a daty zawierają lokalne przesunięcie strefy czasowej.
Pliki zawierają również źródło kroków, status, prędkości i nazwę bieżni.
Wykres pokazuje dzienny czas, dystans i kroki; przy wielu dniach przewija się poziomo.
