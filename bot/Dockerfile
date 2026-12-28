FROM python:3.14-slim
RUN pip install --no-cache-dir httpx==0.29.0
WORKDIR /app
COPY arcimp ./arcimp
RUN useradd -u 10001 -M arcimp && mkdir /dati && chown 10001:10001 /dati
USER 10001
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
CMD ["python", "-m", "arcimp"]
