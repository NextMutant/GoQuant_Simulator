"""GUI entry point for GoQuant simulator (requires PyQt5)."""
import sys
import os
import threading
import asyncio
from queue import Queue

# Add package to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from PyQt5.QtWidgets import QApplication
except ImportError:
    print("PyQt5 not installed. Install with: pip install PyQt5")
    sys.exit(1)

from goquant_simulator.ui.main_window import MainWindow
from goquant_simulator.io.queue_manager import QueueLatest
from goquant_simulator.io.websocket_client import binance_depth_stream
from goquant_simulator.engine.processor import TickProcessor


def start_ws_loop(symbol: str, tick_queue: Queue, stop_event):
    """Start an asyncio loop that runs the binance_depth_stream coroutine."""
    async def runner():
        try:
            await binance_depth_stream(symbol, tick_queue, stop_event=stop_event)
        except Exception as e:
            print("Websocket loop exited:", e)

    asyncio.run(runner())


def run_gui(symbol: str = 'UNIUSDT'):
    """Run the PyQt5 GUI version."""
    app = QApplication(sys.argv)
    
    tick_queue = QueueLatest(maxsize=2000)
    out_queue = Queue()
    stop_event = threading.Event()
    
    # start websocket reader in a background thread
    ws_thread = threading.Thread(target=start_ws_loop, args=(symbol, tick_queue, stop_event), daemon=True)
    ws_thread.start()
    
    processor = TickProcessor(tick_queue, out_queue=out_queue, batch_size=5, display_depth=10)
    processor.start()
    
    # create main window
    window = MainWindow(out_queue, tick_queue, processor)
    window.show()
    
    # connect button signals
    window.start_btn.clicked.connect(lambda: print("Start clicked"))
    window.stop_btn.clicked.connect(lambda: (
        stop_event.set(),
        processor.stop()
    ))
    
    # Update processor display depth when spinbox changes
    window.depth_spin.valueChanged.connect(lambda val: setattr(processor, 'display_depth', val))
    
    sys.exit(app.exec_())


if __name__ == '__main__':
    symbol = sys.argv[1] if len(sys.argv) > 1 else 'UNIUSDT'
    run_gui(symbol)
