FROM python:3.12-alpine
WORKDIR /app
COPY server_writer.py .
ENV PORT=8002
ENV DATA_DIR=/data
# Mark /data as a volume (writable by default, and easy to mount from host)
VOLUME ["/data"]
EXPOSE 8002
CMD ["python", "server_writer.py"]
