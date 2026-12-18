FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
# Ключи задаются в Railway. Журнал хранится отдельно на томе /app/data.
COPY run.py verify_journal.py ./
COPY skincare_agent/*.py ./skincare_agent/
COPY assets/cover.jpg ./assets/cover.jpg
CMD ["python", "run.py"]
