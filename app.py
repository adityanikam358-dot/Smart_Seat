from flask import Flask, render_template, request, redirect, url_for, flash
import sqlite3
from pathlib import Path
from collections import defaultdict
import os

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "development-key")
DB_PATH = Path(__file__).with_name("seatsmart.db")


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    with get_db() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            roll_no TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            class_name TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS rooms (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            room_name TEXT NOT NULL UNIQUE,
            rows_count INTEGER NOT NULL CHECK(rows_count > 0),
            seats_per_row INTEGER NOT NULL CHECK(seats_per_row > 0)
        );

        CREATE TABLE IF NOT EXISTS allocations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL UNIQUE,
            room_id INTEGER NOT NULL,
            row_no INTEGER NOT NULL,
            seat_no INTEGER NOT NULL,
            FOREIGN KEY(student_id) REFERENCES students(id) ON DELETE CASCADE,
            FOREIGN KEY(room_id) REFERENCES rooms(id) ON DELETE CASCADE,
            UNIQUE(room_id, row_no, seat_no)
        );
        """)


@app.route("/")
def index():
    with get_db() as db:
        student_count = db.execute("SELECT COUNT(*) FROM students").fetchone()[0]
        room_count = db.execute("SELECT COUNT(*) FROM rooms").fetchone()[0]
        allocation_count = db.execute("SELECT COUNT(*) FROM allocations").fetchone()[0]
        students = db.execute("SELECT * FROM students ORDER BY class_name, roll_no LIMIT 5").fetchall()
        rooms = db.execute("""
            SELECT r.*, COUNT(a.id) AS used_seats
            FROM rooms r LEFT JOIN allocations a ON r.id = a.room_id
            GROUP BY r.id ORDER BY r.room_name
        """).fetchall()
    return render_template("index.html", student_count=student_count,
                           room_count=room_count, allocation_count=allocation_count,
                           students=students, rooms=rooms)


@app.route("/students", methods=["GET", "POST"])
def students():
    if request.method == "POST":
        roll_no = request.form.get("roll_no", "").strip()
        name = request.form.get("name", "").strip()
        class_name = request.form.get("class_name", "").strip()
        if not all([roll_no, name, class_name]):
            flash("Please fill in all student fields.", "error")
        else:
            try:
                with get_db() as db:
                    db.execute("INSERT INTO students (roll_no, name, class_name) VALUES (?, ?, ?)",
                               (roll_no, name, class_name))
                    
                    db.execute("DELETE FROM allocations")
                flash("Student added. Generate seating again to update the plan.", "success")
            except sqlite3.IntegrityError:
                flash("That roll number already exists. Use a unique roll number.", "error")
        return redirect(url_for("students"))

    with get_db() as db:
        student_rows = db.execute("SELECT * FROM students ORDER BY class_name, roll_no").fetchall()
    return render_template("students.html", students=student_rows)


@app.post("/students/<int:student_id>/delete")
def delete_student(student_id):
    with get_db() as db:
        db.execute("DELETE FROM students WHERE id = ?", (student_id,))
        db.execute("DELETE FROM allocations")
    flash("Student deleted. Generate seating again to refresh the plan.", "success")
    return redirect(url_for("students"))


@app.route("/rooms", methods=["GET", "POST"])
def rooms():
    if request.method == "POST":
        room_name = request.form.get("room_name", "").strip()
        try:
            rows_count = int(request.form.get("rows_count", "0"))
            seats_per_row = int(request.form.get("seats_per_row", "0"))
        except ValueError:
            rows_count, seats_per_row = 0, 0

        if not room_name or rows_count < 1 or seats_per_row < 1:
            flash("Enter a room name and positive row/seat counts.", "error")
        else:
            try:
                with get_db() as db:
                    db.execute("INSERT INTO rooms (room_name, rows_count, seats_per_row) VALUES (?, ?, ?)",
                               (room_name, rows_count, seats_per_row))
                    db.execute("DELETE FROM allocations")
                flash("Room added. Generate seating to update the plan.", "success")
            except sqlite3.IntegrityError:
                flash("That room name already exists.", "error")
        return redirect(url_for("rooms"))

    with get_db() as db:
        room_rows = db.execute("""
            SELECT r.*, COUNT(a.id) AS used_seats
            FROM rooms r LEFT JOIN allocations a ON r.id = a.room_id
            GROUP BY r.id ORDER BY r.room_name
        """).fetchall()
    return render_template("rooms.html", rooms=room_rows)


@app.post("/rooms/<int:room_id>/delete")
def delete_room(room_id):
    with get_db() as db:
        db.execute("DELETE FROM rooms WHERE id = ?", (room_id,))
        db.execute("DELETE FROM allocations")
    flash("Room deleted. Generate seating again to refresh the plan.", "success")
    return redirect(url_for("rooms"))


def build_seating(students, rooms):
    """Greedy seating: prefer a seat whose left and front neighbors are not in the same class."""
    seats = []
    for room in rooms:
        for row_no in range(1, room["rows_count"] + 1):
            for seat_no in range(1, room["seats_per_row"] + 1):
                seats.append({
                    "room_id": room["id"], "room_name": room["room_name"],
                    "row_no": row_no, "seat_no": seat_no
                })

    if len(students) > len(seats):
        return None, len(seats)

 
    students = sorted(students, key=lambda s: (s["class_name"].casefold(), s["roll_no"].casefold()))
    occupied = {}
    allocations = []

    for student in students:
        best_index = None
        best_score = None
        for index, seat in enumerate(seats):
            key = (seat["room_id"], seat["row_no"], seat["seat_no"])
            if key in occupied:
                continue

            cls = student["class_name"]
            score = 0

            for dr, dc in [(0, -1), (0, 1), (-1, 0), (1, 0)]:
                neighbor_key = (seat["room_id"], seat["row_no"] + dr, seat["seat_no"] + dc)
                neighbor = occupied.get(neighbor_key)
                if neighbor and neighbor["class_name"].casefold() == cls.casefold():
                    score += 10
           
            same_room = sum(1 for a in allocations
                            if a["room_id"] == seat["room_id"]
                            and a["class_name"].casefold() == cls.casefold())
            score += same_room
            if best_score is None or score < best_score:
                best_score, best_index = score, index
                if score == 0:
                    break

        seat = seats.pop(best_index)
        key = (seat["room_id"], seat["row_no"], seat["seat_no"])
        occupied[key] = {"class_name": student["class_name"]}
        allocations.append({
            "student_id": student["id"], "room_id": seat["room_id"],
            "row_no": seat["row_no"], "seat_no": seat["seat_no"],
            "class_name": student["class_name"]
        })

    return allocations, len(occupied)


@app.post("/generate")
def generate():
    with get_db() as db:
        student_rows = db.execute("SELECT * FROM students").fetchall()
        room_rows = db.execute("SELECT * FROM rooms ORDER BY room_name").fetchall()

        if not student_rows:
            flash("Add students before generating seating.", "error")
            return redirect(url_for("index"))
        if not room_rows:
            flash("Add at least one exam room first.", "error")
            return redirect(url_for("index"))

        allocations, total_seats = build_seating(student_rows, room_rows)
        if allocations is None:
            flash(f"Not enough seats: {len(student_rows)} students but only {total_seats} seats. Add rooms or increase capacity.", "error")
            return redirect(url_for("index"))

        db.execute("DELETE FROM allocations")
        db.executemany("""
            INSERT INTO allocations (student_id, room_id, row_no, seat_no)
            VALUES (?, ?, ?, ?)
        """, [(a["student_id"], a["room_id"], a["row_no"], a["seat_no"]) for a in allocations])

    flash(f"Seating generated for {len(allocations)} students.", "success")
    return redirect(url_for("seating"))


@app.route("/seating")
def seating():
    with get_db() as db:
        rooms_rows = db.execute("SELECT * FROM rooms ORDER BY room_name").fetchall()
        all_rows = db.execute("""
            SELECT a.room_id, a.row_no, a.seat_no, s.roll_no, s.name, s.class_name, r.room_name
            FROM allocations a
            JOIN students s ON s.id = a.student_id
            JOIN rooms r ON r.id = a.room_id
            ORDER BY r.room_name, a.row_no, a.seat_no
        """).fetchall()

    grouped = defaultdict(list)
    for row in all_rows:
        grouped[row["room_id"]].append(dict(row))

    plans = []
    for room in rooms_rows:
        room_seats = grouped.get(room["id"], [])
        by_position = {(s["row_no"], s["seat_no"]): s for s in room_seats}
        rows = []
        for row_no in range(1, room["rows_count"] + 1):
            rows.append([by_position.get((row_no, seat_no)) for seat_no in range(1, room["seats_per_row"] + 1)])
        plans.append({"room": room, "rows": rows, "assigned": len(room_seats)})

    return render_template("seating.html", plans=plans, total_allocated=len(all_rows))


@app.post("/seating/clear")
def clear_seating():
    with get_db() as db:
        db.execute("DELETE FROM allocations")
    flash("Seating plan cleared.", "success")
    return redirect(url_for("seating"))


# Initialize database when the application starts
init_db()

if __name__ == "__main__":
    app.run(debug=False)
