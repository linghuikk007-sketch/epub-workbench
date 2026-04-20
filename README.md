# EPUB Workbench

EPUB Workbench is a small local web app for turning `.epub` books into AI-friendly exports without losing chapter order or body text.

## What it does

- Upload an EPUB in the browser
- Extract chapters in spine order
- Preserve text content and structural headings
- Offer two output modes:
  - `Raw`: fidelity-first extraction
  - `Light cleanup`: removes obvious navigation noise and normalizes whitespace
- Preview chapters in the browser
- Export the full book as `Markdown`, `TXT`, or `JSON`

## Quick start

### macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 app.py
```

Then open `http://127.0.0.1:8000`.

### Windows

If Python 3 is already installed on your Windows machine, copy this project folder over and use:

- `setup_windows.bat` for first-time environment setup
- `start_windows.bat` for normal day-to-day launching

The Windows start script will:

- create `.venv` automatically if it does not exist
- install the required packages
- open the browser to `http://127.0.0.1:8000`
- run the local Flask server in the same window

If you prefer manual commands in `cmd.exe`, use:

```bat
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe app.py
```

## Notes

- This tool focuses on preserving textual content and chapter order, not recreating the exact visual layout of an ebook reader.
- Images are preserved as placeholders in exports so chapter flow stays intact.
- Uploaded files and parsed sessions are stored temporarily under `runtime/`.
- The current app is a local development server intended for personal desktop use.
