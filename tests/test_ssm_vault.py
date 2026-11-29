"""Tests for SsmVault SecureString writes."""

from __future__ import annotations

from fathom.adapters.secrets import SsmVault


class FakeSsm:
    def __init__(self) -> None:
        self.put_calls: list[dict] = []

    def put_parameter(self, **kwargs) -> dict:
        self.put_calls.append(kwargs)
        return {}


def test_ssm_vault_put_omits_key_id_without_env(monkeypatch) -> None:
    monkeypatch.delenv("FATHOM_KMS_KEY_ID", raising=False)
    client = FakeSsm()
    vault = SsmVault("/fathom/stack", client=client)
    vault.put("TOKEN", "secret-value")
    assert len(client.put_calls) == 1
    call = client.put_calls[0]
    assert call["Name"] == "/fathom/stack/harness/TOKEN"
    assert call["Type"] == "SecureString"
    assert "KeyId" not in call


def test_ssm_vault_put_passes_key_id_from_env(monkeypatch) -> None:
    key_arn = "arn:aws:kms:us-east-1:111122223333:key/12345678-1234-1234-1234-123456789012"
    monkeypatch.setenv("FATHOM_KMS_KEY_ID", key_arn)
    client = FakeSsm()
    vault = SsmVault("/fathom/stack", client=client)
    vault.put("TOKEN", "secret-value")
    assert client.put_calls[0]["KeyId"] == key_arn
