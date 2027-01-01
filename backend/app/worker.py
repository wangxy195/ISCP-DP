"""Only --mock consumes the two local mock targets. No outbound connections."""
import signal
import time
from app.modules.approval import reminders
from app.modules.sales import process_sale,sale_reminders
import os
import logging
from app.modules.imports import process_one
import sys
import threading
from app.shared.flow import claim, acknowledge

def main():
    stopped = threading.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stopped.set())
    print("DP worker ready", flush=True)
    next_reminder=0
    while not stopped.wait(0.5):
        if os.getenv('DP_ENV')=='demo' and os.getenv('DP_SOCKET'):
            try:
                process_one()
                process_sale()
                if time.monotonic()>=next_reminder:
                    next_reminder=time.monotonic()+60
                    reminders()
                    sale_reminders()
            except Exception as exc:
                logging.error("DP background task interrupted (%s)",type(exc).__name__)
        if "--mock"  in sys.argv:
            job=claim()
            if job and job[1] in ("mock-a","mock-b"):
                acknowledge(job)
    print("DP worker stopped", flush=True)

if __name__ == "__main__":
    main()
