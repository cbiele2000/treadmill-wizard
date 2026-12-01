# Treadmill Wizard

[Polska wersja](README.pl.md)

Treadmill Wizard is a macOS app for tracking workouts and controlling a treadmill over Bluetooth. The dashboard shows today's totals alongside your current workout.

![Treadmill Wizard dashboard in demo mode](docs/treadmill-wizard-dashboard.png)

## Treadmill compatibility

The app was developed and tested with a Gymtek treadmill using the FitShow Bluetooth FTMS module. **Other treadmills that expose FTMS over Bluetooth Low Energy may also work.** Compatibility with other models has yet to be verified. Workout tracking requires the FTMS Treadmill Data characteristic. START, STOP and speed changes depend on which commands the treadmill supports through its FTMS Control Point.

## Download and install

Download `Treadmill-Wizard-1.0.0-macOS-arm64.dmg` from **Assets** on the [v1.0.0 release page](https://github.com/cbiele2000/treadmill-wizard/releases/tag/v1.0.0). This build is for Macs with Apple Silicon. Sign in to GitHub with an account that has access to the private repository.

Open the DMG in Finder and drag **Treadmill Wizard** onto **Applications**. See the release notes for guidance on opening the test build for the first time.

## Features

- **Live workout tracking.** See speed, steps, distance and moving time. The app records the workout automatically when it detects belt movement.
- **Treadmill controls.** Enable computer controls to start the treadmill, set a starting speed or adjust speed during a workout. STOP is available when the connection supports control.
- **Workout history and export.** Review this week, this month, the last 7 or 30 days, or all history. The chart shows daily moving time, distance and steps. Export the selected period to CSV or Excel (`.xlsx`).
- **macOS menu bar.** Choose up to three stats from today's totals or the current workout. Left-click to show or hide the window and right-click to open the controls menu.
- **Personal settings.** Set a daily step goal with a sound when you reach it. Choose English or Polish and a light, dark, original or system theme. You can also connect automatically and start with the window hidden.

## Build and connect

Install the Xcode Command Line Tools and Rust. From the root of your checkout, run:

```sh
cd rust
./scripts/build-macos.sh
open "dist/Treadmill Wizard.app"
```

Enter your treadmill's Bluetooth name in **Settings**, click **Connect treadmill** and grant Bluetooth access if prompted. Closing the main window hides the app. To exit, choose **Quit Treadmill Wizard** from the menu bar.

Workout history and settings are stored locally. The current release targets macOS.

[Build guide, data storage and tests](rust/README.md) · [MIT License](LICENSE.txt)
