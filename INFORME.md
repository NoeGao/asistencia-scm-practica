# Informe del sistema de asistencia en Python

La aplicación registra y consulta asistencia por DNI para cada curso y materia. Esta versión traslada la autenticación, el acceso a datos, las validaciones, los informes y las pruebas a Python y Django. La interfaz se renderiza mediante plantillas HTML y usa estilos CSS.

## Funcionalidades entregadas

| Funcionalidad | Comportamiento |
| --- | --- |
| Acceso multiusuario | Administración gestiona el catálogo y puede acceder a todas las asignaciones. Cada docente se autentica y accede a las asignaciones que se le otorgaron. |
| Carga académica | Alta de alumnos, docentes, cursos, materias y horarios. Se comprueban los cruces de horarios por curso y docente. |
| Asistencia | Los estados son presente, tardanza y ausente. Hay un registro por alumno, asignación y fecha, y una opción para corregirlo. |
| Límite de faltas | El máximo se configura por curso y materia. El sistema compara las ausencias de todo el ciclo con ese límite. |
| Informes | El informe individual muestra el historial y los totales del DNI. El informe total agrega los estados y la cantidad de alumnos que alcanzaron o superaron el límite. |

En este ejemplo, una alumna ficticia registra una tardanza y una ausencia. Sigue dentro de un límite de dos faltas.

![Informe individual en Django con datos ficticios](docs/informe-asistencia.png)

## Migración y buenas prácticas

Django implementa MVT mediante modelos, vistas y plantillas. SQLite mantiene restricciones de unicidad y relaciones. Los formularios comprueban los datos y el alcance de cada cuenta. Las operaciones de escritura que agrupan validación y persistencia usan transacciones. Las solicitudes de los formularios incluyen protección CSRF.

La migración importa las estructuras SQLite de las dos versiones de PHP. Mantiene las inscripciones históricas de cada materia y conserva los hashes de las cuentas existentes hasta su primer inicio de sesión correcto en Django. Python, las plantillas y los datos usan UTF-8.

El código Python aplica las convenciones de PEP 8 en nombres, sangría y organización de importaciones. [PEP 8](https://peps.python.org/pep-0008/)

## Pruebas y uso de IA

Se usó Codex para portar la lógica PHP, construir las vistas y plantillas Django, preparar la migración y verificar los casos de uso.

La suite de Django comprueba las reglas de DNI y límites, el acceso por rol, la protección CSRF, la carga académica, los horarios, las correcciones y los informes. Las pruebas de migración usan archivos SQLite temporales que representan ambas versiones anteriores y verifican el acceso con una contraseña importada.

Pasaron **9 pruebas**. En Chrome también se verificaron el inicio de sesión docente, el informe individual y el cierre de sesión usando una base temporal.

El [README](README.md) contiene la configuración del entorno, los comandos de prueba y el procedimiento de arranque. [Rama de entrega en GitHub](https://github.com/NoeGao/VIBECODING/tree/mejora/asistencia-multiusuario)
