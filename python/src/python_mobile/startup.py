"""Prepares the interpreter for running inside a phone app. The native layer calls this once, right after start."""

import os

import certifi

from python_mobile import paths


def configure(module_paths: list[str], environment: dict[str, str]) -> None:
    """Make the app's own modules importable and give OpenSSL its root certificates."""
    os.environ.update(environment)
    # phones keep their certificates out of Python's reach, and every HTTPS request fails without any
    if "SSL_CERT_FILE" not in os.environ:
        os.environ["SSL_CERT_FILE"] = certifi.where()
    os.environ[paths.MODULES_VARIABLE] = os.pathsep.join(module_paths)
    paths.activate()
