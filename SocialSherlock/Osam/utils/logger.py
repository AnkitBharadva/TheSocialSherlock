import logging
import os
import sys
import threading

_logger_lock = threading.Lock()
_configured_output_dir = None

def setup_logger(output_dir: str):
    """Setup structured logging to console (INFO+) and file (DEBUG+)."""
    global _configured_output_dir
    with _logger_lock:
        os.makedirs(output_dir, exist_ok=True)
        log_file = os.path.join(output_dir, "scraper.log")
        
        logger = logging.getLogger("social_scraper")
        logger.setLevel(logging.DEBUG)
        logger.propagate = False
        
        # If already configured for this exact output_dir and has handlers, avoid re-adding
        if _configured_output_dir == os.path.abspath(output_dir) and logger.handlers:
            return logger
        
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
        
        _configured_output_dir = os.path.abspath(output_dir)
        return logger

# Default logger name with propagation disabled
logger = logging.getLogger("social_scraper")
logger.propagate = False
