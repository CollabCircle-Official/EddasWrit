# Edda's Writ desktop app

The desktop app is the primary player-facing distribution. It packages:

- the Next.js interface as a local static application;
- the Python game/API backend as a PyInstaller sidecar;
- per-user SQLite saves under the operating-system application data directory;
- optional local Ollama preflight and model setup.

The installer does not bundle model weights. On first launch, the app checks for Ollama and asks before downloading the configured model. If Ollama is unavailable, the game remains usable in deterministic offline rules mode.

## Build a Windows installer

Build prerequisites for maintainers:

- Node.js 22+
- Python 3.12+
- PyInstaller (`py -3 -m pip install pyinstaller`)
- Windows build environment

From this directory:

```powershell
npm install
npm run dist:win
```

The NSIS installer is written to `desktop/dist/`. Build output and backend binaries are ignored by Git.

## Development

```powershell
npm install
npm run dev
```

This builds the static frontend and launches the Electron shell with the source Python backend. For normal users, use the generated installer rather than the development command.

## Architecture boundary

Electron is only the desktop shell and process supervisor. The existing Python engine remains authoritative for game state, authorization, persistence, Ollama adapters, research traces and exports. The desktop frontend cannot authorize movement or mutate state directly.
