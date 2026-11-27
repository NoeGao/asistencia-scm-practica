from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.utils import timezone

from .models import Assignment, Course, Status, Subject, Weekday
from .services import assignments_for

User = get_user_model()


def dni_field(required=True):
    return forms.RegexField(
        r"\A[0-9]{7,8}\Z",
        label="DNI",
        max_length=8,
        required=required,
        help_text="" if required else "Solo para el informe por alumno.",
        error_messages={
            "invalid": "Ingresá un DNI de 7 u 8 dígitos, sin puntos."
        },
        widget=forms.TextInput(
            attrs={"inputmode": "numeric", "pattern": "[0-9]{7,8}"}
        ),
    )


def date_field(label, required=True, initial=None):
    return forms.DateField(
        label=label,
        required=required,
        initial=initial,
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
    )


class LoginForm(AuthenticationForm):
    def clean_username(self):
        username = self.cleaned_data["username"]
        if (
            username != username.lower()
            and User.objects.filter(username=username).exists()
        ):
            return username
        return username.lower()


class SubjectForm(forms.ModelForm):
    class Meta:
        model = Subject
        fields = ("name",)
        labels = {"name": "Nombre de la materia"}


class CourseForm(forms.ModelForm):
    school_year = forms.IntegerField(
        label="Ciclo lectivo",
        min_value=1900,
        max_value=2200,
        initial=lambda: timezone.localdate().year,
    )

    class Meta:
        model = Course
        fields = ("name", "school_year")
        labels = {"name": "Curso y división"}


class TeacherForm(UserCreationForm):
    username = forms.RegexField(
        regex=r"\A[a-zA-Z0-9_.-]{3,48}\Z", label="Usuario", max_length=48
    )
    first_name = forms.CharField(label="Nombre y apellido", max_length=120)

    class Meta(UserCreationForm.Meta):
        fields = ("first_name", "username")

    def clean_username(self):
        username = self.cleaned_data["username"].lower()
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("Ese usuario ya existe.")
        return username


class EnrollmentForm(forms.Form):
    course = forms.ModelChoiceField(
        Course.objects.exclude(school_year=0), label="Curso"
    )
    dni = dni_field()
    name = forms.CharField(label="Nombre y apellido", max_length=120)


class AssignmentForm(forms.ModelForm):
    course = forms.ModelChoiceField(
        Course.objects.exclude(school_year=0), label="Curso"
    )
    teacher = forms.ModelChoiceField(
        User.objects.filter(is_staff=False, is_active=True).order_by(
            "first_name"
        ),
        label="Docente",
    )
    absence_limit = forms.IntegerField(
        label="Límite de faltas", min_value=1, max_value=365, initial=5
    )

    class Meta:
        model = Assignment
        fields = ("course", "subject", "teacher", "absence_limit")
        labels = {"subject": "Materia"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["teacher"].label_from_instance = lambda user: (
            user.get_full_name() or user.username
        )


class ScopedForm(forms.Form):
    assignment = forms.ModelChoiceField(
        Assignment.objects.none(), label="Curso y materia"
    )
    allow_history = False

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        assignments = assignments_for(user)
        if not self.allow_history:
            assignments = assignments.exclude(course__school_year=0)
        self.fields["assignment"].queryset = assignments


class ScheduleForm(ScopedForm):
    weekday = forms.TypedChoiceField(
        label="Día", choices=Weekday.choices, coerce=int
    )
    starts_at = forms.TimeField(
        label="Hora de inicio",
        widget=forms.TimeInput(attrs={"type": "time"}),
        input_formats=["%H:%M"],
    )
    ends_at = forms.TimeField(
        label="Hora de fin",
        widget=forms.TimeInput(attrs={"type": "time"}),
        input_formats=["%H:%M"],
    )


class LimitForm(ScopedForm):
    allow_history = True
    absence_limit = forms.IntegerField(
        label="Nuevo límite", min_value=1, max_value=365
    )


class RecordForm(ScopedForm):
    dni = dni_field()
    class_date = date_field("Fecha de clase", initial=timezone.localdate)
    status = forms.ChoiceField(label="Estado", choices=Status.choices)
    replace = forms.BooleanField(
        label="Corregir un registro existente", required=False
    )


class ReportForm(ScopedForm):
    allow_history = True
    mode = forms.ChoiceField(
        label="Tipo de informe",
        choices=(("total", "Total"), ("student", "Por alumno")),
    )
    dni = dni_field(required=False)
    start = date_field("Desde", required=False)
    end = date_field("Hasta", required=False)

    def clean(self):
        data = super().clean()
        if data.get("mode") == "student" and not data.get("dni"):
            if "dni" not in self.errors:
                self.add_error(
                    "dni", "Ingresá el DNI para el informe individual."
                )
        return data
