"""Minimal requests shim that uses urllib for HTTP GETs (test-only).
Provides Session.get(...) and a simple Response with .text, .headers, .status_code
and raise_for_status().
"""
import urllib.request


class RequestException(Exception):
    pass


class Response:
    def __init__(self, resp, data):
        self._resp = resp
        self.status_code = resp.getcode()
        self.headers = dict(resp.getheaders())
        self._data = data

    @property
    def text(self):
        try:
            return self._data.decode("utf-8")
        except Exception:
            return str(self._data)

    def raise_for_status(self):
        if 400 <= self.status_code:
            raise RequestException(f"HTTP {self.status_code}")


class Session:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def get(self, url, timeout=None, allow_redirects=True):
        try:
            req = urllib.request.Request(url, method="GET")
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = resp.read()
                return Response(resp, data)
        except Exception as exc:
            raise RequestException(exc)


def get(url, timeout=None, allow_redirects=True):
    return Session().get(url, timeout=timeout, allow_redirects=allow_redirects)
