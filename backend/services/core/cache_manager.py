"""
Redis cache manager for the IBKR Trading Platform.

This module provides a high-level interface for caching operations with
Redis, including serialization, compression, and connection management.
"""

import json
import pickle
import gzip
import asyncio
from typing import Any, Optional, Union, Dict, List
from datetime import datetime, timedelta
import logging

import redis.asyncio as redis
from redis.asyncio import ConnectionPool

from app.config import settings

logger = logging.getLogger(__name__)


class CacheManager:
    """
    Async Redis cache manager with advanced features.
    
    Features:
    - JSON and pickle serialization
    - Optional compression
    - Connection pooling
    - Automatic retry logic
    - Cache statistics
    - Bulk operations
    """
    
    def __init__(self):
        self.pool: Optional[ConnectionPool] = None
        self.client: Optional[redis.Redis] = None
        self.stats = {
            "hits": 0,
            "misses": 0,
            "sets": 0,
            "deletes": 0,
            "errors": 0
        }
        self.default_ttl = 3600  # 1 hour
        self.compression_threshold = 1024  # Compress data larger than 1KB
        self.max_retries = 3
        self.retry_delay = 0.1
    
    async def initialize(self):
        """Initialize Redis connection pool and client."""
        try:
            self.pool = ConnectionPool.from_url(
                settings.redis_url,
                max_connections=settings.REDIS_POOL_SIZE,
                retry_on_timeout=True,
                decode_responses=False  # Handle encoding manually for binary data
            )
            
            self.client = redis.Redis(connection_pool=self.pool)
            
            # Test connection
            await self.client.ping()
            logger.info("Cache manager initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize cache manager: {e}")
            raise
    
    async def close(self):
        """Close Redis connections."""
        try:
            if self.client:
                await self.client.close()
            if self.pool:
                await self.pool.disconnect()
            logger.info("Cache manager closed successfully")
        except Exception as e:
            logger.error(f"Error closing cache manager: {e}")
    
    async def get(self, key: str, default: Any = None) -> Any:
        """
        Get value from cache.
        
        Args:
            key: Cache key
            default: Default value if key not found
            
        Returns:
            Cached value or default
        """
        for attempt in range(self.max_retries):
            try:
                if not self.client:
                    await self.initialize()
                
                data = await self.client.get(key)
                
                if data is None:
                    self.stats["misses"] += 1
                    return default
                
                # Deserialize data
                value = self._deserialize(data)
                self.stats["hits"] += 1
                
                logger.debug(f"Cache hit for key: {key}")
                return value
                
            except Exception as e:
                self.stats["errors"] += 1
                logger.warning(f"Cache get error (attempt {attempt + 1}): {e}")
                
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(self.retry_delay * (2 ** attempt))
                else:
                    logger.error(f"Failed to get cache key {key} after {self.max_retries} attempts")
                    return default
    
    async def set(
        self,
        key: str,
        value: Any,
        expire: Optional[int] = None,
        compress: bool = None
    ) -> bool:
        """
        Set value in cache.
        
        Args:
            key: Cache key
            value: Value to cache
            expire: TTL in seconds (None for default)
            compress: Whether to compress data (None for auto)
            
        Returns:
            True if successful, False otherwise
        """
        for attempt in range(self.max_retries):
            try:
                if not self.client:
                    await self.initialize()
                
                # Serialize data
                data = self._serialize(value, compress)
                
                # Set expiration
                if expire is None:
                    expire = self.default_ttl
                
                # Store in Redis
                success = await self.client.setex(key, expire, data)
                
                if success:
                    self.stats["sets"] += 1
                    logger.debug(f"Cache set for key: {key}")
                
                return bool(success)
                
            except Exception as e:
                self.stats["errors"] += 1
                logger.warning(f"Cache set error (attempt {attempt + 1}): {e}")
                
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(self.retry_delay * (2 ** attempt))
                else:
                    logger.error(f"Failed to set cache key {key} after {self.max_retries} attempts")
                    return False
    
    async def delete(self, key: str) -> bool:
        """
        Delete key from cache.
        
        Args:
            key: Cache key to delete
            
        Returns:
            True if key was deleted, False otherwise
        """
        try:
            if not self.client:
                await self.initialize()
            
            result = await self.client.delete(key)
            
            if result:
                self.stats["deletes"] += 1
                logger.debug(f"Cache delete for key: {key}")
            
            return bool(result)
            
        except Exception as e:
            self.stats["errors"] += 1
            logger.error(f"Cache delete error: {e}")
            return False
    
    async def exists(self, key: str) -> bool:
        """
        Check if key exists in cache.
        
        Args:
            key: Cache key to check
            
        Returns:
            True if key exists, False otherwise
        """
        try:
            if not self.client:
                await self.initialize()
            
            return bool(await self.client.exists(key))
            
        except Exception as e:
            logger.error(f"Cache exists check error: {e}")
            return False
    
    async def expire(self, key: str, seconds: int) -> bool:
        """
        Set expiration for existing key.
        
        Args:
            key: Cache key
            seconds: TTL in seconds
            
        Returns:
            True if expiration was set, False otherwise
        """
        try:
            if not self.client:
                await self.initialize()
            
            return bool(await self.client.expire(key, seconds))
            
        except Exception as e:
            logger.error(f"Cache expire error: {e}")
            return False
    
    async def get_ttl(self, key: str) -> int:
        """
        Get TTL for key.
        
        Args:
            key: Cache key
            
        Returns:
            TTL in seconds (-1 if no expiration, -2 if key doesn't exist)
        """
        try:
            if not self.client:
                await self.initialize()
            
            return await self.client.ttl(key)
            
        except Exception as e:
            logger.error(f"Cache TTL error: {e}")
            return -2
    
    async def get_many(self, keys: List[str]) -> Dict[str, Any]:
        """
        Get multiple values from cache.
        
        Args:
            keys: List of cache keys
            
        Returns:
            Dictionary mapping keys to values
        """
        try:
            if not self.client:
                await self.initialize()
            
            if not keys:
                return {}
            
            # Use pipeline for efficiency
            pipe = self.client.pipeline()
            for key in keys:
                pipe.get(key)
            
            results = await pipe.execute()
            
            # Deserialize results
            data = {}
            for key, result in zip(keys, results):
                if result is not None:
                    data[key] = self._deserialize(result)
                    self.stats["hits"] += 1
                else:
                    self.stats["misses"] += 1
            
            return data
            
        except Exception as e:
            self.stats["errors"] += 1
            logger.error(f"Cache get_many error: {e}")
            return {}
    
    async def set_many(
        self,
        data: Dict[str, Any],
        expire: Optional[int] = None,
        compress: bool = None
    ) -> int:
        """
        Set multiple values in cache.
        
        Args:
            data: Dictionary mapping keys to values
            expire: TTL in seconds
            compress: Whether to compress data
            
        Returns:
            Number of keys successfully set
        """
        try:
            if not self.client:
                await self.initialize()
            
            if not data:
                return 0
            
            if expire is None:
                expire = self.default_ttl
            
            # Use pipeline for efficiency
            pipe = self.client.pipeline()
            for key, value in data.items():
                serialized_value = self._serialize(value, compress)
                pipe.setex(key, expire, serialized_value)
            
            results = await pipe.execute()
            
            # Count successful sets
            success_count = sum(1 for result in results if result)
            self.stats["sets"] += success_count
            
            return success_count
            
        except Exception as e:
            self.stats["errors"] += 1
            logger.error(f"Cache set_many error: {e}")
            return 0
    
    async def delete_many(self, keys: List[str]) -> int:
        """
        Delete multiple keys from cache.
        
        Args:
            keys: List of cache keys to delete
            
        Returns:
            Number of keys successfully deleted
        """
        try:
            if not self.client:
                await self.initialize()
            
            if not keys:
                return 0
            
            result = await self.client.delete(*keys)
            self.stats["deletes"] += result
            
            return result
            
        except Exception as e:
            self.stats["errors"] += 1
            logger.error(f"Cache delete_many error: {e}")
            return 0
    
    async def clear_pattern(self, pattern: str) -> int:
        """
        Delete all keys matching a pattern.
        
        Args:
            pattern: Redis pattern (e.g., 'historical:*')
            
        Returns:
            Number of keys deleted
        """
        try:
            if not self.client:
                await self.initialize()
            
            # Find matching keys
            keys = []
            async for key in self.client.scan_iter(match=pattern):
                keys.append(key)
            
            if keys:
                return await self.delete_many([key.decode() if isinstance(key, bytes) else key for key in keys])
            
            return 0
            
        except Exception as e:
            self.stats["errors"] += 1
            logger.error(f"Cache clear pattern error: {e}")
            return 0
    
    async def get_stats(self) -> Dict[str, Any]:
        """
        Get cache statistics.
        
        Returns:
            Dictionary with cache statistics
        """
        try:
            if not self.client:
                await self.initialize()
            
            # Get Redis info
            redis_info = await self.client.info()
            
            # Calculate hit rate
            total_requests = self.stats["hits"] + self.stats["misses"]
            hit_rate = self.stats["hits"] / total_requests if total_requests > 0 else 0
            
            return {
                "local_stats": {
                    **self.stats,
                    "hit_rate": hit_rate,
                    "total_requests": total_requests
                },
                "redis_info": {
                    "used_memory": redis_info.get("used_memory"),
                    "used_memory_human": redis_info.get("used_memory_human"),
                    "connected_clients": redis_info.get("connected_clients"),
                    "total_commands_processed": redis_info.get("total_commands_processed"),
                    "keyspace_hits": redis_info.get("keyspace_hits"),
                    "keyspace_misses": redis_info.get("keyspace_misses")
                }
            }
            
        except Exception as e:
            logger.error(f"Error getting cache stats: {e}")
            return {"local_stats": self.stats, "redis_info": {}}
    
    async def health_check(self) -> bool:
        """
        Check cache health.
        
        Returns:
            True if cache is healthy, False otherwise
        """
        try:
            if not self.client:
                await self.initialize()
            
            await self.client.ping()
            return True
            
        except Exception as e:
            logger.error(f"Cache health check failed: {e}")
            return False
    
    def _serialize(self, value: Any, compress: bool = None) -> bytes:
        """
        Serialize value for storage.
        
        Args:
            value: Value to serialize
            compress: Whether to compress (None for auto)
            
        Returns:
            Serialized bytes
        """
        try:
            # Try JSON first (more efficient and readable)
            try:
                data = json.dumps(value, default=self._json_serializer).encode('utf-8')
                serialization_type = b'json'
            except (TypeError, ValueError):
                # Fall back to pickle for complex objects
                data = pickle.dumps(value)
                serialization_type = b'pickle'
            
            # Decide on compression
            if compress is None:
                compress = len(data) > self.compression_threshold
            
            if compress:
                data = gzip.compress(data)
                compression_flag = b'1'
            else:
                compression_flag = b'0'
            
            # Format: [compression_flag][serialization_type][data]
            return compression_flag + serialization_type + b':' + data
            
        except Exception as e:
            logger.error(f"Serialization error: {e}")
            raise
    
    def _deserialize(self, data: bytes) -> Any:
        """
        Deserialize value from storage.
        
        Args:
            data: Serialized bytes
            
        Returns:
            Deserialized value
        """
        try:
            # Parse format: [compression_flag][serialization_type][data]
            compression_flag = data[0:1]
            rest = data[1:]
            
            # Find separator
            separator_pos = rest.find(b':')
            if separator_pos == -1:
                raise ValueError("Invalid data format")
            
            serialization_type = rest[:separator_pos]
            payload = rest[separator_pos + 1:]
            
            # Decompress if needed
            if compression_flag == b'1':
                payload = gzip.decompress(payload)
            
            # Deserialize based on type
            if serialization_type == b'json':
                return json.loads(payload.decode('utf-8'))
            elif serialization_type == b'pickle':
                return pickle.loads(payload)
            else:
                raise ValueError(f"Unknown serialization type: {serialization_type}")
                
        except Exception as e:
            logger.error(f"Deserialization error: {e}")
            raise
    
    @staticmethod
    def _json_serializer(obj):
        """Custom JSON serializer for datetime objects."""
        if isinstance(obj, datetime):
            return obj.isoformat()
        raise TypeError(f"Object of type {type(obj)} is not JSON serializable")


# Global cache manager instance
cache_manager = CacheManager()