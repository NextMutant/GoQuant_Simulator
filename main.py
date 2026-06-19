"""Main entrypoint for GoQuant simulator.

This file provides a simple CLI runner that starts the websocket reader in
an asyncio thread, starts the processor thread, and prints top-of-book and
metrics to stdout. If PyQt5 is available, a GUI module can be added later.
"""
import threading
import asyncio
import time
import sys
from queue import Queue

from goquant_simulator.io.queue_manager import QueueLatest
from goquant_simulator.io.websocket_client import binance_depth_stream
from goquant_simulator.engine.processor import TickProcessor
from goquant_simulator.engine.metrics_logger import MetricsLogger


def start_ws_loop(symbol: str, tick_queue: Queue, stop_event):
    """Start an asyncio loop that runs the binance_depth_stream coroutine."""
    async def runner():
        # buffer messages in background; this will run until cancelled
        try:
            await binance_depth_stream(symbol, tick_queue, stop_event=stop_event)
        except Exception as e:
            print("Websocket loop exited:", e)

    asyncio.run(runner())


def run_headless(symbol: str = 'UNIUSDT'):
    tick_queue = QueueLatest(maxsize=2000)
    out_queue = Queue()
    stop_event = threading.Event()
    
    # initialize metrics logger
    metrics_logger = MetricsLogger(log_dir="logs", filename=f"metrics_{symbol}.csv")

    # start websocket reader in a background thread running its own loop
    ws_thread = threading.Thread(target=start_ws_loop, args=(symbol, tick_queue, stop_event), daemon=True)
    ws_thread.start()

    processor = TickProcessor(tick_queue, out_queue=out_queue, batch_size=50)
    processor.start()

    print(f"Started GoQuant headless for {symbol}. Press Ctrl-C to stop.")
    try:
        while True:
            try:
                out = out_queue.get(timeout=1.0)
            except Exception:
                continue
            ts = time.strftime('%H:%M:%S', time.localtime(out['ts']))
            avg_stream = out['metrics'].get('avg_stream_latency_ms')
            avg_processing = out['metrics'].get('avg_processing_latency_ms')
            if avg_processing is not None and avg_stream is not None and avg_processing > avg_stream:
                print(f"Avg Stream Latency: {avg_stream:.2f} ms, Avg Processing Latency: {avg_processing:.2f} ms")
            avg_lat = out['metrics'].get('avg_latency_ms')
            avg_lat_str = f"{avg_lat:.2f}" if avg_lat is not None else 'N/A'
            print(f"[{ts}] Top bids/asks (top5) - ticks_processed={out['metrics']['ticks_processed']} avg_latency_ms={avg_lat_str}")
            print('BIDS:')
            for p, q in out['bids']:
                print(f"  {p}  {q}")
            print('ASKS:')
            for p, q in out['asks']:
                print(f"  {p}  {q}")
            print('---')
            
            # log to CSV
            metrics_logger.log_tick(out['bids'], out['asks'], out['metrics'])

    except KeyboardInterrupt:
        print('Stopping...')
        stop_event.set()
        processor.stop()
        try:
            processor.join(timeout=2.0)
        except Exception:
            pass
        metrics_logger.close()
        print("Metrics logged to logs/metrics_*.csv")


if __name__ == '__main__':
    symbol = sys.argv[1] if len(sys.argv) > 1 else 'UNIUSDT'
    run_headless(symbol)
