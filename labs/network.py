import ssl
from functools import lru_cache


@lru_cache(maxsize=1)
def tls_context():
    context = ssl.create_default_context()
    try:
        import certifi
    except ImportError:
        return context
    context.load_verify_locations(certifi.where())
    return context
