# KRPManager

A mod installer and manager for Kart Racing Pro on Windows, in the style of AC Content Manager and GPL GEM.

This is a fork of [ohyeah2389/KRPManager](https://github.com/ohyeah2389/KRPManager).

## Download

1. Get the latest zip from [Releases](https://github.com/AG-Monster/KRPManager/releases).
2. Extract the whole zip to a folder.
3. Run `KRPManager.exe`. Python is not needed.

Windows may warn you because the app is unsigned.

## Features

- Drag and drop to install `.zip`, `.pkz` and mod folders
- Sorts engines, karts, chassis, bodyworks, seats, templates, tyres, tracks and helmets into the right folders, where it can detect them
- Searchable lists of tracks, engines, karts, tyres, skins and helmets
- Preview pictures, including your own
- Removes mods that were installed through the app
- Deactivates and reactivates mods without deleting them
- Requirement checks for karts and engines
- Crash reports from Windows records and game logs
- Game settings and keyboard bindings editor, with a backup before each save
- Launches Kart Racing Pro and checks for new versions of KRPManager

## Using it

- Close Kart Racing Pro before installing or removing mods, or saving game settings.
- If a mod's type can't be detected (common with encrypted `.pkz` files), choose the type on the **Settings** page first.
- Set your Mods folder and game folder on the **Settings** page. The default Mods folder is `Documents\PiBoSo\Kart Racing Pro\Mods`.

## Known limits

- `.rar` files and loose `.pnt` paints can't be installed.
- Encrypted or packed files can't be read, so requirement checks may report "Not found" for content that exists.
- A crash report can't always tell which mod caused a crash.
- Force feedback, wheel and gamepad bindings, and some graphics options must be set in the game.

## Building from source

Install Python for Windows, then run `BUILD_EXE.bat`. It installs the libraries it needs and builds `KRPManager.exe`.

Before a release, set `APP_VERSION` in `updates.py` to match the release tag.

## Motivation

Kart Racing Pro is designed to be modified by its players, but has no built-in mod management. Mods are installed by placing files in a set folder structure, which can confuse new or less technical users. Updating or removing a mod can leave files behind when its parts are spread across several folders.

General tools such as JSGME and OvGME can manage mods, but they expect the user to already understand how a Kart Racing Pro mod is laid out.

## Roadmap

- [x] Scan for installed mods
- [x] Uninstall mods installed through the app
- [x] Deactivate mods without deleting them
- [x] Install `.zip` and `.pkz` mods with type detection
- [ ] Let the user name a mod when installing
- [ ] Detect and replace an older version of a mod
- [x] Edit profile settings
- [ ] Check installed mods for newer versions and update them
- [ ] Create single-player and multiplayer sessions

## License

GNU AGPL v3. See `LICENSE.txt`. The original project is by pl4sma2389, Slip Angle Modding and Development.
