"""Read a JSON payload from standard input and print the stored lead."""
import json
import sys
from app import connect, process

if __name__ == "__main__":
    with connect() as database:
        print(json.dumps(process(json.load(sys.stdin), database), indent=2))
