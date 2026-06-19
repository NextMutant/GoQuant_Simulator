"""PyQt5 GUI for GoQuant Trading Simulator.

This provides a professional desktop interface with:
- Real-time orderbook depth visualization (top N levels)
- Latency metrics display
- Model outputs (slippage, impact, fees)
- Control buttons (start, stop, settings)
"""
try:
    from PyQt5.QtWidgets import (
        QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
        QTableWidget, QTableWidgetItem, QSpinBox, QComboBox, QGroupBox,
        QApplication, QStatusBar, QMenuBar, QAction, QDoubleSpinBox
    )
    from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QObject
    from PyQt5.QtGui import QFont, QColor
    HAS_PYQT = True
except Exception:
    HAS_PYQT = False


if HAS_PYQT:
    class OutputSignals(QObject):
        """Signals for thread-safe communication from processor to GUI."""
        update_display = pyqtSignal(dict)

    class MainWindow(QMainWindow):
        """Main PyQt5 window for GoQuant simulator."""

        def __init__(self, out_queue, tick_queue, processor=None):
            super().__init__()
            self.out_queue = out_queue
            self.tick_queue = tick_queue
            self.processor = processor
            self.signals = OutputSignals()
            self.signals.update_display.connect(self.on_update)
            
            self.init_ui()
            
            # timer to poll queue
            self.timer = QTimer()
            self.timer.timeout.connect(self.poll_queue)
            self.timer.start(100)

        def init_ui(self):
            """Initialize UI elements."""
            self.setWindowTitle('GoQuant Trading Simulator')
            self.setGeometry(100, 100, 1400, 900)
            
            central = QWidget()
            self.setCentralWidget(central)
            layout = QVBoxLayout()
            
            # Top control bar
            ctrl_layout = QHBoxLayout()
            
            self.symbol_combo = QComboBox()
            self.symbol_combo.addItems(['UNIUSDT', 'BTCUSDT', 'ETHUSDT'])
            ctrl_layout.addWidget(QLabel('Symbol:'))
            ctrl_layout.addWidget(self.symbol_combo)
            
            self.depth_spin = QSpinBox()
            self.depth_spin.setValue(10)
            self.depth_spin.setMinimum(1)
            self.depth_spin.setMaximum(100)
            ctrl_layout.addWidget(QLabel('Orderbook Depth:'))
            ctrl_layout.addWidget(self.depth_spin)
            
            self.start_btn = QPushButton('Start')
            self.stop_btn = QPushButton('Stop')
            ctrl_layout.addWidget(self.start_btn)
            ctrl_layout.addWidget(self.stop_btn)
            ctrl_layout.addStretch()
            
            layout.addLayout(ctrl_layout)
            
            # Orderbook display
            ob_group = QGroupBox('L2 Orderbook')
            ob_layout = QHBoxLayout()
            
            # Bids table
            self.bids_table = QTableWidget()
            self.bids_table.setColumnCount(2)
            self.bids_table.setHorizontalHeaderLabels(['Price', 'Qty'])
            self.bids_table.setRowCount(20)
            ob_layout.addWidget(QLabel('BIDS'), 0, Qt.AlignCenter)
            ob_layout.addWidget(self.bids_table)
            
            # Asks table
            self.asks_table = QTableWidget()
            self.asks_table.setColumnCount(2)
            self.asks_table.setHorizontalHeaderLabels(['Price', 'Qty'])
            self.asks_table.setRowCount(20)
            ob_layout.addWidget(QLabel('ASKS'), 0, Qt.AlignCenter)
            ob_layout.addWidget(self.asks_table)
            
            ob_group.setLayout(ob_layout)
            layout.addWidget(ob_group)
            
            # Latency metrics display
            latency_group = QGroupBox('Latency Metrics (ms)')
            latency_layout = QHBoxLayout()
            
            self.latency_labels = {}
            latency_keys = [
                'stream_latency_ms', 'avg_stream_latency_ms',
                'processing_latency_ms', 'avg_processing_latency_ms'
            ]
            for key in latency_keys:
                latency_layout.addWidget(QLabel(f'{key}:'))
                label = QLabel('N/A')
                label.setFont(QFont('Courier', 9))
                latency_layout.addWidget(label)
                self.latency_labels[key] = label
            
            latency_group.setLayout(latency_layout)
            layout.addWidget(latency_group)
            
            # Other metrics display
            metrics_group = QGroupBox('Processing Metrics')
            metrics_layout = QHBoxLayout()
            
            self.metrics_labels = {}
            for key in ['ticks_processed']:
                metrics_layout.addWidget(QLabel(f'{key}:'))
                label = QLabel('0')
                label.setFont(QFont('Courier', 10))
                metrics_layout.addWidget(label)
                self.metrics_labels[key] = label
            
            metrics_group.setLayout(metrics_layout)
            layout.addWidget(metrics_group)
            
            # Order Simulator section
            order_group = QGroupBox('Order Simulator - Predict Slippage, Fees & Impact')
            order_layout = QHBoxLayout()
            
            # Symbol
            order_layout.addWidget(QLabel('Symbol:'))
            self.order_symbol = QComboBox()
            self.order_symbol.addItems(['UNIUSDT', 'BTCUSDT', 'ETHUSDT', 'BNBUSDT', 'DOGEUSDT'])
            order_layout.addWidget(self.order_symbol)
            
            # Quantity
            order_layout.addWidget(QLabel('Quantity:'))
            self.order_quantity = QDoubleSpinBox()
            self.order_quantity.setMinimum(0.001)
            self.order_quantity.setMaximum(10000)
            self.order_quantity.setValue(100.0)
            self.order_quantity.setDecimals(4)
            order_layout.addWidget(self.order_quantity)
            
            # Price (reference)
            order_layout.addWidget(QLabel('Price:'))
            self.order_price = QDoubleSpinBox()
            self.order_price.setMinimum(0.001)
            self.order_price.setMaximum(100000)
            self.order_price.setValue(5.5)
            self.order_price.setDecimals(4)
            order_layout.addWidget(self.order_price)
            
            # Order Type
            order_layout.addWidget(QLabel('Type:'))
            self.order_type = QComboBox()
            self.order_type.addItems(['Maker', 'Taker'])
            order_layout.addWidget(self.order_type)
            
            # Simulate button
            self.simulate_btn = QPushButton('Simulate Order')
            self.simulate_btn.setStyleSheet("background-color: #4CAF50; color: white; font-weight: bold; padding: 5px;")
            self.simulate_btn.clicked.connect(self.simulate_order)
            order_layout.addWidget(self.simulate_btn)
            
            order_group.setLayout(order_layout)
            layout.addWidget(order_group)
            
            # Order Results section
            results_group = QGroupBox('Order Predictions')
            results_layout = QHBoxLayout()
            
            self.order_results = {}
            for key in ['Expected Slippage', 'Expected Fees', 'Market Impact', 'Total Cost']:
                results_layout.addWidget(QLabel(f'{key}:'))
                label = QLabel('N/A')
                label.setFont(QFont('Courier', 10))
                results_layout.addWidget(label)
                self.order_results[key] = label
            
            results_group.setLayout(results_layout)
            layout.addWidget(results_group)
            
            central.setLayout(layout)
            
            # Status bar
            self.statusBar().showMessage('Ready')

        def poll_queue(self):
            """Poll the output queue for new data."""
            try:
                out = self.out_queue.get(block=False)
                self.signals.update_display.emit(out)
            except Exception:
                pass

        def on_update(self, data):
            """Handle update signal from processor."""
            bids = data.get('bids', [])
            asks = data.get('asks', [])
            metrics = data.get('metrics', {})
            
            # Get current depth from spinbox
            depth = self.depth_spin.value()
            
            # Resize tables based on selected depth
            self.bids_table.setRowCount(depth)
            self.asks_table.setRowCount(depth)
            
            # update bids table
            for i in range(depth):
                if i < len(bids):
                    p, q = bids[i]
                    self.bids_table.setItem(i, 0, QTableWidgetItem(str(p)))
                    self.bids_table.setItem(i, 1, QTableWidgetItem(str(q)))
                else:
                    self.bids_table.setItem(i, 0, QTableWidgetItem(''))
                    self.bids_table.setItem(i, 1, QTableWidgetItem(''))
            
            # update asks table
            for i in range(depth):
                if i < len(asks):
                    p, q = asks[i]
                    self.asks_table.setItem(i, 0, QTableWidgetItem(str(p)))
                    self.asks_table.setItem(i, 1, QTableWidgetItem(str(q)))
                else:
                    self.asks_table.setItem(i, 0, QTableWidgetItem(''))
                    self.asks_table.setItem(i, 1, QTableWidgetItem(''))
            
            # Update latency labels
            for key in self.latency_labels:
                if key in metrics:
                    val = metrics[key]
                    if val is not None:
                        self.latency_labels[key].setText(f'{val:.4f}')
                    else:
                        self.latency_labels[key].setText('N/A')
            
            # Update other metrics
            for key, label in self.metrics_labels.items():
                val = metrics.get(key)
                if val is not None:
                    if isinstance(val, float):
                        label.setText(f'{val:.4f}')
                    else:
                        label.setText(str(val))
                else:
                    label.setText('N/A')
            
            self.statusBar().showMessage(f"Updated at {data.get('ts')}")

        def simulate_order(self):
            """Simulate an order and calculate expected slippage, fees, and impact."""
            try:
                from goquant_simulator.models.slippage import SlippageModel
                from goquant_simulator.models.impact import AlmgrenChrissModel
                from goquant_simulator.models.fees import FeeModel
                
                quantity = self.order_quantity.value()
                price = self.order_price.value()
                is_maker = self.order_type.currentText() == 'Maker'
                
                # Validate inputs
                if quantity <= 0 or price <= 0:
                    self.order_results['Expected Slippage'].setText('Invalid input')
                    return
                
                # Get current mid price from orderbook (for reference)
                mid_price = price
                
                # Calculate slippage - if model not trained, use simple formula
                try:
                    slippage_model = SlippageModel()
                    # Train with dummy data if not yet trained
                    if not hasattr(slippage_model, '_trained'):
                        slippage_model.update([[0.1, 0.01]], [0.001])
                        slippage_model._trained = True
                    
                    imbalance = 0.1  # Placeholder
                    spread = 0.01  # Default spread
                    slippage = slippage_model.predict([[imbalance, spread]])[0]
                except:
                    # Fallback: simple formula
                    slippage = 0.0005
                
                slippage_cost = slippage * quantity * mid_price
                
                # Calculate fees
                fee_model = FeeModel()
                fee = fee_model.compute_fee(quantity, mid_price, is_maker=is_maker)
                
                # Calculate market impact
                impact_model = AlmgrenChrissModel()
                market_impact = impact_model.impact_cost(quantity)
                
                # Total cost
                total_cost = slippage_cost + fee + market_impact
                
                # Update display
                self.order_results['Expected Slippage'].setText(f'{slippage_cost:.6f}')
                self.order_results['Expected Fees'].setText(f'{fee:.6f}')
                self.order_results['Market Impact'].setText(f'{market_impact:.6f}')
                self.order_results['Total Cost'].setText(f'{total_cost:.6f}')
                
                print(f"Order simulated: {quantity} @ {price} ({is_maker})")
                print(f"  Slippage: {slippage_cost:.6f}")
                print(f"  Fees: {fee:.6f}")
                print(f"  Impact: {market_impact:.6f}")
                print(f"  Total: {total_cost:.6f}")
                
            except Exception as e:
                error_msg = str(e)[:30]
                print(f"Order simulation error: {error_msg}")
                import traceback
                traceback.print_exc()
                for key in self.order_results:
                    self.order_results[key].setText(f'Error: {error_msg}')

else:
    class MainWindow:
        def __init__(self, *args, **kwargs):
            raise RuntimeError("PyQt5 not installed. Install via: pip install PyQt5")
