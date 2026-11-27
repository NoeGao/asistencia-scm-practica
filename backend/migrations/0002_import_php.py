from datetime import date, time

from django.db import migrations


def read(connection, sql):
    with connection.cursor() as cursor:
        cursor.execute(sql)
        return cursor.fetchall()


def import_php(apps, schema_editor):
    connection = schema_editor.connection
    tables = set(connection.introspection.table_names())
    if not {"subjects", "students", "enrollments", "attendance"} <= tables:
        return

    subject_model = apps.get_model("backend", "Subject")
    student_model = apps.get_model("backend", "Student")
    course_model = apps.get_model("backend", "Course")
    enrollment_model = apps.get_model("backend", "Enrollment")
    assignment_model = apps.get_model("backend", "Assignment")
    attendance_model = apps.get_model("backend", "Attendance")
    schedule_model = apps.get_model("backend", "Schedule")
    user_model = apps.get_model("auth", "User")
    subjects = {
        key: subject_model.objects.create(name=name).pk
        for key, name in read(connection, "SELECT id, name FROM subjects")
    }
    student_model.objects.bulk_create(
        student_model(dni=dni, name=name)
        for dni, name in read(connection, "SELECT dni, name FROM students")
    )
    old_roster = read(connection, "SELECT subject_id, dni FROM enrollments")
    multiuser = {
        "users",
        "courses",
        "course_students",
        "course_subjects",
        "schedules",
        "class_attendance",
    } <= tables

    if not multiuser:
        if not old_roster:
            return
        archive = course_model.objects.create(
            name="Historial anterior", school_year=0
        )
        assignment_ids = {
            key: assignment_model.objects.create(
                course_id=archive.pk, subject_id=subjects[key]
            ).pk
            for key in sorted({subject for subject, _ in old_roster})
        }
        legacy = assignment_model.legacy_students.through
        legacy.objects.bulk_create(
            legacy(assignment_id=assignment_ids[subject], student_id=dni)
            for subject, dni in old_roster
        )
        enrollment_model.objects.bulk_create(
            enrollment_model(course_id=archive.pk, student_id=dni)
            for dni in sorted({dni for _, dni in old_roster})
        )
        attendance_model.objects.bulk_create(
            attendance_model(
                assignment_id=assignment_ids[subject],
                student_id=dni,
                class_date=date.fromisoformat(class_date),
                status=status,
            )
            for subject, dni, class_date, status in read(
                connection,
                "SELECT subject_id, dni, class_date, status FROM attendance",
            )
        )
        return

    users = {}
    for key, username, name, password_hash, role in read(
        connection, "SELECT id, username, name, password_hash, role FROM users"
    ):
        if not password_hash.startswith(("$2y$", "$2a$", "$2b$")):
            raise ValueError(
                "Se encontró un formato de contraseña PHP inesperado."
            )
        users[key] = user_model.objects.create(
            username=username,
            first_name=name,
            password=f"bcrypt${password_hash}",
            is_staff=role == "admin",
            is_superuser=role == "admin",
        ).pk

    courses = {}
    archive_id = None
    for key, name, year in read(
        connection, "SELECT id, name, school_year FROM courses"
    ):
        courses[key] = course_model.objects.create(
            name=name, school_year=year
        ).pk
        if year == 0:
            archive_id = key
    enrollment_model.objects.bulk_create(
        enrollment_model(course_id=courses[course], student_id=dni)
        for course, dni in read(
            connection, "SELECT course_id, dni FROM course_students"
        )
    )
    assignments = {}
    archived_subjects = {}
    for key, course, subject, teacher, limit in read(
        connection,
        "SELECT id, course_id, subject_id, teacher_id, absence_limit FROM course_subjects",
    ):
        assignments[key] = assignment_model.objects.create(
            course_id=courses[course],
            subject_id=subjects[subject],
            teacher_id=users.get(teacher),
            absence_limit=limit,
        ).pk
        if course == archive_id:
            archived_subjects[subject] = assignments[key]
    legacy = assignment_model.legacy_students.through
    legacy.objects.bulk_create(
        legacy(assignment_id=archived_subjects[subject], student_id=dni)
        for subject, dni in old_roster
        if subject in archived_subjects
    )
    schedule_model.objects.bulk_create(
        schedule_model(
            assignment_id=assignments[key],
            weekday=weekday,
            starts_at=time.fromisoformat(start),
            ends_at=time.fromisoformat(end),
        )
        for key, weekday, start, end in read(
            connection,
            "SELECT class_id, weekday, starts_at, ends_at FROM schedules",
        )
    )
    attendance_model.objects.bulk_create(
        attendance_model(
            assignment_id=assignments[key],
            student_id=dni,
            class_date=date.fromisoformat(class_date),
            status=status,
            recorded_by_id=users.get(user),
        )
        for key, dni, class_date, status, user in read(
            connection,
            "SELECT class_id, dni, class_date, status, recorded_by FROM class_attendance",
        )
    )


class Migration(migrations.Migration):
    dependencies = [("backend", "0001_initial")]
    operations = [migrations.RunPython(import_php)]
