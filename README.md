# PC Modding Toolkit

Windows utility for collecting research material for The Planet Crafter modding.

## MVP 0.1.0
- Detects Steam installation using appmanifest_1284190.acf and Steam libraryfolders.vdf.
- Manual game-folder selection.
- Screenshot library with categories and per-image notes.
- Optional global hotkey Ctrl+Shift+F9. Press Win+Shift+S, copy/capture a region to clipboard, then use the hotkey to save it.
- Collects an allowlist of game DLLs and Steam manifest, plus optional BepInEx/Player logs.
- Exports category-specific ZIP packages with SHA-256 manifest.

## Run
Requires Python 3.12:
```bat
py -3.12 -m pip install -r requirements.txt
py -3.12 -m pctoolkit.app
```

## Build
Run build.bat. Output: dist/PCModdingToolkit/PCModdingToolkit.exe

## Local data
%LOCALAPPDATA%\\PCModdingToolkit\\Library

The tool does not modify game files and does not collect saves, Steam credentials, browser data, or the entire game directory.

## Storage policy
GitHub stores source, documentation, workflows and small text manifests. Screenshots, DLLs, logs and exported ZIPs stay local and are not committed.
