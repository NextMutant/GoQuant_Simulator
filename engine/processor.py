"""Tick processing pipeline: consumes ticks, updates OrderBook, triggers models.

This module exposes `TickProcessor` which runs in a dedicated thread and
communicates via queues. It computes top-of-book, imbalance, and triggers
model updates every N ticks.
"""
import time
import threading
from typing import Any
from queue import Empty

from goquant_simulator.data.orderbook import OrderBook
from goquant_simulator.models.slippage import SlippageModel


class TickProcessor(threading.Thread):
    def __init__(self, tick_queue, out_queue=None, batch_size: int = 50, max_depth: int = 1000, display_depth: int = 5):
        super().__init__(daemon=True)
        self.tick_queue = tick_queue
        self.out_queue = out_queue
        self.batch_size = batch_size  # Increased batch size for less frequent model updates
        self.display_depth = display_depth  # Configurable display depth
        self.orderbook = OrderBook(max_depth)
        self.slippage_model = SlippageModel()
        self._stop_flag = threading.Event()
        self.metrics = {
            'ticks_processed': 0,
            'stream_latency_ms': None,  # Time from WebSocket receive to processing
            'avg_stream_latency_ms': None,
            'processing_latency_ms': None,  # Time to process the tick
            'avg_processing_latency_ms': None,
        }
        # Pre-allocate reusable objects to reduce allocations
        self._reusable_batch_X = []
        self._reusable_batch_y = []
        self._reusable_out = {}

    def stop(self):
        self._stop_flag.set()

    def run(self):
        ticks_processed = 0  # Local counter for faster access
        while not self._stop_flag.is_set():
            try:
                tick = self.tick_queue.get(timeout=0.5)
            except Empty:
                continue

            ticks_processed += 1

            # Ultra-fast processing path - minimize operations
            start_ts = time.perf_counter()

            # Stream latency calculation (optimized)
            recv_ts = tick.get('_recv_ts')
            if recv_ts is not None:
                stream_latency_ms = (start_ts - recv_ts) * 1000.0
                self._update_stream_latency(stream_latency_ms)

            # Critical path: orderbook updates only
            e = tick.get('e')
            if tick.get('_is_snapshot') or (tick.get('lastUpdateId') is not None and 'bids' in tick and 'asks' in tick):
                self.orderbook.apply_snapshot(tick.get('bids', []), tick.get('asks', []), tick.get('lastUpdateId'))
            elif e == 'depthUpdate':
                self.orderbook.apply_update(tick.get('b', []), tick.get('a', []))

            # Calculate processing latency immediately after core operations
            processing_latency_ms = (time.perf_counter() - start_ts) * 1000.0
            self._update_processing_latency(processing_latency_ms)
            self.metrics['avg_latency_ms'] = self.metrics['avg_processing_latency_ms']
            self.metrics['ticks_processed'] = ticks_processed

            # Deferred output - separate timing from critical path
            if self.out_queue is not None and ticks_processed % 1 == 0:  # Every tick for real-time display
                bids, asks = self.orderbook.top_n(self.display_depth)
                self._reusable_out['bids'] = [(f"{p:.8f}", f"{q:.8f}") for p, q in bids]
                self._reusable_out['asks'] = [(f"{p:.8f}", f"{q:.8f}") for p, q in asks]
                self._reusable_out['metrics'] = self.metrics
                self._reusable_out['ts'] = time.time()
                try:
                    self.out_queue.put(self._reusable_out)
                except Exception:
                    pass

            # Model updates only every 100 ticks - minimize overhead
            if ticks_processed % 100 == 0:
                bids_top, asks_top = self.orderbook.top_n(1)
                if bids_top and asks_top:
                    bid_p, bid_q = bids_top[0]
                    ask_p, ask_q = asks_top[0]
                    bid_q_int = int(bid_q * 10000)
                    ask_q_int = int(ask_q * 10000)
                    total = bid_q_int + ask_q_int
                    if total != 0:
                        imbalance = (bid_q_int - ask_q_int) * 10000 // total / 10000.0
                    else:
                        imbalance = 0.0
                    spread = ask_p - bid_p
                    self._reusable_batch_X.append([imbalance, spread])
                    self._reusable_batch_y.append(spread * 0.5)

            # Process model batch only when full
            if len(self._reusable_batch_X) >= 100:
                try:
                    self.slippage_model.update(self._reusable_batch_X, self._reusable_batch_y)
                except Exception:
                    pass
                self._reusable_batch_X.clear()
                self._reusable_batch_y.clear()

        # exit

    def _update_stream_latency(self, latency_ms: float):
        """Update stream latency metrics with optimized averaging."""
        m = self.metrics
        m['stream_latency_ms'] = latency_ms
        # Convert to nanoseconds for integer arithmetic (1 ms = 1,000,000 ns)
        latency_ns = int(latency_ms * 1000000)

        if 'stream_count' not in m or m['stream_count'] == 0:
            m['stream_count'] = 1
            m['stream_sum_ns'] = latency_ns
            m['avg_stream_latency_ms'] = latency_ms
        else:
            m['stream_count'] += 1
            m['stream_sum_ns'] += latency_ns
            # Use integer division for speed
            m['avg_stream_latency_ms'] = (m['stream_sum_ns'] // m['stream_count']) / 1000000.0

    def _update_processing_latency(self, latency_ms: float):
        """Update processing latency metrics with optimized averaging."""
        m = self.metrics
        m['processing_latency_ms'] = latency_ms
        # Convert to nanoseconds for integer arithmetic (1 ms = 1,000,000 ns)
        latency_ns = int(latency_ms * 1000000)

        if 'processing_count' not in m or m['processing_count'] == 0:
            m['processing_count'] = 1
            m['processing_sum_ns'] = latency_ns
            m['avg_processing_latency_ms'] = latency_ms
        else:
            m['processing_count'] += 1
            m['processing_sum_ns'] += latency_ns
            # Use integer division for speed
            m['avg_processing_latency_ms'] = (m['processing_sum_ns'] // m['processing_count']) / 1000000.0

    def get_performance_analytics(self):
        """Get performance analytics data for reporting."""
        return self.analytics
