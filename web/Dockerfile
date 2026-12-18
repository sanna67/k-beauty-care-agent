FROM python:3.12-slim
WORKDIR /app
COPY website.py ./
COPY skincare_agent/*.py ./skincare_agent/
COPY web/index.html web/spring.webp ./web/
CMD ["python", "website.py"]
