"""
Unified Orderbook Interface - Automatically chooses best available implementation.

This module provides a unified OrderBook interface that automatically selects
the fastest available implementation:

1. C++ implementation (via pybind11) - fastest for production
2. Optimized Python implementation - fallback for development
3. Legacy implementation - compatibility

Usage:
    from goquant_simulator.data.orderbook import OrderBook
    book = OrderBook()
    # Automatically uses the fastest available backend
"""

import os
import sys
from typing import List, Tuple, Optional

# Try to import C++ implementation first
_CPP_AVAILABLE = False
try:
    import orderbook_cpp
    _CPP_AVAILABLE = True
    print("✓ Using ultra-fast C++ orderbook implementation")
except ImportError:
    _CPP_AVAILABLE = False
    print("⚠ C++ orderbook not available, using optimized Python implementation")

# Performance monitoring
class LatencyStats:
    def __init__(self):
        self.min_latency_ns = float('inf')
        self.max_latency_ns = 0.0
        self.avg_latency_ns = 0.0
        self.operation_count = 0

    def update(self, latency_ns: float):
        self.operation_count += 1
        self.min_latency_ns = min(self.min_latency_ns, latency_ns)
        self.max_latency_ns = max(self.max_latency_ns, latency_ns)
        if self.operation_count == 1:
            self.avg_latency_ns = latency_ns
        else:
            self.avg_latency_ns = (self.avg_latency_ns * (self.operation_count - 1) + latency_ns) / self.operation_count

if _CPP_AVAILABLE:
    # C++ implementation wrapper
    class OrderBook:
        def __init__(self, max_depth: int = 1000):
            self._cpp_book = orderbook_cpp.FastOrderBook(max_depth)
            self.max_depth = max_depth
            self.lastUpdateId = None

        def apply_snapshot(self, bids: List[Tuple[str, str]], asks: List[Tuple[str, str]], lastUpdateId: int):
            self.lastUpdateId = int(lastUpdateId)
            self._cpp_book.apply_snapshot(bids, asks, lastUpdateId)

        def apply_update(self, bids: List[Tuple[str, str]], asks: List[Tuple[str, str]]):
            self._cpp_book.apply_update(bids, asks)

        def top_n(self, n: int = 5):
            return self._cpp_book.top_n(n)

        def get_stats(self):
            """Get C++ performance statistics."""
            cpp_stats = self._cpp_book.get_stats()
            stats = LatencyStats()
            stats.min_latency_ns = cpp_stats.min_latency_ns
            stats.max_latency_ns = cpp_stats.max_latency_ns
            stats.avg_latency_ns = cpp_stats.avg_latency_ns
            stats.operation_count = cpp_stats.operation_count
            return stats

else:
    # Optimized Python fallback implementation
    import array
    import math

    class OrderBook:
        def __init__(self, max_depth: int = 1000):
            self.max_depth = max_depth
            self.lastUpdateId = None
            self.bids = array.array('d')
            self.asks = array.array('d')
            self._stats = LatencyStats()

        def apply_snapshot(self, bids: List[Tuple[str, str]], asks: List[Tuple[str, str]], lastUpdateId: int):
            import time
            start_time = time.perf_counter_ns()

            self.lastUpdateId = int(lastUpdateId)
            self.bids = array.array('d')
            asks_arr = array.array('d')

            # Process bids and asks
            for p_str, q_str in bids:
                try:
                    price = float(p_str)
                    qty = float(q_str)
                    if qty > 0:
                        self.bids.append(price)
                        self.bids.append(qty)
                except ValueError:
                    continue

            for p_str, q_str in asks:
                try:
                    price = float(p_str)
                    qty = float(q_str)
                    if qty > 0:
                        asks_arr.append(price)
                        asks_arr.append(qty)
                except ValueError:
                    continue

            # Sort bids descending, asks ascending
            bids_sorted = sorted(zip(self.bids[::2], self.bids[1::2]), reverse=True)
            asks_sorted = sorted(zip(asks_arr[::2], asks_arr[1::2]))

            self.bids = array.array('d')
            for p, q in bids_sorted[:self.max_depth]:
                self.bids.append(p)
                self.bids.append(q)

            self.asks = array.array('d')
            for p, q in asks_sorted[:self.max_depth]:
                self.asks.append(p)
                self.asks.append(q)

            end_time = time.perf_counter_ns()
            self._stats.update(end_time - start_time)

        def apply_update(self, bids: List[Tuple[str, str]], asks: List[Tuple[str, str]]):
            import time
            start_time = time.perf_counter_ns()

            # Simple update - convert to dicts for easier manipulation
            bids_dict = {}
            asks_dict = {}

            # Convert arrays to dicts
            for i in range(0, len(self.bids), 2):
                bids_dict[self.bids[i]] = self.bids[i + 1]
            for i in range(0, len(self.asks), 2):
                asks_dict[self.asks[i]] = self.asks[i + 1]

            # Apply updates
            for p_str, q_str in bids:
                try:
                    price = float(p_str)
                    qty = float(q_str)
                    if qty > 0:
                        bids_dict[price] = qty
                    else:
                        bids_dict.pop(price, None)
                except ValueError:
                    continue

            for p_str, q_str in asks:
                try:
                    price = float(p_str)
                    qty = float(q_str)
                    if qty > 0:
                        asks_dict[price] = qty
                    else:
                        asks_dict.pop(price, None)
                except ValueError:
                    continue

            # Convert back to sorted arrays
            bids_sorted = sorted(bids_dict.items(), reverse=True)
            asks_sorted = sorted(asks_dict.items())

            self.bids = array.array('d')
            for p, q in bids_sorted[:self.max_depth]:
                self.bids.append(p)
                self.bids.append(q)

            self.asks = array.array('d')
            for p, q in asks_sorted[:self.max_depth]:
                self.asks.append(p)
                self.asks.append(q)

            end_time = time.perf_counter_ns()
            self._stats.update(end_time - start_time)

        def top_n(self, n: int = 5):
            bids = []
            asks = []

            for i in range(0, min(n * 2, len(self.bids)), 2):
        for p in reversed(self._prices):
            yield p, self._map[p]

    def top_n(self, n: int, reverse: bool = False):
        if reverse:
            return [(p, self._map[p]) for p in reversed(self._prices[-n:])]
        else:
            return [(p, self._map[p]) for p in self._prices[:n]]


class OrderBook(FastOrderBook):
    """Drop-in replacement with fast implementation."""
    pass
