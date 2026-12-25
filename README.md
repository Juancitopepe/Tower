# Build a Tower Rankings — Phase 1

This first prototype reads **one screenshot** of the All-time private-server leaderboard and creates a JSON file with OCR candidates.

## What it does

1. Opens a screenshot.
2. Lets you select the visible leaderboard area with the mouse.
3. Runs OCR on the selected area.
4. Groups detected text into rows.
5. Attempts to identify rank, username and bricks.
6. Saves the result to `ranking.json`.

**Important:** OCR results are candidates, not guaranteed truth. Check usernames and brick counts manually. This prototype does not connect to Roblox, scroll the board, or update data automatically.

## Requirements

- Windows 10/11
- Python 3.10 or 3.11 recommended
- A screenshot of the leaderboard

## Installation (Windows)

Open PowerShell in this repository folder and run:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If PowerShell blocks activation, run this once in the same terminal:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Then activate the environment again:

```powershell
.\.venv\Scripts\Activate.ps1
```

## Run

Put a screenshot in this folder, for example `captura.png`, then run:

```powershell
python main.py captura.png
```

A window will open. Drag a rectangle around the leaderboard rows and press **ENTER** to confirm. Press **ESC** to cancel.

The first run may take longer because the OCR engine may need to download its model.

The output will be saved as `ranking.json`.

You can choose another output filename:

```powershell
python main.py captura.png --output prueba.json
```

## Phase 1 success criteria

For now, success means that the program can detect the visible rows and produce a JSON file that we can inspect. We will improve the recognition based on the actual output before attempting the full Top 50.
