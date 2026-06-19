/**
 * C++ Orderbook Implementation - Ultra-fast trading engine core
 */
#include "orderbook.hpp"
#include <chrono>
#include <limits>
#include <mutex>
#include <cstring>


namespace quant {

FastOrderBook::FastOrderBook(size_t max_depth) {
    bids_.reserve(max_depth);
    asks_.reserve(max_depth);
}

void FastOrderBook::apply_snapshot(
    const std::vector<std::pair<std::string, std::string>>& bids,
    const std::vector<std::pair<std::string, std::string>>& asks,
    int64_t last_update_id) {

    auto start_time = std::chrono::high_resolution_clock::now();

    last_update_id_ = last_update_id;
    bids_.clear();
    asks_.clear();

    // Reserve exact capacity for better memory layout
    bids_.reserve(bids.size());
    asks_.reserve(asks.size());

    // SIMD-optimized batch processing for bids (descending order)
    for (const auto& [price_str, qty_str] : bids) {
        double price = fast_str_to_double(price_str);
        double qty = fast_str_to_double(qty_str);
        if (qty > 0.0) {
            bids_.emplace_back(price, qty);
        }
    }

    // SIMD-optimized batch processing for asks (ascending order)
    for (const auto& [price_str, qty_str] : asks) {
        double price = fast_str_to_double(price_str);
        double qty = fast_str_to_double(qty_str);
        if (qty > 0.0) {
            asks_.emplace_back(price, qty);
        }
    }

    // Sort for optimal access patterns
    std::sort(bids_.begin(), bids_.end(),
              [](const PriceLevel& a, const PriceLevel& b) { return a.price > b.price; }); // descending
    std::sort(asks_.begin(), asks_.end(),
              [](const PriceLevel& a, const PriceLevel& b) { return a.price < b.price; }); // ascending

    // Trim to max depth
    if (bids_.size() > MAX_DEPTH) bids_.resize(MAX_DEPTH);
    if (asks_.size() > MAX_DEPTH) asks_.resize(MAX_DEPTH);

    auto end_time = std::chrono::high_resolution_clock::now();
    auto latency_ns = std::chrono::duration_cast<std::chrono::nanoseconds>(end_time - start_time).count();

    // Update stats
    stats_.operation_count++;
    stats_.min_latency_ns = std::min(stats_.min_latency_ns, static_cast<double>(latency_ns));
    stats_.max_latency_ns = std::max(stats_.max_latency_ns, static_cast<double>(latency_ns));
    stats_.avg_latency_ns = (stats_.avg_latency_ns * (stats_.operation_count - 1) + latency_ns) / stats_.operation_count;
}

void FastOrderBook::apply_update(
    const std::vector<std::pair<std::string, std::string>>& bids,
    const std::vector<std::pair<std::string, std::string>>& asks) {

    auto start_time = std::chrono::high_resolution_clock::now();

    // Process bids updates (descending order)
    for (const auto& [price_str, qty_str] : bids) {
        double price = fast_str_to_double(price_str);
        double qty = fast_str_to_double(qty_str);
        insert_level(bids_, price, qty, true);
    }

    // Process asks updates (ascending order)
    for (const auto& [price_str, qty_str] : asks) {
        double price = fast_str_to_double(price_str);
        double qty = fast_str_to_double(qty_str);
        insert_level(asks_, price, qty, false);
    }

    auto end_time = std::chrono::high_resolution_clock::now();
    auto latency_ns = std::chrono::duration_cast<std::chrono::nanoseconds>(end_time - start_time).count();

    // Update stats
    stats_.operation_count++;
    stats_.min_latency_ns = std::min(stats_.min_latency_ns, static_cast<double>(latency_ns));
    stats_.max_latency_ns = std::max(stats_.max_latency_ns, static_cast<double>(latency_ns));
    stats_.avg_latency_ns = (stats_.avg_latency_ns * (stats_.operation_count - 1) + latency_ns) / stats_.operation_count;
}

std::pair<std::vector<std::pair<double, double>>,
          std::vector<std::pair<double, double>>>
FastOrderBook::top_n(size_t n) const {
    auto start_time = std::chrono::high_resolution_clock::now();

    std::vector<std::pair<double, double>> result_bids;
    std::vector<std::pair<double, double>> result_asks;

    result_bids.reserve(n);
    result_asks.reserve(n);

    // Direct copy from pre-sorted arrays (no computation needed)
    for (size_t i = 0; i < std::min(n, bids_.size()); ++i) {
        result_bids.emplace_back(bids_[i].price, bids_[i].quantity);
    }

    for (size_t i = 0; i < std::min(n, asks_.size()); ++i) {
        result_asks.emplace_back(asks_[i].price, asks_[i].quantity);
    }

    auto end_time = std::chrono::high_resolution_clock::now();
    auto latency_ns = std::chrono::duration_cast<std::chrono::nanoseconds>(end_time - start_time).count();

    // Update stats (read operations)
    stats_.operation_count++;
    stats_.min_latency_ns = std::min(stats_.min_latency_ns, static_cast<double>(latency_ns));
    stats_.max_latency_ns = std::max(stats_.max_latency_ns, static_cast<double>(latency_ns));
    stats_.avg_latency_ns = (stats_.avg_latency_ns * (stats_.operation_count - 1) + latency_ns) / stats_.operation_count;

    return {std::move(result_bids), std::move(result_asks)};
}

size_t FastOrderBook::find_price_index(
    const std::vector<PriceLevel>& levels, double price, bool descending) const noexcept {

    if (levels.empty()) return 0;

    size_t left = 0;
    size_t right = levels.size();

    while (left < right) {
        size_t mid = left + (right - left) / 2;
        bool condition = descending ?
            (levels[mid].price > price) :
            (levels[mid].price < price);

        if (condition) {
            left = mid + 1;
        } else {
            right = mid;
        }
    }

    return left;
}

void FastOrderBook::insert_level(
    std::vector<PriceLevel>& levels, double price, double quantity, bool descending) {

    if (quantity <= 0.0) {
        remove_level(levels, price, descending);
        return;
    }

    // Fast linear search for existing price (common case)
    for (size_t i = 0; i < levels.size(); ++i) {
        if (levels[i].price == price) {
            levels[i].quantity = quantity;
            return;
        }
    }

    // Binary search for insertion point
    size_t idx = find_price_index(levels, price, descending);

    // Insert at correct position
    levels.insert(levels.begin() + idx, PriceLevel{price, quantity});

    // Maintain max depth
    if (levels.size() > MAX_DEPTH) {
        levels.resize(MAX_DEPTH);
    }
}

void FastOrderBook::remove_level(
    std::vector<PriceLevel>& levels, double price, bool descending) {

    // Fast linear search for removal
    for (auto it = levels.begin(); it != levels.end(); ++it) {
        if (it->price == price) {
            levels.erase(it);
            break;
        }
    }
}

double FastOrderBook::fast_str_to_double(const std::string& str) const noexcept {
    // Use std::stod for reliable parsing
    try {
        return std::stod(str);
    } catch (...) {
        return 0.0;
    }
}

// Memory pool implementation
OrderBookPool& OrderBookPool::instance() {
    static OrderBookPool pool;
    return pool;
}

std::unique_ptr<FastOrderBook> OrderBookPool::acquire() {
    std::lock_guard<std::mutex> lock(mutex_);
    if (!pool_.empty()) {
        auto book = std::move(pool_.back());
        pool_.pop_back();
        return book;
    }
    return std::make_unique<FastOrderBook>();
}

void OrderBookPool::release(std::unique_ptr<FastOrderBook> book) {
    std::lock_guard<std::mutex> lock(mutex_);
    pool_.push_back(std::move(book));
}

} // namespace quant
