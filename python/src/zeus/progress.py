"""Short, local-time timestamps for unified pipeline terminal output."""
from datetime import datetime


def timestamp(message):
    return f"[{datetime.now():%H:%M:%S}] {message}"


def log(message):
    print(timestamp(message), flush=True)
