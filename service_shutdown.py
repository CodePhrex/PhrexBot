"""Cooperative cleanup when the socket runtime returns or is interrupted."""

def run_socket(factory, stops):
    handler = None
    try:
        handler = factory()
        handler.start()
    finally:
        for stop in stops:
            stop.set()
        if handler is not None:
            handler.close()
