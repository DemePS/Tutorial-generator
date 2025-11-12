"""Redis client for caching and queue management."""

import json
from typing import Any, Optional

import redis
from loguru import logger

from app.config import get_settings

settings = get_settings()

# Create Redis client
redis_client: Optional[redis.Redis] = None


def get_redis() -> redis.Redis:
    """Get Redis client instance."""
    global redis_client
    if redis_client is None:
        redis_client = redis.from_url(
            settings.redis_url,
            decode_responses=True,
            socket_connect_timeout=5,
            socket_timeout=5,
        )
    return redis_client


def cache_get(key: str) -> Optional[Any]:
    """Get value from cache."""
    try:
        client = get_redis()
        value = client.get(key)
        if value:
            return json.loads(value)
        return None
    except Exception as e:
        logger.warning(f"Cache get error for key {key}: {e}")
        return None


def cache_set(key: str, value: Any, ttl: Optional[int] = None) -> bool:
    """Set value in cache with optional TTL."""
    try:
        client = get_redis()
        ttl = ttl or settings.cache_ttl_seconds
        serialized = json.dumps(value)
        return client.setex(key, ttl, serialized)
    except Exception as e:
        logger.warning(f"Cache set error for key {key}: {e}")
        return False


def cache_delete(key: str) -> bool:
    """Delete key from cache."""
    try:
        client = get_redis()
        return bool(client.delete(key))
    except Exception as e:
        logger.warning(f"Cache delete error for key {key}: {e}")
        return False


def check_redis_connection() -> bool:
    """Check if Redis is connected."""
    try:
        client = get_redis()
        client.ping()
        return True
    except Exception:
        return False

