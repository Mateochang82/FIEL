# Contenedor «app»: API REST (FastAPI) + página web, en el puerto 8000.
FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Dependencias (versiones fijadas en requirements.txt).
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Código de la API, página web y nombre del producto.
COPY marca.json .
COPY src/ ./src/
COPY web/ ./web/

# La aplicación no corre como root dentro del contenedor.
RUN useradd --system --no-create-home aplicacion
USER aplicacion

EXPOSE 8000
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000"]
