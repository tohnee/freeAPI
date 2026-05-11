import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from app.services.auth import (
    hash_password, verify_password, generate_api_key,
    create_jwt, verify_jwt, register_user, authenticate_user, get_user_by_api_key
)


class TestPasswordHashing:
    def test_hash_and_verify(self):
        pw = "test-password-123"
        hashed = hash_password(pw)
        assert hashed != pw
        assert verify_password(pw, hashed) is True

    def test_wrong_password_fails(self):
        hashed = hash_password("correct")
        assert verify_password("wrong", hashed) is False


class TestApiKeyGeneration:
    def test_generates_prefixed_key(self):
        key = generate_api_key()
        assert key.startswith("fk-")
        assert len(key) > 32

    def test_unique_keys(self):
        keys = {generate_api_key() for _ in range(10)}
        assert len(keys) == 10


class TestJWT:
    def test_create_and_verify(self):
        token = create_jwt(user_id=1)
        payload = verify_jwt(token)
        assert payload["sub"] == "1"

    def test_invalid_token_raises(self):
        with pytest.raises(Exception):
            verify_jwt("invalid-token")


@pytest.mark.asyncio
class TestUserRegistration:
    async def test_register_user(self, db_session: AsyncSession):
        user = await register_user(db_session, "new@example.com", "secure123")
        assert user.email == "new@example.com"
        assert user.id is not None

    async def test_duplicate_email_raises(self, db_session: AsyncSession):
        await register_user(db_session, "dup@example.com", "pw1")
        with pytest.raises(ValueError, match="Email already registered"):
            await register_user(db_session, "dup@example.com", "pw2")

    async def test_register_creates_api_key(self, db_session: AsyncSession):
        user = await register_user(db_session, "apikey@example.com", "pw")
        from sqlalchemy import select
        from app.models.api_key import ApiKey
        result = await db_session.execute(
            select(ApiKey).where(ApiKey.user_id == user.id)
        )
        api_key = result.scalar_one_or_none()
        assert api_key is not None
        assert api_key.key.startswith("fk-")


@pytest.mark.asyncio
class TestUserAuthentication:
    async def test_authenticate_valid(self, db_session: AsyncSession, test_user):
        user = await authenticate_user(db_session, "test@example.com", "password123")
        assert user is not None
        assert user.email == "test@example.com"

    async def test_authenticate_wrong_password(self, db_session: AsyncSession, test_user):
        user = await authenticate_user(db_session, "test@example.com", "wrong-pw")
        assert user is None

    async def test_authenticate_unknown_email(self, db_session: AsyncSession):
        user = await authenticate_user(db_session, "unknown@example.com", "pw")
        assert user is None

    async def test_get_user_by_valid_api_key(self, db_session: AsyncSession, test_user):
        user = await get_user_by_api_key(db_session, "fk-test-key-123")
        assert user is not None
        assert user.email == "test@example.com"

    async def test_get_user_by_invalid_api_key(self, db_session: AsyncSession):
        user = await get_user_by_api_key(db_session, "fk-nonexistent")
        assert user is None
