FROM python:3.12.13-alpine@sha256:6d43704baacd1bfbe7c295d7f13079d5d8104ed33568873133f8fc69980419df

WORKDIR /code

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt

# Create a non-root user
RUN addgroup -g 1001 appuser && \
    adduser -D -H -u 1001 -G appuser appuser

# Copy the library and application
COPY --chown=appuser:appuser hdhomerun_epg/ /code/hdhomerun_epg/
COPY --chown=appuser:appuser app/ /code/app/

# Expose port
EXPOSE 8000

# Switch to non-root user
USER 1001

# Run the application
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
