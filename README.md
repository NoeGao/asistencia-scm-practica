# Asistencia por materia

Aplicación multiusuario en Python, Django y SQLite. Registra asistencia por DNI y muestra informes por alumno y totales por curso y materia. Usa UTF-8 y plantillas Django renderizadas en el servidor.

## Iniciar en Windows

Se requiere Python 3.12 o superior. Desde PowerShell, en la raíz del repositorio:

```powershell
python -m venv .venv
$pythonApp = '.\.venv\Scripts\python.exe'
& $pythonApp -m pip install -r requirements.txt
& $pythonApp manage.py migrate
```

Si todavía no tenés una cuenta de administración, creala con este comando. Django pide la contraseña en la terminal.

```powershell
& $pythonApp manage.py createsuperuser --username admin
```

Para iniciar el servidor local:

```powershell
& $pythonApp manage.py runserver 127.0.0.1:8000
```

Abrí [la aplicación local](http://127.0.0.1:8000/). Si volvés a abrir PowerShell, definí nuevamente `$pythonApp` antes de usar estos comandos. El servidor integrado se usa para desarrollo local.

## Migrar desde PHP

Si ya usabas la app en PHP, cerrá su servidor y guardá una copia del archivo `backend/data/attendance.sqlite` antes de ejecutar `manage.py migrate`. Django usa esa misma ruta e importa las dos estructuras anteriores de SQLite. La importación se aplica una sola vez.

- Las cuentas de administrador y docente conservan sus credenciales. Al iniciar sesión por primera vez, Django actualiza el hash de la contraseña al formato actual.
- Se conservan alumnos, materias, cursos, horarios, límites y asistencias que ya existían. Los registros de la versión original siguen accesibles en **Historial anterior**, con sus inscripciones por materia.
- Para abrir una base distinta, definí `ASISTENCIA_DB` con la ruta al archivo SQLite antes de iniciar Django.

## Usar la aplicación

1. En **Administración**, creá un curso y su ciclo lectivo, una materia y una cuenta docente.
2. Inscribí al alumno por DNI de 7 u 8 dígitos sin puntos. Para inscribirlo en otro curso, reutilizá el DNI y el nombre registrados.
3. Asigná la materia y el docente al curso. Indicá el límite de faltas y cargá los horarios. Hay un bloque por día y asignación. Los horarios de un mismo curso o docente dentro del ciclo lectivo no pueden superponerse.
4. Iniciá sesión como docente y registrá **presente**, **tardanza** o **ausente** para un DNI de un curso asignado. Cada fecha admite un registro por alumno y asignación. Activá **Corregir un registro existente** para modificarlo.
5. En **Panel de informes**, elegí **Total** o **Por alumno**. El filtro de fechas afecta a los registros que ves y sus totales. El límite se calcula para todo el ciclo lectivo usando las ausencias. Las tardanzas se cuentan por separado.

Cada docente registra y consulta sus asignaciones. Administración tiene acceso a todas.

## Pruebas

```powershell
& $pythonApp manage.py check
& $pythonApp manage.py test
```

La suite usa datos ficticios en bases de prueba. Verifica altas, horarios, límites, registros, filtros, sesiones, permisos y migraciones de las dos versiones de PHP.

## Arquitectura

- `backend/models.py` define los modelos del ORM y sus restricciones SQLite.
- `backend/forms.py`, `views.py` y `services.py` validan datos, aplican permisos y gestionan las reglas de negocio.
- `frontend/templates/` contiene las plantillas MVT. `frontend/static/` contiene los estilos.
- `backend/migrations/` crea el esquema e importa los datos anteriores.
- El [informe de entrega](INFORME.md) documenta la migración y sus comprobaciones.
