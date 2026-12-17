"""Model registry and training contracts."""

from .registry import ARCHITECTURES, ArchitectureSpec, get_architecture

__all__ = ["ARCHITECTURES", "ArchitectureSpec", "get_architecture"]
