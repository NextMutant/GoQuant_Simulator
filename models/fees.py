"""Rule-based fee model for different fee tiers."""


class FeeModel:
    """OKX-specific fee computation based on fee tier and trade size.

    OKX fee tiers based on 30-day trading volume in USD.
    Rates: https://www.okx.com/fees
    """

    def __init__(self, fee_tiers: dict = None):
        """Initialize OKX fee tiers.

        Args:
            fee_tiers: dict mapping tier name to (volume_threshold_usd, maker_rate, taker_rate)
                      Volume thresholds are in USD for 30-day trading volume
        """
        if fee_tiers is None:
            # OKX VIP fee tiers (as of 2024) - based on 30-day trading volume in USD
            self.fee_tiers = {
                'vip0': (0, 0.0010, 0.0015),        # 0.10% maker, 0.15% taker (default)
                'vip1': (50000, 0.0008, 0.0012),     # 0.08% maker, 0.12% taker (≥$50K)
                'vip2': (100000, 0.0006, 0.0010),    # 0.06% maker, 0.10% taker (≥$100K)
                'vip3': (250000, 0.0004, 0.0008),    # 0.04% maker, 0.08% taker (≥$250K)
                'vip4': (500000, 0.0002, 0.0006),    # 0.02% maker, 0.06% taker (≥$500K)
                'vip5': (1000000, 0.0000, 0.0004),   # 0.00% maker, 0.04% taker (≥$1M)
                'vip6': (2500000, -0.0002, 0.0002),  # -0.02% maker, 0.02% taker (≥$2.5M)
                'vip7': (5000000, -0.0004, 0.0000),  # -0.04% maker, 0.00% taker (≥$5M)
                'vip8': (10000000, -0.0006, -0.0002), # -0.06% maker, -0.02% taker (≥$10M)
                'vip9': (20000000, -0.0008, -0.0004), # -0.08% maker, -0.04% taker (≥$20M)
            }
        else:
            self.fee_tiers = fee_tiers

    def get_tier(self, cumulative_volume: float):
        """Find the applicable fee tier based on cumulative volume."""
        applicable = None
        for tier_name, (threshold, _, _) in self.fee_tiers.items():
            if cumulative_volume >= threshold:
                applicable = (tier_name, self.fee_tiers[tier_name])
        return applicable or ('vip0', self.fee_tiers['vip0'])

    def compute_fee(self, size: float, price: float, is_maker: bool = False, cumulative_volume: float = 0.0):
        """Compute fee for a trade.
        
        Args:
            size: order size
            price: order price
            is_maker: bool, whether this is a maker order
            cumulative_volume: cumulative volume for tier lookup
        
        Returns:
            Fee amount in currency units
        """
        _, (_, maker_rate, taker_rate) = self.get_tier(cumulative_volume)
        rate = maker_rate if is_maker else taker_rate
        return size * price * rate

    def predict(self, X, is_maker_list=None):
        """Batch compute fees.
        
        Args:
            X: list of [size, price] or similar
            is_maker_list: optional list of bool indicating maker/taker
        
        Returns:
            list of fee amounts
        """
        if not X:
            return []
        result = []
        for i, row in enumerate(X):
            size, price = float(row[0]), float(row[1])
            is_maker = (is_maker_list[i] if is_maker_list else False)
            fee = self.compute_fee(size, price, is_maker=is_maker)
            result.append(fee)
        return result
