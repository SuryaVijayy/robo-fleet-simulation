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
    useful_hours: Positive = 20000
    period_hours: Positive = 2000

    def evaluate(self, c, m):
        n = c["fleet"]
        parts = {
            "acquisition": (
                self.robot * n + self.omni_premium * (n // 2 if c["mixed"] else 0)
            )
            / self.useful_hours,
            "maintenance": n * self.maintenance_robot_h,
            "chargers": self.charger * c["chargers"] / self.useful_hours,
            "workstations": 2 * self.service_slot * c["capacity"] / self.useful_hours,
            "lanes": self.lane * c["lanes"] / self.useful_hours,
            "space": self.space_m2_h * c["width"] * c["height"],
            "electricity": self.electricity_kwh
            * m["energy_wh"]
            / 1000
            * 3600
            / m["ticks"],
            "operations": self.operations_h,
        }
        hourly = sum(parts.values())
        return {
            "cost_h": hourly,
            "cost_order": hourly * m["ticks"] / 3600 / m["total_done"]
            if m["total_done"]
            else None,
            "period_cost": hourly * self.period_hours,
        }, parts
