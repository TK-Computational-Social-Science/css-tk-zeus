"""Model access: one OpenAI-compatible backend for every provider, logged through LLMClient."""

from .backends import Backend, BackendError, Generation, MockBackend, OpenAICompatibleBackend
from .client import BudgetExceeded, LLMClient, cache_key, parallel_map
from .registry import ModelRegistry, ModelSpec, load_env

__all__ = [
    "Backend",
    "BackendError",
    "BudgetExceeded",
    "Generation",
    "LLMClient",
    "MockBackend",
    "ModelRegistry",
    "ModelSpec",
    "OpenAICompatibleBackend",
    "cache_key",
    "load_env",
    "parallel_map",
]
