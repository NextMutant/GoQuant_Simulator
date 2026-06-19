"""Async WebSocket client that streams Binance depth updates and enqueues ticks.

This client is written to be generic: it accepts a `tick_queue` (thread-safe
queue.Queue-like) and will push raw JSON-decoded messages into it. It runs
in an asyncio loop and can be started with `asyncio.run()` inside a thread.

Features:
- Automatic reconnect with exponential backoff on failures
- Graceful shutdown
- Fetches initial orderbook snapshot before streaming updates
"""
import asyncio
import json
import time
from websockets import connect
from typing import Callable
try:
    import aiohttp
except ImportError:
    aiohttp = None


async def fetch_orderbook_snapshot(symbol: str, limit: int = 100):
    """Fetch initial orderbook snapshot from Binance REST API.
    
    Args:
        symbol: trading pair (e.g. 'UNIUSDT')
        limit: depth limit (5, 10, 20, 50, 100, 500, 1000, 5000)
    
    Returns:
        dict with 'bids', 'asks', 'lastUpdateId' keys
    """
    if aiohttp is None:
        # Fallback to sync request if aiohttp not available
        try:
            import urllib.request
            import urllib.parse
            url = f"https://api.binance.com/api/v3/depth?symbol={symbol.upper()}&limit={limit}"
            with urllib.request.urlopen(url, timeout=10) as response:
                data = json.loads(response.read().decode())
                return data
        except Exception as e:
            print(f"Failed to fetch snapshot (urllib): {e}")
            return None
    
    # Use aiohttp for async request
    try:
        url = f"https://api.binance.com/api/v3/depth?symbol={symbol.upper()}&limit={limit}"
        async with aiohttp.ClientSession() as session:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as response:
                if response.status == 200:
                    data = await response.json()
                    return data
                else:
                    print(f"Failed to fetch snapshot: HTTP {response.status}")
                    return None
    except Exception as e:
        print(f"Failed to fetch snapshot (aiohttp): {e}")
        return None


async def binance_depth_stream(symbol: str, tick_queue, stop_event=None, max_retries: int = 5):
    """Connect to Binance depth websocket for `symbol` and push messages.
    
    First fetches an initial orderbook snapshot, then streams incremental updates.

    Args:
        symbol: trading pair (e.g. 'UNIUSDT')
        tick_queue: a queue.Queue-like object supporting put(item)
        stop_event: optional threading.Event to signal stop
        max_retries: max reconnect attempts before giving up
    """
    # Fetch initial snapshot
    print(f"Fetching initial orderbook snapshot for {symbol}...")
    snapshot = await fetch_orderbook_snapshot(symbol, limit=100)
    if snapshot:
        # Add snapshot to queue
        snapshot['_recv_ts'] = time.perf_counter()
        snapshot['_is_snapshot'] = True  # Mark as snapshot for processor
        try:
            tick_queue.put(snapshot)
            print(f"Initial snapshot loaded: {len(snapshot.get('bids', []))} bids, {len(snapshot.get('asks', []))} asks")
        except Exception as e:
            print(f"Failed to enqueue snapshot: {e}")
    else:
        print("Warning: Could not fetch initial snapshot. Orderbook will build from updates only.")
    
    pair = symbol.lower()
    ws_url = f"wss://stream.binance.com:9443/ws/{pair}@depth"
    
    retry_count = 0
    base_wait = 1  # seconds
    
    while (stop_event is None or not stop_event.is_set()) and retry_count < max_retries:
        try:
            async with connect(ws_url) as ws:
                retry_count = 0  # reset on successful connection
                async for raw in ws:
                    if stop_event is not None and stop_event.is_set():
                        break
                    # decode JSON and add timestamp
                    try:
                        data = json.loads(raw)
                    except Exception:
                        continue
                    data['_recv_ts'] = time.perf_counter()
                    try:
                        tick_queue.put(data)
                    except Exception:
                        # if queue blocked or closed, ignore
                        pass
        except Exception as e:
            retry_count += 1
            if retry_count >= max_retries:
                print(f"Max reconnection attempts ({max_retries}) reached. Stopping.")
                break
            wait_time = base_wait * (2 ** (retry_count - 1))  # exponential backoff
            print(f"Websocket error: {e}. Retrying in {wait_time}s (attempt {retry_count}/{max_retries})")
            await asyncio.sleep(wait_time)
