import sqlite3
from contextlib import contextmanager, closing
from app.domain import Duplicate, Student

class SQLiteRepository:
    def __init__(self, url: str):
        if not url.startswith("sqlite:///"):
            raise ValueError("DATABASE_URL debe usar sqlite:///")
        self.path = url.removeprefix("sqlite:///")
        with self.connection() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS students (
                    dni TEXT PRIMARY KEY, name TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS attendance (
                    id INTEGER PRIMARY KEY, dni TEXT NOT NULL REFERENCES students(dni),
                    date TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN ('PRESENTE','TARDANZA','AUSENTE')),
                    arrival TEXT, UNIQUE(dni, date)
                );
            """)

    @contextmanager
    def connection(self):
        with closing(sqlite3.connect(self.path, timeout=10)) as conn, conn:
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON")
            yield conn

    def student(self, dni):
        with self.connection() as conn:
            row = conn.execute("SELECT * FROM students WHERE dni=?", (dni,)).fetchone()
            return Student(**dict(row)) if row else None

    def students(self):
        with self.connection() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM students ORDER BY name")]

    def add_student(self, student):
        try:
            with self.connection() as conn:
                conn.execute("INSERT INTO students VALUES (?, ?)", (student.dni, student.name))
        except sqlite3.IntegrityError as exc:
            raise Duplicate("Ya existe un alumno con ese DNI.") from exc

    def record(self, dni, day, status, arrival):
        try:
            with self.connection() as conn:
                conn.execute("INSERT INTO attendance(dni,date,status,arrival) VALUES (?,?,?,?)",
                             (dni, day.isoformat(), status.value, arrival))
        except sqlite3.IntegrityError as exc:
            raise Duplicate("El alumno ya tiene un registro para esta fecha.") from exc
        return dict(dni=dni, date=day.isoformat(), status=status.value, arrival=arrival)

    def records(self, start, end, dni=None):
        query = """SELECT a.*, s.name FROM attendance a JOIN students s ON a.dni=s.dni
                   WHERE a.date BETWEEN ? AND ?"""
        params = [start.isoformat(), end.isoformat()]
        if dni:
            query += " AND a.dni=?"
            params.append(dni)
        with self.connection() as conn:
            return [dict(r) for r in conn.execute(query + " ORDER BY a.date DESC, s.name", params)]
