from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_safe

from . import forms, services
from .models import Course, Enrollment, Schedule

ADMIN_FORMS = {
    "course": (forms.CourseForm, "Nuevo curso", "Crear curso"),
    "subject": (forms.SubjectForm, "Nueva materia", "Crear materia"),
    "teacher": (forms.TeacherForm, "Nuevo docente", "Crear docente"),
    "enroll": (forms.EnrollmentForm, "Inscribir alumno", "Inscribir alumno"),
    "assignment": (
        forms.AssignmentForm,
        "Asignar materia y docente",
        "Crear asignación",
    ),
    "schedule": (forms.ScheduleForm, "Nuevo horario", "Agregar horario"),
    "limit": (
        forms.LimitForm,
        "Modificar límite de faltas",
        "Actualizar límite",
    ),
}
WORKSPACE_FORMS = {"record": forms.RecordForm, "report": forms.ReportForm}
SECTION_IDS = {"record": "registro", "report": "informe"}


def make_form(action, form_class, user, data=None):
    kwargs = {"prefix": action}
    if issubclass(form_class, forms.ScopedForm):
        kwargs["user"] = user
    return form_class(data, **kwargs)


def render_workspace(
    request, action=None, bound=None, report=None, status=200
):
    assignments = services.assignments_for(request.user)
    context = {
        key: bound if key == action else make_form(key, kind, request.user)
        for key, kind in WORKSPACE_FORMS.items()
    }
    context.update(
        {
            "report_result": report,
            "schedules": Schedule.objects.filter(
                assignment__in=assignments
            ).select_related(
                "assignment__course",
                "assignment__subject",
                "assignment__teacher",
            ),
        }
    )
    if request.user.is_staff:
        context["admin_forms"] = [
            {
                "action": key,
                "title": title,
                "button": button,
                "form": bound
                if key == action
                else make_form(key, kind, request.user),
            }
            for key, (kind, title, button) in ADMIN_FORMS.items()
        ]
        context.update(
            {
                "enrollments": Enrollment.objects.select_related(
                    "student", "course"
                ).order_by("student__name", "-course__school_year"),
                "courses": Course.objects.exclude(school_year=0),
                "teachers": get_user_model()
                .objects.filter(is_staff=False)
                .order_by("first_name"),
            }
        )
    return render(request, "dashboard.html", context, status=status)


@login_required
@never_cache
@require_safe
def dashboard(request):
    return render_workspace(request)


@login_required
@never_cache
@require_POST
def operate(request, action):
    if action in ADMIN_FORMS:
        if not request.user.is_staff:
            raise PermissionDenied
        kind = ADMIN_FORMS[action][0]
    elif action in WORKSPACE_FORMS:
        kind = WORKSPACE_FORMS[action]
    else:
        raise Http404

    form = make_form(action, kind, request.user, request.POST)
    if form.is_valid():
        data = form.cleaned_data
        try:
            if action == "report":
                result = services.report(
                    data["assignment"],
                    data["dni"] if data["mode"] == "student" else None,
                    data["start"],
                    data["end"],
                )
                return render_workspace(request, action, form, report=result)
            if action == "enroll":
                services.enroll(**data)
            elif action == "schedule":
                services.schedule(**data)
            elif action == "record":
                services.record(**data, user=request.user)
            elif action == "limit":
                assignment = data["assignment"]
                assignment.absence_limit = data["absence_limit"]
                assignment.save(update_fields=("absence_limit",))
            else:
                form.save()
        except ValidationError as error:
            form.add_error(None, error)
        except IntegrityError:
            form.add_error(
                None, "El registro ya existe o la relación no es válida."
            )
        else:
            messages.success(request, "Cambios guardados.")
            return redirect(
                reverse("dashboard") + "#" + SECTION_IDS.get(action, "gestion")
            )
    return render_workspace(request, action, form, status=400)
