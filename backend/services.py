from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Count, Q

from .models import (
    Assignment,
    Attendance,
    Enrollment,
    Schedule,
    Status,
    Student,
)


def assignments_for(user):
    assignments = Assignment.objects.select_related(
        "course", "subject", "teacher"
    )
    if user.is_staff:
        return assignments
    return assignments.filter(teacher=user)


@transaction.atomic
def enroll(course, dni, name):
    student, _ = Student.objects.get_or_create(
        dni=dni, defaults={"name": name}
    )
    if student.name != name:
        raise ValidationError("Ese DNI ya está asociado a otro nombre.")
    _, created = Enrollment.objects.get_or_create(
        course=course, student=student
    )
    if not created:
        raise ValidationError("El alumno ya está inscripto en el curso.")


@transaction.atomic
def schedule(assignment, weekday, starts_at, ends_at):
    if ends_at <= starts_at:
        raise ValidationError(
            "La hora de fin debe ser posterior a la de inicio."
        )
    same_shift = Schedule.objects.filter(
        weekday=weekday,
        assignment__course__school_year=assignment.course.school_year,
    )
    if same_shift.filter(assignment=assignment).exists():
        raise ValidationError("La materia ya tiene un horario ese día.")
    overlap = same_shift.filter(starts_at__lt=ends_at, ends_at__gt=starts_at)
    if overlap.filter(
        Q(assignment__teacher=assignment.teacher)
        | Q(assignment__course=assignment.course)
    ).exists():
        raise ValidationError(
            "El horario se superpone con otro del docente o del curso."
        )
    Schedule.objects.create(
        assignment=assignment,
        weekday=weekday,
        starts_at=starts_at,
        ends_at=ends_at,
    )


@transaction.atomic
def record(assignment, dni, class_date, status, replace, user):
    if class_date.year != assignment.course.school_year:
        raise ValidationError(
            "La fecha debe pertenecer al ciclo lectivo del curso."
        )
    if not Enrollment.objects.filter(
        course=assignment.course, student_id=dni
    ).exists():
        raise ValidationError("El alumno no está inscripto en el curso.")
    key = {
        "assignment": assignment,
        "student_id": dni,
        "class_date": class_date,
    }
    values = {"status": status, "recorded_by": user}
    if replace:
        if not Attendance.objects.filter(**key).update(**values):
            raise ValidationError(
                "No hay un registro para corregir en esa fecha."
            )
        return
    _, created = Attendance.objects.get_or_create(**key, defaults=values)
    if not created:
        raise ValidationError(
            "Ya existe un registro para ese día. Usá la opción de corrección."
        )


def absence_state(count, limit):
    if count > limit:
        return "Límite superado"
    if count == limit:
        return "Límite alcanzado"
    return "Dentro del límite"


@transaction.atomic
def report(assignment, dni=None, start=None, end=None):
    if start and end and start > end:
        raise ValidationError(
            "La fecha inicial debe ser anterior o igual a la final."
        )
    roster = (
        Student.objects.filter(enrollment__course=assignment.course)
        if assignment.course.school_year
        else assignment.legacy_students.all()
    )
    student = None
    if dni:
        student = roster.filter(pk=dni).first()
        if student is None:
            raise ValidationError(
                "El alumno no está inscripto en esta asignación."
            )

    all_records = Attendance.objects.filter(assignment=assignment)
    absences = all_records.filter(status=Status.ABSENT)
    if student:
        all_records = all_records.filter(student=student)
        absences = absences.filter(student=student)
    period = all_records
    if start:
        period = period.filter(class_date__gte=start)
    if end:
        period = period.filter(class_date__lte=end)
    summary = period.aggregate(
        **{
            status.value: Count("id", filter=Q(status=status))
            for status in Status
        }
    )
    limit = Assignment.objects.values_list("absence_limit", flat=True).get(
        pk=assignment.pk
    )
    groups = (
        absences.order_by().values("student_id").annotate(count=Count("id"))
    )
    counts = [row["count"] for row in groups]
    cycle_absences = sum(counts)
    return {
        "assignment": assignment,
        "student": student,
        "counts": summary,
        "rows": list(period) if student else [],
        "limit": limit,
        "students": roster.count(),
        "reached": counts.count(limit),
        "exceeded": sum(count > limit for count in counts),
        "cycle_absences": cycle_absences,
        "state": absence_state(cycle_absences, limit),
    }
