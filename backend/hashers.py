from django.contrib.auth.hashers import BCryptPasswordHasher
from django.utils.encoding import force_bytes


class LegacyBCryptHasher(BCryptPasswordHasher):
    def verify(self, password, encoded):
        if len(force_bytes(password)) > 72:
            return False
        return super().verify(password, encoded)
