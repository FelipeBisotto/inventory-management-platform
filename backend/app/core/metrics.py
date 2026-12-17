"""Business metrics.

Instruments are created from the global OpenTelemetry API, so they are no-ops until
`setup_telemetry` installs a real meter provider. Code can record values unconditionally.
"""

from opentelemetry import metrics

_meter = metrics.get_meter("fbbstock.inventory")

stock_movements = _meter.create_counter(
    "fbbstock.stock_movements",
    unit="{movement}",
    description="Stock movements registered, by type (inbound or outbound).",
)

stock_movement_units = _meter.create_counter(
    "fbbstock.stock_movement.units",
    unit="{unit}",
    description="Units moved in or out of stock, by movement type.",
)

rejected_outbound_movements = _meter.create_counter(
    "fbbstock.stock_movements.rejected",
    unit="{movement}",
    description="Outbound movements rejected because the stock was insufficient.",
)
