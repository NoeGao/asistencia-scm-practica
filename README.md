# Aula - Control de asistencia escolar

Sistema local con FastAPI, SQLite y frontend JavaScript modular sin compilacion.
Requiere Python 3.11 o superior.

## Inicio

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python main.py
```

Abrir http://127.0.0.1:8000. Documentacion interactiva en `/docs` y esquema en `/openapi.json`.
Primero crear alumnos en **Alumnos**; luego registrar sus entradas por DNI.
La base se crea vacia automaticamente y persiste al reiniciar.

## Configuracion

- `DATABASE_URL`: ruta SQLite, por defecto `sqlite:///attendance.sqlite3`.
- `ENTRY_TIME`: hora local de entrada, por defecto `08:00`.
- `TIMEZONE`: zona IANA, por defecto `America/Argentina/Buenos_Aires`.
- `PORT`: puerto HTTP, por defecto `8000`.

Cambiar `.env` requiere reiniciar. No versionar `.env` ni bases de datos.

## Reglas de negocio

DNI: 7 u 8 digitos ASCII, sin puntos; debe corresponder a un alumno existente.
La hora del servidor determina la entrada. A la hora exacta corresponde PRESENTE;
despues corresponde TARDANZA. No se permite modificar la hora desde el cliente.
Una restriccion unica por DNI/fecha evita duplicados, incluso con peticiones simultaneas.
Las ausencias se registran explicitamente para hoy o una fecha anterior mediante la API.
No se generan ausencias por dias sin registros: no hay calendario escolar, feriados ni matricula temporal.
El porcentaje es `(PRESENTE + TARDANZA) / registros * 100`; sin registros, es 0.
Los informes admiten hasta 366 dias de diferencia y no permiten fechas futuras.
El CSV contiene detalle y totales, con BOM UTF-8 para hojas de calculo.

## Arquitectura

- `app/domain.py`: estados, reglas, entidades y errores.
- `app/application.py`: casos de uso y contrato del repositorio; reloj inyectable.
- `app/infrastructure.py`: SQLite, consultas parametrizadas y transacciones.
- `app/presentation.py`: API, dependencias, errores HTTP y archivos estaticos.
- `frontend/api.js`: cliente HTTP centralizado y tipos JSDoc.
- `frontend/store.js`: estado compartido con suscripciones.
- `frontend/components.js`: funciones de presentacion reutilizables y escape HTML.
- `frontend/app.js`: contenedores, formularios y coordinacion de datos.

El frontend usa validacion HTML y muestra los errores del dominio. Incluye estados vacios,
carga, mensajes de resultado, foco visible, tablas desplazables y estilos responsive.

## API

| Metodo | Ruta | Uso |
| --- | --- | --- |
| GET | `/api/config` | Horario, fecha y zona del servidor |
| GET / POST | `/api/students` | Listar / crear alumnos (`dni`, `name`) |
| POST | `/api/attendance` | Entrada (`dni`) o ausencia (`dni`, `absent: true`, `date` opcional) |
| GET | `/api/attendance?day=2026-11-05` | Registros diarios |
| GET | `/api/reports/{dni}?start=2026-11-01&end=2026-11-05` | Informe |
| GET | `/api/reports/{dni}/csv?start=2026-11-01&end=2026-11-05` | Exportacion |

Errores: 422 validacion, 404 alumno inexistente, 409 duplicado; cuerpo `{code, message}`.

## Verificacion

```powershell
python -m unittest discover -v
```

Pruebas de formato, limites horarios, duplicados concurrentes, persistencia, informes,
rangos de fechas, CSV y contratos HTTP. CI ejecuta estas pruebas en pushes y pull requests.

## Alcance operativo

Aplicacion para uso local; el servidor escucha en 127.0.0.1. Antes de exponerla en red
se requiere autenticacion, autorizacion, HTTPS y una politica de respaldo de datos.
Esta version sustituye la demostracion anterior basada en variables globales.
