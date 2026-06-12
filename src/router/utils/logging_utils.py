import functools
import logging

# Configure basic logging
logging.basicConfig(
    level=logging.WARNING,
    format='%(levelname)s: %(message)s'
)

def debug_log(level=logging.DEBUG):
    """
    Decorator for controlled debug logging
    """
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            try:
                logging.log(level, f"Entering {func.__name__}")
                result = func(*args, **kwargs)
                return result
            except Exception as e:
                logging.error(f"Error in {func.__name__}: {e}")
                raise
        return wrapper
    return decorator

def configure_parser_logging(verbose=False):
    """
    Configure parser logging dynamically
    """
    log_level = logging.DEBUG if verbose else logging.WARNING
    logging.getLogger().setLevel(log_level)