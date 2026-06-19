/**
 * Pybind11 bindings for C++ Orderbook
 */
#include <pybind11/pybind11.h>
#include <pybind11/stl.h>
#include "orderbook.hpp"

namespace py = pybind11;
using namespace quant;

PYBIND11_MODULE(orderbook_cpp, m) {
    m.doc() = "Ultra-fast C++ Orderbook for Python trading applications";

    // Bind LatencyStats struct
    py::class_<FastOrderBook::LatencyStats>(m, "LatencyStats")
        .def_readonly("min_latency_ns", &FastOrderBook::LatencyStats::min_latency_ns)
        .def_readonly("max_latency_ns", &FastOrderBook::LatencyStats::max_latency_ns)
        .def_readonly("avg_latency_ns", &FastOrderBook::LatencyStats::avg_latency_ns)
        .def_readonly("operation_count", &FastOrderBook::LatencyStats::operation_count);

    // Bind FastOrderBook class
    py::class_<FastOrderBook>(m, "FastOrderBook")
        .def(py::init<size_t>(), py::arg("max_depth") = 1000,
             "Create a fast orderbook with specified max depth")
        .def("apply_snapshot",
             &FastOrderBook::apply_snapshot,
             py::arg("bids"), py::arg("asks"), py::arg("last_update_id"),
             "Apply full orderbook snapshot")
        .def("apply_update",
             &FastOrderBook::apply_update,
             py::arg("bids"), py::arg("asks"),
             "Apply incremental orderbook updates")
        .def("top_n",
             &FastOrderBook::top_n,
             py::arg("n") = 5,
             "Get top n bids and asks as (price, quantity) pairs")
        .def("get_stats",
             &FastOrderBook::get_stats,
             "Get performance statistics");

    // Bind OrderBookPool class
    py::class_<OrderBookPool, std::unique_ptr<OrderBookPool, py::nodelete>>(m, "OrderBookPool")
        .def_static("instance", &OrderBookPool::instance,
                   py::return_value_policy::reference,
                   "Get singleton instance of orderbook pool")
        .def("acquire", &OrderBookPool::acquire,
             "Acquire an orderbook from the pool")
        .def("release", &OrderBookPool::release,
             py::arg("book"),
             "Return an orderbook to the pool");

    // Add module-level convenience functions
    m.def("create_fast_orderbook",
          [](size_t max_depth) { return std::make_unique<FastOrderBook>(max_depth); },
          py::arg("max_depth") = 1000,
          "Create a new fast orderbook instance");

    m.def("get_pool",
          []() { return &OrderBookPool::instance(); },
          py::return_value_policy::reference,
          "Get the global orderbook pool instance");
}
