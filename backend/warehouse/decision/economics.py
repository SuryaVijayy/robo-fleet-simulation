"""Illustrative USD, straight-line ownership and full-cycle energy and deliveries."""

from ..operations.model import Positive, Rate, Spec


class Prices(Spec):
    robot: Rate = 25000
    omni_premium: Rate = 4000
    maintenance_robot_h: Rate = 0.75
    electricity_kwh: Rate = 0.18
    charger: Rate = 3500
    service_slot: Rate = 8000
    lane: Rate = 2000
    space_m2_h: Rate = 0.012
    operations_h: Rate = 30
    labor_h: Rate = 0
    downtime_robot_h: Rate = 0
    infrastructure_hours: Positive | None = None
    useful_hours: Positive = 20000
    period_hours: Positive = 2000

    def evaluate(self, c, m):
        n = c["fleet"]
        life = self.infrastructure_hours or self.useful_hours
        parts = {
            "labor": self.labor_h,
            "downtime": self.downtime_robot_h
            * (m["downtime_s"] if self.downtime_robot_h else 0)
            / m["ticks"],
            "acquisition": (
                self.robot * n + self.omni_premium * (n // 2 if c["mixed"] else 0)
            )
            / self.useful_hours,
            "maintenance": n * self.maintenance_robot_h,
            "chargers": self.charger * c["chargers"] / life,
            "workstations": 2 * self.service_slot * c["capacity"] / life,
            "lanes": self.lane * c["lanes"] / life,
            "space": self.space_m2_h * c["width"] * c["height"],
            "electricity": self.electricity_kwh
            * m["energy_wh"]
            / 1000
            * 3600
            / m["ticks"],
            "operations": self.operations_h,
        }
        hourly = sum(parts.values())
        infrastructure = sum(parts[k] for k in ("chargers", "workstations", "lanes"))
        capital = parts["acquisition"] + infrastructure
        return {
            "capex": parts["acquisition"] * self.useful_hours + infrastructure * life,
            "capital_h": capital,
            "opex_h": hourly - capital,
            "cost_h": hourly,
            "cost_order": hourly * m["ticks"] / 3600 / m["total_done"]
            if m["total_done"]
            else None,
            "period_cost": hourly * self.period_hours,
        }, parts


def breakeven(base, proposed, margin):
    """Hourly cash contribution at assumed USD per incremental completed order."""
    if margin < 0:
        raise ValueError("Use a nonnegative unit contribution")
    delta = {
        k: proposed[k] - base[k] for k in ("capex", "opex_h", "cost_h", "orders_h")
    }
    volume = delta["orders_h"]
    net = margin * volume - delta["opex_h"]
    return {
        "delta": delta,
        "margin": margin,
        "cash_gain_h": net,
        "unit_threshold": max(0, delta["cost_h"] / volume) if volume > 0 else None,
        "payback_hours": delta["capex"] / net
        if delta["capex"] > 0 and net > 0
        else None,
    }
