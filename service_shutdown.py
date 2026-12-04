"""Cooperative cleanup when the socket runtime returns or is interrupted."""

def run_socket(factory, stops, on_connected=None):
    handler = None
    try:
        handler = factory()
        if on_connected is None:
            handler.start()
        else:
            from threading import Event
            handler.connect()
            on_connected()
            Event().wait()
    finally:
        for stop in stops:
            stop.set()
        if handler is not None:
            handler.close()
