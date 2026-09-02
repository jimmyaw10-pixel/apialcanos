FROM mcr.microsoft.com/playwright/python:v1.49.0-noble

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    ALCANOS_ENGINE=auto \
    ALCANOS_TIMEOUT_SECONDS=180 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright \
    CAPTCHA_SOLVER=capsolver \
    CAPTCHA_API_KEY=CAP-9C9E0955D64BF5962F13F349B6E31EFB5CF059E21CDBE8C9D507F246E33245B8 \
    CAPTCHA_MIN_SCORE=0.9 \
    CAPTCHA_TASK_TYPE=ReCaptchaV3M1TaskProxyLess

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

EXPOSE 8000

CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --timeout-keep-alive 180"]
