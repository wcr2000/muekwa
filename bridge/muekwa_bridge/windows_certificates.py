"""Trust the bundled public roots when Windows cannot read one of its certificate stores.

``ssl.create_default_context()`` on Windows loads the machine's ``CA`` and ``ROOT`` certificate stores through
``SSLContext._load_windows_store_certs``. One certificate that Windows cannot decode raises ``OSError`` with
``winerror`` -2146881269 (``CRYPT_E_ASN1_BADTAG``), which fails every TLS client built afterwards — even when the
task talks to a local model. Inside ``windows_certificates()`` that read falls back to the public roots that ship
with ``certifi``. Hostname and certificate checks stay on and every other error still propagates.
"""

import ssl
from collections.abc import Iterator
from contextlib import contextmanager
from importlib import import_module
from threading import Event

CRYPT_E_ASN1_BADTAG = -2146881269
_STORE_LOADER = "_load_windows_store_certs"


@contextmanager
def windows_certificates() -> Iterator[Event]:
    """Sets the event when a store read failed and the bundled roots were trusted instead."""
    used_bundle = Event()
    if "enum_certificates" not in vars(ssl):
        yield used_bundle
        return
    read_store = getattr(ssl.SSLContext, _STORE_LOADER, None)
    if read_store is None:
        yield used_bundle
        return

    def load(context: ssl.SSLContext, storename: str, purpose: ssl.Purpose) -> object:
        try:
            return read_store(context, storename, purpose)
        except OSError as error:
            if purpose != ssl.Purpose.SERVER_AUTH or getattr(error, "winerror", None) != CRYPT_E_ASN1_BADTAG:
                raise
            context.load_verify_locations(cafile=import_module("certifi").where())
            used_bundle.set()
            return None

    # The agent builds its clients in worker threads inside this one bridge process.
    setattr(ssl.SSLContext, _STORE_LOADER, load)
    try:
        yield used_bundle
    finally:
        setattr(ssl.SSLContext, _STORE_LOADER, read_store)
