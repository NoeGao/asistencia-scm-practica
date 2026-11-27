import os
import sqlite3
import subprocess
import sys
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

import bcrypt
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import Client, SimpleTestCase, TestCase
from django.urls import reverse

from .forms import ReportForm, dni_field
from .models import (
    Assignment,
    Attendance,
    Course,
    Enrollment,
    Schedule,
    Status,
    Subject,
)
from .services import absence_state, enroll


class RulesTests(SimpleTestCase):
    def test_absence_limits(self):
        self.assertEqual(absence_state(4, 5), "Dentro del límite")
        self.assertEqual(absence_state(5, 5), "Límite alcanzado")
        self.assertEqual(absence_state(6, 5), "Límite superado")

    def test_dni_validation_preserves_zeroes(self):
        field = dni_field()
        self.assertEqual(field.clean("01234567"), "01234567")
        for value in ("12.345.678", "1234", "１２３４５６７８"):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                field.clean(value)


class WorkspaceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        account = get_user_model()
        cls.admin = account.objects.create_user(
            "admin", password="Demo-admin-2026", is_staff=True
        )
        cls.teacher = account.objects.create_user(
            "maria", password="Demo-maria-2026"
        )
        cls.other = account.objects.create_user(
            "jose", password="Demo-jose-2026"
        )
        cls.course = Course.objects.create(name="3.º A", school_year=2026)
        cls.second_course = Course.objects.create(
            name="3.º B", school_year=2026
        )
        cls.subject = Subject.objects.create(name="Matemática")
        cls.assignment = Assignment.objects.create(
            course=cls.course,
            subject=cls.subject,
            teacher=cls.teacher,
            absence_limit=2,
        )
        cls.other_assignment = Assignment.objects.create(
            course=cls.second_course, subject=cls.subject, teacher=cls.other
        )
        enroll(cls.course, "01234567", "Ana Núñez")

    def post(self, action, **values):
        return self.client.post(
            reverse("operate", args=[action]),
            {f"{action}-{key}": value for key, value in values.items()},
        )

    def test_session_roles_and_logout(self):
        self.assertRedirects(self.client.get("/"), "/ingresar/?next=/")
        self.client.post(
            "/ingresar/", {"username": "maria", "password": "incorrecta"}
        )
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertRedirects(
            self.client.post(
                "/ingresar/",
                {"username": "MARIA", "password": "Demo-maria-2026"},
            ),
            "/",
        )
        other_session = Client()
        self.assertTrue(
            other_session.login(username="jose", password="Demo-jose-2026")
        )
        teacher_page = self.client.get("/")
        self.assertContains(teacher_page, "3.º A")
        self.assertNotContains(teacher_page, "3.º B")
        self.assertContains(other_session.get("/"), "3.º B")
        self.assertEqual(
            self.post(
                "course", name="Restringido", school_year=2026
            ).status_code,
            403,
        )
        self.assertEqual(self.client.get("/salir/").status_code, 405)
        self.assertRedirects(self.client.post("/salir/"), "/ingresar/")
        self.assertEqual(other_session.get("/").status_code, 200)

    def test_post_requires_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.admin)
        values = {"course-name": "4.º A", "course-school_year": 2026}
        url = reverse("operate", args=["course"])
        self.assertEqual(client.post(url, values).status_code, 403)
        client.get("/")
        token = client.cookies["csrftoken"].value
        self.assertEqual(
            client.post(url, values, HTTP_X_CSRFTOKEN=token).status_code, 302
        )

    def test_academic_creation_and_validation(self):
        self.client.force_login(self.admin)
        self.assertEqual(
            self.post("course", name="3.º a", school_year=2026).status_code,
            400,
        )
        self.assertEqual(
            self.post("course", name="4.º A", school_year=2027).status_code,
            302,
        )
        self.assertEqual(self.post("subject", name="Álgebra").status_code, 302)
        self.assertEqual(
            self.post(
                "teacher",
                username="docente-nuevo",
                first_name="María Gómez",
                password1="Demo-docente-2026",
                password2="Demo-docente-2026",
            ).status_code,
            302,
        )
        account = get_user_model().objects.get(username="docente-nuevo")
        self.assertFalse(account.is_staff)
        self.assertTrue(account.check_password("Demo-docente-2026"))
        self.assertEqual(
            self.post(
                "enroll",
                course=self.course.pk,
                dni="01234567",
                name="Otra persona",
            ).status_code,
            400,
        )
        self.assertEqual(
            self.post(
                "enroll",
                course=self.second_course.pk,
                dni="01234567",
                name="Ana Núñez",
            ).status_code,
            302,
        )
        self.assertTrue(
            Enrollment.objects.filter(
                course=self.second_course, student_id="01234567"
            ).exists()
        )
        algebra = Subject.objects.get(name="Álgebra")
        self.assertEqual(
            self.post(
                "assignment",
                course=self.course.pk,
                subject=algebra.pk,
                teacher=account.pk,
                absence_limit=4,
            ).status_code,
            302,
        )

    def test_schedule_ranges_and_overlaps(self):
        self.client.force_login(self.admin)
        first = {
            "assignment": self.assignment.pk,
            "weekday": 1,
            "starts_at": "08:00",
            "ends_at": "09:00",
        }
        self.assertEqual(
            self.post("schedule", **{**first, "ends_at": "07:00"}).status_code,
            400,
        )
        self.assertEqual(self.post("schedule", **first).status_code, 302)
        self.assertEqual(self.post("schedule", **first).status_code, 400)
        subject = Subject.objects.create(name="Historia")
        same_teacher = Assignment.objects.create(
            course=self.second_course, subject=subject, teacher=self.teacher
        )
        self.assertEqual(
            self.post(
                "schedule", **{**first, "assignment": same_teacher.pk}
            ).status_code,
            400,
        )
        self.assertEqual(
            self.post(
                "schedule",
                assignment=same_teacher.pk,
                weekday=1,
                starts_at="09:00",
                ends_at="10:00",
            ).status_code,
            302,
        )
        self.assertEqual(Schedule.objects.count(), 2)

    def test_attendance_registration_scope_and_correction(self):
        self.client.force_login(self.other)
        values = {
            "assignment": self.assignment.pk,
            "dni": "01234567",
            "class_date": "2026-04-05",
            "status": Status.ABSENT,
        }
        self.assertEqual(self.post("record", **values).status_code, 400)
        self.client.force_login(self.teacher)
        self.assertEqual(
            self.post(
                "record", **{**values, "class_date": "2027-04-05"}
            ).status_code,
            400,
        )
        self.assertEqual(
            self.post("record", **{**values, "dni": "12345678"}).status_code,
            400,
        )
        self.assertEqual(
            self.post("record", **values, replace="on").status_code, 400
        )
        self.assertEqual(self.post("record", **values).status_code, 302)
        self.assertEqual(self.post("record", **values).status_code, 400)
        self.assertEqual(
            self.post(
                "record", **{**values, "status": Status.PRESENT}, replace="on"
            ).status_code,
            302,
        )
        self.assertEqual(Attendance.objects.get().status, Status.PRESENT)

    def test_individual_and_total_reports_with_filters(self):
        enroll(self.course, "12345678", "Otro alumno")
        for dni, day, status in [
            ("01234567", date(2026, 3, 1), Status.ABSENT),
            ("01234567", date(2026, 4, 1), Status.ABSENT),
            ("01234567", date(2026, 4, 2), Status.LATE),
            ("12345678", date(2026, 4, 2), Status.PRESENT),
        ]:
            Attendance.objects.create(
                assignment=self.assignment,
                student_id=dni,
                class_date=day,
                status=status,
            )
        values = {
            "assignment": self.assignment.pk,
            "start": "2026-04-01",
            "end": "2026-04-30",
        }
        self.client.force_login(self.other)
        self.assertEqual(
            self.post("report", **values, mode="total").status_code, 400
        )
        self.client.force_login(self.teacher)
        individual = self.post(
            "report", **values, mode="student", dni="01234567"
        )
        self.assertContains(individual, "Ana Núñez")
        result = individual.context["report_result"]
        self.assertEqual(result["state"], "Límite alcanzado")
        self.assertEqual(result["cycle_absences"], 2)
        self.assertEqual(
            result["counts"], {"presente": 0, "tardanza": 1, "ausente": 1}
        )
        self.assertEqual(result["rows"][0].class_date, date(2026, 4, 2))
        total = self.post("report", **values, mode="total").context[
            "report_result"
        ]
        self.assertEqual(
            total["counts"], {"presente": 1, "tardanza": 1, "ausente": 1}
        )
        self.assertEqual(
            (total["students"], total["reached"], total["exceeded"]), (2, 1, 0)
        )
        self.assertFalse(
            ReportForm(user=self.teacher, data={"mode": "student"}).is_valid()
        )
        self.assertEqual(
            self.post(
                "report", **{**values, "start": "2026-05-01"}, mode="total"
            ).status_code,
            400,
        )
        self.client.force_login(self.admin)
        self.assertEqual(
            self.post(
                "limit", assignment=self.assignment.pk, absence_limit=1
            ).status_code,
            302,
        )
        self.assertEqual(
            self.post("report", **values, mode="total").context[
                "report_result"
            ]["exceeded"],
            1,
        )


