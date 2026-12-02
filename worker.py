import logging
from time import sleep

from report_store import init_reports, run_one


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    init_reports()
    logging.info("Waiting for queued report jobs.")
    try:
        while True:
            if not run_one():
                sleep(0.5)
    except KeyboardInterrupt:
        pass
