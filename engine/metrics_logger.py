"""Metrics logging to CSV for persistence and analysis."""
import csv
import time
from pathlib import Path


class MetricsLogger:
    """Log top-of-book and latency metrics to a CSV file."""

    def __init__(self, log_dir: str = "logs", filename: str = "metrics.csv"):
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(exist_ok=True)
        self.filepath = self.log_dir / filename
        self.csv_writer = None
        self._init_csv()

    def _init_csv(self):
        """Initialize CSV file with headers."""
        mode = 'a' if self.filepath.exists() else 'w'
        self.csv_file = open(self.filepath, mode, newline='')
        self.csv_writer = csv.writer(self.csv_file)
        if mode == 'w':
            self.csv_writer.writerow([
                'timestamp',
                'best_bid_price',
                'best_bid_qty',
                'best_ask_price',
                'best_ask_qty',
                'spread',
                'mid_price',
                'avg_latency_ms',
                'min_latency_ms',
                'max_latency_ms',
                'ticks_processed',
            ])
            self.csv_file.flush()

    def log_tick(self, bids, asks, metrics):
        """Log a tick snapshot.
        
        Args:
            bids: list of (price, qty) tuples
            asks: list of (price, qty) tuples
            metrics: dict with 'avg_latency_ms', 'min_latency_ms', etc.
        """
        try:
            best_bid = (float(bids[0][0]), float(bids[0][1])) if bids else (None, None)
            best_ask = (float(asks[0][0]), float(asks[0][1])) if asks else (None, None)
            
            if best_bid[0] and best_ask[0]:
                spread = best_ask[0] - best_bid[0]
                mid = (best_bid[0] + best_ask[0]) / 2.0
            else:
                spread = None
                mid = None

            row = [
                time.time(),
                best_bid[0],
                best_bid[1],
                best_ask[0],
                best_ask[1],
                spread,
                mid,
                metrics.get('avg_latency_ms'),
                metrics.get('min_latency_ms'),
                metrics.get('max_latency_ms'),
                metrics.get('ticks_processed'),
            ]
            self.csv_writer.writerow(row)
            self.csv_file.flush()
        except Exception:
            pass

    def close(self):
        """Close the CSV file."""
        if self.csv_file:
            self.csv_file.close()

    def __del__(self):
        self.close()