class LegacyMigrationTests(SimpleTestCase):
    def run_manage(self, filename, *args):
        env = {**os.environ, "ASISTENCIA_DB": str(filename)}
        result = subprocess.run(
            [sys.executable, str(settings.BASE_DIR / "manage.py"), *args],
            cwd=settings.BASE_DIR,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def test_imports_both_php_schemas_and_preserves_password(self):
        for multiuser in (False, True):
            with (
                self.subTest(multiuser=multiuser),
                TemporaryDirectory() as directory,
            ):
                filename = Path(directory) / "history.sqlite"
                with sqlite3.connect(filename) as legacy:
                    legacy.executescript("""
                        CREATE TABLE subjects (id, name);
                        CREATE TABLE students (dni, name);
                        CREATE TABLE enrollments (subject_id, dni);
                        CREATE TABLE attendance (subject_id, dni, class_date, status);
                        INSERT INTO subjects VALUES (7, 'Matemática');
                        INSERT INTO students VALUES ('01234567', 'Ana Núñez');
                        INSERT INTO enrollments VALUES (7, '01234567');
                        INSERT INTO attendance VALUES (7, '01234567', '2026-04-05', 'ausente');
                    """)
                    if multiuser:
                        self.add_multiuser_rows(legacy)
                legacy.close()
                self.run_manage(filename, "migrate", "--noinput")
                self.run_manage(filename, "migrate", "--noinput")
                command = (
                    "from backend.models import Attendance, Assignment, Schedule; "
                    "from django.contrib.auth import authenticate; "
                    "record = Attendance.objects.get(); "
                    "assert record.student_id == '01234567'; "
                    "assert record.status == 'ausente'; "
                )
                if multiuser:
                    command += (
                        "assert authenticate(username='docente', password='x' * 73) is None; "
                        "assert authenticate(username='docente', password='Prueba-previa-2026'); "
                        "assert record.recorded_by.username == 'docente'; "
                        "assert Schedule.objects.get().weekday == 1; "
                        "assert record.assignment.absence_limit == 3"
                    )
                else:
                    command += "assert Assignment.objects.get().legacy_students.count() == 1"
                self.run_manage(filename, "shell", "-c", command)

    def add_multiuser_rows(self, legacy):
        legacy.executescript("""
            CREATE TABLE users (id, username, name, password_hash, role);
            CREATE TABLE courses (id, name, school_year);
            CREATE TABLE course_students (course_id, dni);
            CREATE TABLE course_subjects (id, course_id, subject_id, teacher_id, absence_limit);
            CREATE TABLE schedules (class_id, weekday, starts_at, ends_at);
            CREATE TABLE class_attendance (class_id, dni, class_date, status, recorded_by);
            INSERT INTO courses VALUES (4, '3.º A', 2026);
            INSERT INTO course_students VALUES (4, '01234567');
            INSERT INTO course_subjects VALUES (9, 4, 7, 3, 3);
            INSERT INTO schedules VALUES (9, 1, '08:00', '09:00');
            INSERT INTO class_attendance VALUES (9, '01234567', '2026-04-05', 'ausente', 3);
        """)
        password = bcrypt.hashpw(b"Prueba-previa-2026", bcrypt.gensalt(4))
        php_hash = password.decode().replace("$2b$", "$2y$", 1)
        legacy.execute(
            "INSERT INTO users VALUES (3, 'docente', 'María López', ?, 'docente')",
            [php_hash],
        )
