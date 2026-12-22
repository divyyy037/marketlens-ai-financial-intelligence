FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY pyproject.toml .
COPY src/marketlens/__init__.py src/marketlens/
COPY src/marketlens/api/ src/marketlens/api/
COPY src/marketlens/pipeline/__init__.py src/marketlens/pipeline/load_financial_gold.py src/marketlens/pipeline/
RUN python -c "import tomllib; p=tomllib.load(open('pyproject.toml','rb'))['project']; print(*p['optional-dependencies']['api'], *[d for d in p['dependencies'] if d.startswith('python-dotenv')], sep='\\n')" > requirements.txt && pip install --no-cache-dir -r requirements.txt
ENV PYTHONPATH=/app/src
USER 10001
CMD ["python", "-m", "uvicorn", "marketlens.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
