# Treadmill Wizard on macOS

This guide covers building, connecting and testing the app. See the [main README](../README.md) for features and treadmill compatibility. Treadmill Wizard uses Rust, egui/eframe, CoreBluetooth and SQLite.

## Build on macOS

1. Install the Xcode Command Line Tools if needed:

   ```sh
   xcode-select --install
   ```

2. Install Rust and Cargo using the [official Rust installer](https://rust-lang.org/install). Open a new shell or load the Cargo environment and check the installation:

   ```sh
   source "$HOME/.cargo/env"
   cargo --version
   ```

3. From the root of the checkout, build the app:

   ```sh
   cd rust
   ./scripts/build-macos.sh
   ```

   The script uses `Cargo.lock` via `--locked` and builds for the Mac's architecture. The first build downloads dependencies.

4. Open the app or copy it to Applications:

   ```sh
   open "dist/Treadmill Wizard.app"
   ```

## First connection

Close FitShow if it is connected to the treadmill. In **Settings**, check the Bluetooth name (the default is `FS-23AC47`), then connect. Enable computer controls and choose a starting speed if you want to control the treadmill from the app. START runs without a confirmation dialog.

If macOS asks for Bluetooth access, allow Treadmill Wizard. You can change this later in **System Settings → Privacy & Security → Bluetooth**. The `.app` bundle declares the Bluetooth permission under its own identifier. A development run via `cargo run` may attribute the permission to Terminal.

## Local data

Treadmill Wizard stores data here:

```text
~/Library/Application Support/Gymtek Rust/
    settings.json
    workouts.sqlite3
    gymtek.log
    telemetry-*.csv
```

Set `GYMTEK_DATA_DIR=/absolute/path` to use a different data directory and skip automatic import. A lock file prevents two app instances from using the same data directory.

### Import from Gymtek Desktop

With the default data directory, Treadmill Wizard can copy the existing `~/GymtekFTMS_logs/workouts.sqlite3` database and read preferences from `~/Library/Preferences/com.gymtekftms.GymtekDesktop.plist` during initial setup. Close Gymtek Desktop before importing so it can finish saving the workout. Treadmill Wizard stores subsequent changes in its own data directory.

## Development and testing

Run these commands from `rust/`:

```sh
cargo test --locked
cargo run --locked -- --demo
cargo run --locked -- --smoke-test
```

Demo and smoke-test modes use temporary data and skip Bluetooth. Demo mode shows sample workouts. Smoke-test mode opens the window for about three seconds and exits.

```sh
rustup component add rustfmt clippy
cargo fmt --check
cargo clippy --locked --all-targets -- -D warnings
GYMTEK_SMOKE_MINIMIZED=1 cargo run --locked -- --smoke-test
GYMTEK_SMOKE_QUIT=1 GYMTEK_SMOKE_MINIMIZED=1 cargo run --locked -- --smoke-test
GYMTEK_PREVIEW_THEME=light GYMTEK_PREVIEW=history cargo run --locked -- --smoke-test --demo
GYMTEK_PREVIEW_THEME=original GYMTEK_PREVIEW_LANGUAGE=pl GYMTEK_PREVIEW=settings cargo run --locked -- --smoke-test --demo
```

`GYMTEK_SMOKE_QUIT=1` exercises the Quit menu action through its regular event channel. The three-second automatic exit is disabled for this test.

Tests cover theme contrast and switching, settings, captured FTMS packets, missing data, workout boundaries, counter resets, midnight rollover, history import, CSV and XLSX export, and FTMS command acknowledgements. Verify control behavior with the physical treadmill when testing a new model.

## Packaging and platform support

`build-macos.sh` creates `dist/Treadmill Wizard.app` with its icon and Bluetooth permission declaration, and applies an ad hoc signature. For distribution with Developer ID and Apple notarization, use a separate signing and notarization workflow.

This release targets macOS. Use the physical emergency stop when needed. Disconnecting or quitting the app does not stop the belt.

## Source layout

- `src/app.rs` — user interface and app logic
- `src/design.rs` — fonts, themes and number formatting
- `src/ble.rs` — CoreBluetooth connection, notifications and diagnostics
- `src/control.rs` — FTMS command queue, acknowledgements and startup
- `src/ftms.rs` — FTMS decoding and distance estimation
- `src/store.rs` — SQLite, workouts, daily totals and import
- `src/tray.rs` — macOS menu bar
- `src/config.rs` — settings and Gymtek Desktop preferences import
- `src/export.rs` — CSV and XLSX export
