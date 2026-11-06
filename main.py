"""Punto de entrada del sistema de asistencia escolar."""
from app.config import Settings
from app.presentation import create_app

app = create_app()

if __name__ == "__main__":
    import uvicorn
    settings = Settings.from_env()
    uvicorn.run(app, host="127.0.0.1", port=settings.port)
