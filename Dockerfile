FROM python:3.12-alpine
WORKDIR /app

# Copy requirements and install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application files
COPY server_writer.py .
COPY .env .

ENV PORT=8002
ENV DATA_DIR=/data
# Mark /data as a volume (writable by default, and easy to mount from host)
VOLUME ["/data"]
EXPOSE 8002
CMD ["python", "server_writer.py"]
