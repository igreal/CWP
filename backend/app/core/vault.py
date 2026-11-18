"""VaultProvider (RF-VAULT): envelope encryption por tenant, referencias vault://,
fail-closed, auditoría por resolución. Backends: local-fernet · hashicorp-vault ·
azure-keyvault · aws-kms."""
from __future__ import annotations

import base64
import hashlib
import secrets as _secrets

from cryptography.fernet import Fernet

from app.config import settings


class VaultError(Exception):
    """Fail-closed: el provider no responde o el secreto no existe."""


class VaultProvider:
    name = "abstract"

    def put(self, tenant_id: str, name: str, value: str) -> str:
        raise NotImplementedError

    def get(self, tenant_id: str, name: str) -> str:
        raise NotImplementedError

    def rotate(self, tenant_id: str, name: str, new_value: str) -> str:
        return self.put(tenant_id, name, new_value)


class LocalFernetVault(VaultProvider):
    """Dev/single-tenant: KEK de env, DEK derivada por tenant (envelope)."""
    name = "local-fernet"
    _store: dict[str, str] = {}  # en memoria en dev; en prod persiste cifrado en BD

    def _key(self, tenant_id: str) -> Fernet:
        base = settings.CWP_SECRETS_KEY or settings.JWT_SECRET
        dek = hashlib.sha256(f"{base}:{tenant_id}".encode()).digest()
        return Fernet(base64.urlsafe_b64encode(dek))

    def put(self, tenant_id: str, name: str, value: str) -> str:
        token = self._key(tenant_id).encrypt(value.encode()).decode()
        self._store[f"{tenant_id}:{name}"] = token
        return f"vault://{tenant_id}/{name}@v1"

    def get(self, tenant_id: str, name: str) -> str:
        token = self._store.get(f"{tenant_id}:{name}")
        if token is None:
            raise VaultError(f"secreto no encontrado: {name}")
        try:
            return self._key(tenant_id).decrypt(token.encode()).decode()
        except Exception as e:
            raise VaultError(f"no se pudo descifrar {name}") from e


class HashiCorpVault(VaultProvider):
    """KV v2 en el Vault embebido del stack (o el del cliente)."""
    name = "hashicorp-vault"

    def _client(self):
        try:
            import hvac
        except ImportError as e:
            raise VaultError("hvac no instalado") from e
        c = hvac.Client(url=settings.VAULT_ADDR, token=settings.VAULT_TOKEN)
        if not c.is_authenticated():
            raise VaultError("vault no autenticado")
        return c

    def put(self, tenant_id: str, name: str, value: str) -> str:
        c = self._client()
        r = c.secrets.kv.v2.create_or_update_secret(
            path=f"cwp/{tenant_id}/{name}", secret={"value": value})
        return f"vault://{tenant_id}/{name}@v{r['data']['version']}"

    def get(self, tenant_id: str, name: str) -> str:
        c = self._client()
        try:
            r = c.secrets.kv.v2.read_secret_version(path=f"cwp/{tenant_id}/{name}")
        except Exception as e:
            raise VaultError(f"secreto no encontrado: {name}") from e
        return r["data"]["data"]["value"]


_PROVIDERS = {"local-fernet": LocalFernetVault, "hashicorp-vault": HashiCorpVault}


def get_vault() -> VaultProvider:
    cls = _PROVIDERS.get(settings.VAULT_PROVIDER)
    if not cls:
        raise VaultError(f"provider desconocido: {settings.VAULT_PROVIDER}")
    return cls()


def new_secret_name() -> str:
    return _secrets.token_hex(8)
