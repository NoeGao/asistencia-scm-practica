from datetime import datetime
from typing import Protocol
from zoneinfo import ZoneInfo
from app.domain import (Student, Status, NotFound, DomainError, validate_dni, validate_name,
                        validate_range, arrival_status)

class Repository(Protocol):
    def student(self, dni: str): ...
    def students(self): ...
    def add_student(self, student: Student): ...
    def record(self, dni, day, status, arrival): ...
    def records(self, start, end, dni=None): ...

class AttendanceService:
    def __init__(self, repository: Repository, settings, clock=None):
        self.repository = repository
        self.settings = settings
        self.clock = clock or (lambda: datetime.now(ZoneInfo(settings.timezone)))

    def find_student(self, dni):
        dni = validate_dni(dni)
        student = self.repository.student(dni)
        if student is None:
            raise NotFound("No existe un alumno con ese DNI. Registralo en Alumnos.")
        return student

    def add_student(self, dni, name):
        student = Student(validate_dni(dni), validate_name(name))
        self.repository.add_student(student)
        return student

    def register(self, dni, absent=False, day=None):
        student = self.find_student(dni)
        now = self.clock()
        day = day or now.date()
        validate_range(day, day, now.date())
        if not absent and day != now.date():
            raise DomainError("Las entradas se registran únicamente para el día actual.")
        status = Status.AUSENTE if absent else arrival_status(now.time(), self.settings.entry_time)
        return self.repository.record(student.dni, day, status,
                                      None if absent else now.isoformat(timespec="seconds"))

    def report(self, dni, start, end):
        student = self.find_student(dni)
        validate_range(start, end, self.clock().date())
        records = self.repository.records(start, end, student.dni)
        totals = {status.value: sum(r["status"] == status.value for r in records) for status in Status}
        total = len(records)
        percentage = round(100 * (totals["PRESENTE"] + totals["TARDANZA"]) / total, 1) if total else 0
        return dict(student=student, records=records, totals=totals, total=total, percentage=percentage)
