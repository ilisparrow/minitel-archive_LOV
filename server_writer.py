# server_writer.py
from pathlib import Path
from threading import Thread
from time import sleep
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
import os

PORT = int(os.getenv("PORT", "8002"))
DATA_DIR = Path(os.getenv("DATA_DIR", "/data"))
FILE = DATA_DIR / "hello_world.txt"

def writer_loop():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    while True:
        FILE.write_text("Salut Jean !\n")
        sleep(60)

if __name__ == "__main__":
    # Start background writer
    Thread(target=writer_loop, daemon=True).start()

    # Serve DATA_DIR
    os.chdir(DATA_DIR)
    httpd = ThreadingHTTPServer(("0.0.0.0", PORT), SimpleHTTPRequestHandler)
    print(f"Writing to {FILE.resolve()} and serving {DATA_DIR} on http://0.0.0.0:{PORT}")
    httpd.serve_forever()
