"""Safe application logging (never log credentials or page bodies)."""
import logging

def configure_logging():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
