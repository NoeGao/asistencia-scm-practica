from django.conf import settings
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower


class Status(models.TextChoices):
    PRESENT = "presente", "Presente"
    LATE = "tardanza", "Tardanza"
    ABSENT = "ausente", "Ausente"


class Weekday(models.IntegerChoices):
    MONDAY = 1, "Lunes"
    TUESDAY = 2, "Martes"
    WEDNESDAY = 3, "Miércoles"
    THURSDAY = 4, "Jueves"
    FRIDAY = 5, "Viernes"
    SATURDAY = 6, "Sábado"
    SUNDAY = 7, "Domingo"


class NamedModel(models.Model):
    name = models.CharField(max_length=120)

    class Meta:
        abstract = True
        ordering = ("name",)

    def __str__(self):
        return self.name


class Subject(NamedModel):
    name = models.CharField(max_length=120, unique=True)


class Course(NamedModel):
    school_year = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ("-school_year", "name")
        constraints = [
            models.UniqueConstraint(
                Lower("name"), "school_year", name="course_name_per_year"
            ),
            models.CheckConstraint(
                condition=Q(school_year=0)
                | Q(school_year__range=(1900, 2200)),
                name="course_valid_year",
            ),
        ]

    def __str__(self):
        return (
            f"{self.name} · {self.school_year}"
            if self.school_year
            else self.name
        )


class Student(NamedModel):
    dni = models.CharField(max_length=8, primary_key=True)

    def __str__(self):
        return f"{self.name} · {self.dni}"


class Enrollment(models.Model):
    course = models.ForeignKey(Course, on_delete=models.PROTECT)
    student = models.ForeignKey(Student, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=("course", "student"), name="one_enrollment_per_course"
            ),
        ]


class Assignment(models.Model):
    course = models.ForeignKey(Course, on_delete=models.PROTECT)
    subject = models.ForeignKey(Subject, on_delete=models.PROTECT)
    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT
    )
    absence_limit = models.PositiveSmallIntegerField(default=5)
    legacy_students = models.ManyToManyField(Student, blank=True)

    class Meta:
        ordering = ("-course__school_year", "course__name", "subject__name")
        constraints = [
            models.UniqueConstraint(
                fields=("course", "subject"), name="one_subject_per_course"
            ),
            models.CheckConstraint(
                condition=Q(absence_limit__range=(1, 365)),
                name="valid_absence_limit",
            ),
        ]

    def __str__(self):
        return f"{self.course} · {self.subject}"


class Schedule(models.Model):
    assignment = models.ForeignKey(Assignment, on_delete=models.PROTECT)
    weekday = models.PositiveSmallIntegerField(choices=Weekday)
    starts_at = models.TimeField()
    ends_at = models.TimeField()

    class Meta:
        ordering = ("-assignment__course__school_year", "weekday", "starts_at")
        constraints = [
            models.UniqueConstraint(
                fields=("assignment", "weekday"), name="one_schedule_per_day"
            ),
            models.CheckConstraint(
                condition=Q(weekday__range=(1, 7)), name="valid_weekday"
            ),
            models.CheckConstraint(
                condition=Q(ends_at__gt=models.F("starts_at")),
                name="valid_hours",
            ),
        ]


class Attendance(models.Model):
    assignment = models.ForeignKey(Assignment, on_delete=models.PROTECT)
    student = models.ForeignKey(Student, on_delete=models.PROTECT)
    class_date = models.DateField()
    status = models.CharField(max_length=10, choices=Status)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL
    )

    class Meta:
        ordering = ("-class_date", "student_id")
        indexes = [models.Index(fields=("assignment", "class_date"))]
        constraints = [
            models.UniqueConstraint(
                fields=("assignment", "student", "class_date"),
                name="one_attendance_per_day",
            ),
            models.CheckConstraint(
                condition=Q(status__in=Status.values),
                name="valid_attendance_status",
            ),
        ]
