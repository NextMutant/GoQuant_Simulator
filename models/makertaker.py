"""Maker/Taker classification model using logistic regression.

This model predicts the probability of an order being maker vs taker based
on order book features like imbalance.
"""
try:
    from sklearn.linear_model import SGDClassifier
    import numpy as np
except Exception:
    SGDClassifier = None
    np = None


class MakerTakerModel:
    """Logistic regression model to predict maker vs taker probability.
    
    Features: [imbalance, spread, depth_ratio, ...]
    Target: 1 = maker, 0 = taker
    """

    def __init__(self):
        if SGDClassifier is not None:
            self.model = SGDClassifier(loss='log_loss', max_iter=1000, warm_start=True, random_state=42)
            self._inited = False
        else:
            self.model = None
            self.maker_count = 0
            self.taker_count = 0

    def update(self, X, y):
        """Update model with batch of features and labels.
        
        Args:
            X: list of feature vectors
            y: list of labels (1 = maker, 0 = taker)
        """
        if self.model is not None:
            X_arr = np.array(X)
            y_arr = np.array(y)
            if not self._inited:
                # Initialize with explicit classes
                self.model.fit(X_arr, y_arr)
                self._inited = True
            else:
                try:
                    self.model.partial_fit(X_arr, y_arr)
                except Exception:
                    self.model.fit(X_arr, y_arr)
        else:
            # count-based fallback
            for label in y:
                if label == 1:
                    self.maker_count += 1
                else:
                    self.taker_count += 1

    def predict_proba(self, X):
        """Predict probability of being maker.
        
        Args:
            X: list of feature vectors
        
        Returns:
            list of probabilities [0, 1]
        """
        if self.model is not None:
            try:
                X_arr = np.array(X)
                proba = self.model.predict_proba(X_arr)
                # proba[:, 1] is probability of class 1 (maker)
                return proba[:, 1].tolist()
            except Exception:
                return [0.5 for _ in X]
        else:
            total = self.maker_count + self.taker_count
            if total == 0:
                return [0.5 for _ in X]
            maker_prob = self.maker_count / total
            return [maker_prob for _ in X]
