# SeatSmart — Automatic Exam Seating

A beginner-friendly Flask project using Python, HTML, CSS, JavaScript and SQLite.

## Requirements
- Python 3.10 or newer
- pip
- A browser

## Setup (Windows PowerShell)
1. Extract the ZIP file.
2. Open the `seatsmart_project` folder in VS Code.
3. Open Terminal in that folder.
4. Create a virtual environment:
   ```powershell
   py -m venv venv
   ```
5. Activate it:
   ```powershell
   .\venv\Scripts\Activate.ps1
   ```
   If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in that terminal, then activate again.
6. Install Flask:
   ```powershell
   python -m pip install -r requirements.txt
   ```
7. Run:
   ```powershell
   python app.py
   ```
8. Open `http://127.0.0.1:5000` in your browser.

The SQLite database `seatsmart.db` is created automatically when the app starts.

## Suggested test
1. Add students with unique roll numbers. Use multiple class names (for example, FYBSc and FYBCom).
2. Add a room with 4 rows and 5 seats per row (20 seats).
3. Click **Generate seating** from the dashboard.
4. Open the seating plan and print it.

## Notes
- The generator checks room capacity and refuses to generate if there are too few seats.
- Same-class students are discouraged from sitting next to each other, but the greedy algorithm is a heuristic; some class conflicts may remain, especially with uneven class sizes or limited seats.
- This is a learning/portfolio project. Before production use, add authentication, CSRF protection, stronger validation, backups and tests.
