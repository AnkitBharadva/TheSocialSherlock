import logging
import os
import sys

def setup_logger(output_dir: str):
    """Setup structured logging to console (INFO+) and file (DEBUG+)."""
    os.makedirs(output_dir, exist_ok=True)
    log_file = os.path.join(output_dir, "scraper.log")
    
    logger = logging.getLogger("social_scraper")
    logger.setLevel(logging.DEBUG)
    
    # Close and remove any existing handlers to avoid descriptor leaks
    if logger.handlers:
        for h in list(logger.handlers):
            try:
                h.close()
            except Exception:
                pass
            logger.removeHandler(h)
        
    formatter = logging.Formatter("[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S")
    
    # Console Handler (INFO+)
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    
    # File Handler (DEBUG+)
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)
    
    logger.addHandler(console_handler)
    logger.addHandler(file_handler)
    
    return logger

# Default logger name
logger = logging.getLogger("social_scraper")
