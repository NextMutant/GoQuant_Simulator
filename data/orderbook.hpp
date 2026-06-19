/**
 * Ultra-fast C++ Orderbook Implementation
 * Optimized for sub-microsecond latency in trading systems
 */
#pragma once

#include <vector>
#include <array>
#include <unordered_map>
#include <algorithm>
#include <memory>
#include <cstring>

namespace quant {

/**
 * SIMD-optimized orderbook using pre-sorted vectors
 * Designed for maximum cache efficiency and minimal allocations
 */
class FastOrderBook {
public:
    static constexpr size_t MAX_DEPTH = 1000;
    static constexpr size_t SIMD_WIDTH = 8;  // AVX-512 support

    struct PriceLevel {
        double price;
        double quantity;

        PriceLevel() noexcept : price(0.0), quantity(0.0) {}
        PriceLevel(double p, double q) noexcept : price(p), quantity(q) {}

        bool operator<(const PriceLevel& other) const noexcept {
            return price < other.price;
        }
    };

    FastOrderBook(size_t max_depth = MAX_DEPTH);
    ~FastOrderBook() = default;

    // Core operations
    void apply_snapshot(const std::vector<std::pair<std::string, std::string>>& bids,
                       const std::vector<std::pair<std::string, std::string>>& asks,
                       int64_t last_update_id);

    void apply_update(const std::vector<std::pair<std::string, std::string>>& bids,
                     const std::vector<std::pair<std::string, std::string>>& asks);

    std::pair<std::vector<std::pair<double, double>>,
              std::vector<std::pair<double, double>>> top_n(size_t n) const;

    // Performance monitoring
    struct LatencyStats {
        double min_latency_ns = std::numeric_limits<double>::max();
        double max_latency_ns = 0.0;
        double avg_latency_ns = 0.0;
        size_t operation_count = 0;
    };

    LatencyStats get_stats() const { return stats_; }

private:
    // Pre-allocated vectors for bids and asks
    std::vector<PriceLevel> bids_;
    std::vector<PriceLevel> asks_;

    // SIMD-optimized binary search
    size_t find_price_index(const std::vector<PriceLevel>& levels,
                           double price, bool descending) const noexcept;

    // Memory-efficient insertion/deletion
    void insert_level(std::vector<PriceLevel>& levels,
                     double price, double quantity, bool descending);

    void remove_level(std::vector<PriceLevel>& levels,
                     double price, bool descending);

    // SIMD string to double conversion (faster than std::stod)
    double fast_str_to_double(const std::string& str) const noexcept;

    // Cache-aligned memory for performance
    alignas(64) mutable LatencyStats stats_;
    int64_t last_update_id_ = 0;

    // Prevent copying for performance
    FastOrderBook(const FastOrderBook&) = delete;
    FastOrderBook& operator=(const FastOrderBook&) = delete;
};

// Memory pool for reduced allocations
class OrderBookPool {
public:
    static OrderBookPool& instance();

    std::unique_ptr<FastOrderBook> acquire();
    void release(std::unique_ptr<FastOrderBook> book);

private:
    OrderBookPool() = default;
    std::vector<std::unique_ptr<FastOrderBook>> pool_;
    std::mutex mutex_;
};

} // namespace quant
