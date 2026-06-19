# GoQuant Trading Simulator

A real-time cryptocurrency L2 orderbook simulator that streams live market data from Binance and models trade execution costs — slippage, market impact, and fees.

## Features

- **Live L2 Orderbook** — streams Binance WebSocket depth updates with an initial REST snapshot, auto-reconnects with exponential backoff
- **Multi-threaded Pipeline** — WebSocket reader, tick processor, and GUI/CLI output run on separate threads with a lock-free queue
- **Execution Cost Models**
  - Slippage — online `SGDRegressor` trained incrementally on live spread/imbalance features
  - Market Impact — Almgren-Chriss model (temporary + permanent impact)
  - Fee Model — OKX VIP fee tiers (VIP0–VIP9) based on 30-day trading volume
  - Maker/Taker Classifier — `SGDClassifier` on orderbook imbalance features
- **Two Run Modes** — headless CLI (prints top-of-book + metrics to stdout) or PyQt5 GUI (live orderbook tables, latency dashboard, order simulator panel)
- **Metrics Logging** — saves tick-level latency and orderbook data to `logs/metrics_<symbol>.csv`
- **C++ Orderbook Core** — high-performance orderbook in C++ with Python bindings (`data/orderbook.cpp`, `data/orderbook.hpp`)

## Project Structure

```
goquant_simulator/
├── main.py                  # CLI entry point (headless mode)
├── gui_main.py              # GUI entry point (PyQt5)
├── data/
│   ├── orderbook.py         # Python orderbook implementation
│   ├── orderbook.cpp        # C++ orderbook core
│   ├── orderbook.hpp        # C++ orderbook header
│   └── orderbook_bindings.cpp  # pybind11 bindings
├── engine/
│   ├── processor.py         # TickProcessor thread
│   └── metrics_logger.py    # CSV metrics logger
├── io/
│   ├── websocket_client.py  # Binance WebSocket + REST snapshot client
│   └── queue_manager.py     # Thread-safe queue with latest-only semantics
├── models/
│   ├── slippage.py          # SGDRegressor slippage model
│   ├── impact.py            # Almgren-Chriss market impact model
│   ├── fees.py              # OKX VIP fee tier model
│   └── makertaker.py        # SGDClassifier maker/taker model
└── ui/
    └── main_window.py       # PyQt5 main window
```

## Requirements

- Python 3.9+
- `websockets` — WebSocket client
- `aiohttp` — async REST requests (optional but recommended)
- `scikit-learn` — ML models for slippage and maker/taker prediction
- `numpy` — numeric operations
- `PyQt5` — GUI mode only

## Installation

```bash
# Clone the repo
git clone https://github.com/ManavChauhan123/goquant_simulator.git
cd goquant_simulator

# Install dependencies
pip install websockets aiohttp scikit-learn numpy

# For GUI mode
pip install PyQt5
```

## How to Run

### CLI (Headless) Mode

Streams live data to stdout and logs metrics to CSV.

```bash
# Default symbol: UNIUSDT
python -m goquant_simulator.main

# Custom symbol
python -m goquant_simulator.main BTCUSDT
```

Output example:
```
Fetching initial orderbook snapshot for UNIUSDT...
Initial snapshot loaded: 100 bids, 100 asks
Started GoQuant headless for UNIUSDT. Press Ctrl-C to stop.
[14:23:01] Top bids/asks (top5) - ticks_processed=50 avg_latency_ms=0.12
BIDS:
  7.23450000  12.50000000
  ...
```

Press `Ctrl-C` to stop. Metrics are saved to `logs/metrics_<symbol>.csv`.

### GUI Mode

Requires PyQt5. Opens a desktop window with live orderbook tables, latency dashboard, and an order simulator.

```bash
# Default symbol: UNIUSDT
python -m goquant_simulator.gui_main

# Custom symbol
python -m goquant_simulator.gui_main ETHUSDT
```

The GUI provides:
- Real-time bid/ask tables (configurable depth 1–100 levels)
- Stream and processing latency metrics in milliseconds
- Order simulator: enter quantity, price, and order type (Maker/Taker) to compute expected slippage, fees, and market impact

## Supported Symbols

Any Binance spot trading pair, e.g. `UNIUSDT`, `BTCUSDT`, `ETHUSDT`, `BNBUSDT`, `DOGEUSDT`.

## Models Overview

| Model | Algorithm | Purpose |
|---|---|---|
| Slippage | SGDRegressor (online) | Predicts expected slippage from spread/imbalance |
| Market Impact | Almgren-Chriss | Temporary + permanent impact cost for a given order size |
| Fees | OKX VIP rule-based | Maker/taker fees based on 30-day volume tier (VIP0–VIP9) |
| Maker/Taker | SGDClassifier (online) | Classifies order as likely maker or taker |
