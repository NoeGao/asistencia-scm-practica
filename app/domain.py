from dataclasses import dataclass
from datetime import date, time
from enum import StrEnum
import re

class Status(StrEnum):
    PRESENTE = "PRESENTE"
    TARDANZA = "TARDANZA"
    AUSENTE = "AUSENTE"

class DomainError(Exception):
    status_code = 422
    code = "validation_error"

class NotFound(DomainError):
    status_code = 404
    code = "student_not_found"

class Duplicate(DomainError):
    status_code = 409
    code = "duplicate_record"

def validate_dni(value: str) -> str:
    value = value.strip()
    if not re.fullmatch(r"[0-9]{7,8}", value):
        raise DomainError("El DNI debe contener 7 u 8 dígitos, sin puntos.")
    return value

def validate_name(value: str) -> str:
    value = value.strip()
    if not 2 <= len(value) <= 100:
        raise DomainError("El nombre debe tener entre 2 y 100 caracteres.")
    return value

def validate_range(start: date, end: date, today: date):
    if start > end:
        raise DomainError("La fecha inicial debe ser anterior o igual a la final.")
    if end > today:
        raise DomainError("No se permiten fechas futuras.")
    if (end - start).days > 366:
        raise DomainError("El rango máximo es de 366 días.")

def arrival_status(arrival: time, entry: time) -> Status:
    return Status.TARDANZA if arrival > entry else Status.PRESENTE

@dataclass(frozen=True)
class Student:
    dni: str
    name: str
