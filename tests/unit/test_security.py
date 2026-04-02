"""Unit tests for security utilities (no DB required)."""
import os
import pytest

os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://x:x@localhost/x")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-unit-tests")
os.environ.setdefault("ENCRYPTION_KEY", "test-enc-key-32bytes-unit-tests!")

from app.core.security import (
    decrypt_credentials,
    encrypt_credentials,
    hash_password,
    verify_password,
)


def test_password_hash_and_verify():
    plain = "super-secret-password"
    hashed = hash_password(plain)
    assert hashed != plain
    assert verify_password(plain, hashed)
    assert not verify_password("wrong-password", hashed)


def test_credential_encryption_roundtrip():
    original = '{"api_key": "abc123", "secret": "xyz"}'
    encrypted = encrypt_credentials(original)
    assert encrypted != original
    decrypted = decrypt_credentials(encrypted)
    assert decrypted == original


def test_credential_encryption_produces_different_ciphertext():
    data = '{"key": "value"}'
    enc1 = encrypt_credentials(data)
    enc2 = encrypt_credentials(data)
    # Each encryption uses a random nonce — ciphertexts should differ
    assert enc1 != enc2
    # Both decrypt to the same plaintext
    assert decrypt_credentials(enc1) == decrypt_credentials(enc2) == data
