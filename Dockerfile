FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY run.py verify_journal.py ./
COPY skincare_agent/*.py ./skincare_agent/
CMD ["python", "run.py"]
