# Shim for pysha3 (does not build on Windows): only keccak_256 is used by falcon.
from Crypto.Hash import keccak as _k


class keccak_256:
    def __init__(self, data=b""):
        self._h = _k.new(digest_bits=256)
        if data:
            self._h.update(data)

    def update(self, data):
        self._h.update(data)
        return self

    def digest(self):
        return self._h.digest()

    def hexdigest(self):
        return self._h.hexdigest()
