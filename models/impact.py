"""Market impact model using Almgren-Chriss framework.

The AC model decomposes execution cost into:
  - Temporary impact: η * v_t (recovers instantly)
  - Permanent impact: θ * (X_0 - X_t) (moves the mid-price)

Total cost ≈ η * ∫(v_t)^2 dt + 0.5 * θ * X_0^2 / T

For simplicity, we compute cost as:
  cost = η * (size^2) + 0.5 * θ * (size^2)
"""


class AlmgrenChrissModel:
    """Almgren-Chriss market impact model.
    
    Parameters:
    - eta: temporary impact coefficient (default 1e-5)
    - theta: permanent impact coefficient (default 1e-6)
    """

    def __init__(self, eta: float = 1e-5, theta: float = 1e-6):
        self.eta = eta
        self.theta = theta

    def impact_cost(self, size: float) -> float:
        """Compute market impact cost for a given trade size.
        
        Args:
            size: order size (e.g., in base units)
        
        Returns:
            Estimated impact cost in price units (to multiply by mid-price for currency)
        """
        temporary = self.eta * (size ** 2)
        permanent = 0.5 * self.theta * (size ** 2)
        return temporary + permanent

    def predict(self, X):
        """Batch predict impact for a list of sizes.
        
        Args:
            X: list of [size] or list of lists
        
        Returns:
            list of impact costs
        """
        if not X:
            return []
        # handle both single and batch
        if isinstance(X[0], (list, tuple)):
            # batch of features; assume first feature is size
            return [self.impact_cost(float(row[0])) for row in X]
        else:
            # single feature vector
            return [self.impact_cost(float(x)) for x in X]
