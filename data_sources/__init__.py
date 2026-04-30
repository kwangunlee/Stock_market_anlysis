"""Data source layer — abstracts price/ticker data providers."""
from .base import DataSource, TickerInfo
from .factory import get_data_source

__all__ = ["DataSource", "TickerInfo", "get_data_source"]
