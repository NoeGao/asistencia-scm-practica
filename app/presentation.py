import csv
import io
from datetime import date as Date
from pathlib import Path
from fastapi import FastAPI, Depends, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from app.application import AttendanceService
from app.config import Settings
from app.domain import DomainError, validate_dni
from app.infrastructure import SQLiteRepository

class StudentInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    dni: str
    name: str

class AttendanceInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    dni: str
    absent: bool = False
    date: Date | None = Field(default=None, strict=False)

def create_app(settings=None, clock=None):
    settings = settings or Settings.from_env()
    repository = SQLiteRepository(settings.database_url)
    service = AttendanceService(repository, settings, clock)
    app = FastAPI(title="Aula · Asistencia escolar", version="3.0.0")
    app.state.service = service

    def get_service():
        return service

    @app.exception_handler(DomainError)
    async def domain_error(request: Request, exc: DomainError):
        return JSONResponse(status_code=exc.status_code, content={"code": exc.code, "message": str(exc)})

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        return JSONResponse(status_code=422, content={"code": "invalid_request", "message": "Revisá los campos enviados y el formato de las fechas."})

    @app.get("/api/config", tags=["Configuración"])
    def config(s: AttendanceService = Depends(get_service)):
        return {"entry_time": settings.entry_time.strftime("%H:%M"), "timezone": settings.timezone, "today": s.clock().date()}

    @app.get("/api/students", tags=["Alumnos"])
    def students(s: AttendanceService = Depends(get_service)):
        return s.repository.students()

    @app.post("/api/students", status_code=201, tags=["Alumnos"])
    def add_student(data: StudentInput, s: AttendanceService = Depends(get_service)):
        return s.add_student(data.dni, data.name)

    @app.post("/api/attendance", status_code=201, tags=["Asistencia"])
    def register(data: AttendanceInput, s: AttendanceService = Depends(get_service)):
        return s.register(data.dni, data.absent, data.date)

    @app.get("/api/attendance", tags=["Asistencia"])
    def daily(day: Date | None = None, s: AttendanceService = Depends(get_service)):
        day = day or s.clock().date()
        return s.repository.records(day, day)

    @app.get("/api/reports/{dni}", tags=["Informes"])
    def report(dni: str, start: Date, end: Date, s: AttendanceService = Depends(get_service)):
        return s.report(dni, start, end)

    @app.get("/api/reports/{dni}/csv", tags=["Informes"], response_class=Response)
    def export(dni: str, start: Date, end: Date, s: AttendanceService = Depends(get_service)):
        report = s.report(dni, start, end)
        buffer = io.StringIO(newline="")
        writer = csv.writer(buffer)
        writer.writerow(["DNI", "Fecha", "Estado", "Entrada"])
        for row in report["records"]:
            writer.writerow([row["dni"], row["date"], row["status"], row["arrival"] or ""])
        writer.writerow([])
        writer.writerow(["Presentes", "Tardanzas", "Ausencias", "Porcentaje de asistencia"])
        writer.writerow([*report["totals"].values(), report["percentage"]])
        return Response("\ufeff" + buffer.getvalue(), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="asistencia-{validate_dni(dni)}.csv"'})

    app.mount("/", StaticFiles(directory=Path(__file__).resolve().parent.parent / "frontend", html=True), name="frontend")
    return app
