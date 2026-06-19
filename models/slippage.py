"""Simple slippage model with optional sklearn SGDRegressor partial_fit.

This provides a minimal online model interface: `update(X, y)` and
`predict(X)`. If scikit-learn is available an `SGDRegressor` is used with
`partial_fit`, otherwise a simple running-average model is used.
"""
from typing import List
try:
    from sklearn.linear_model import SGDRegressor
    import numpy as np
except Exception:
    SGDRegressor = None
    np = None


class SlippageModel:
    def __init__(self):
        if SGDRegressor is not None:
            self.model = SGDRegressor(max_iter=1000, tol=1e-3)
            self._inited = False
        else:
            self.model = None
            self.count = 0
            self.sum_w = 0.0

    def update(self, X: List[List[float]], y: List[float]):
        if self.model is not None:
            X_arr = np.array(X)
            y_arr = np.array(y)
            if not self._inited:
                # partial_fit requires an initial call with same dims; for regressors we can fit once
                self.model.fit(X_arr, y_arr)
                self._inited = True
            else:
                try:
                    self.model.partial_fit(X_arr, y_arr)
                except Exception:
                    # some models don't support partial_fit; fallback to fit
                    self.model.fit(X_arr, y_arr)
        else:
            # running average of y
            for val in y:
                self.count += 1
                self.sum_w += val

    def predict(self, X: List[List[float]]):
        if self.model is not None:
            return self.model.predict(X).tolist()
        else:
            if self.count == 0:
                return [0.0 for _ in X]
            avg = self.sum_w / self.count
            return [avg for _ in X]
