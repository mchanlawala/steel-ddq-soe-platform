"""Synthetic in-memory fixtures. Replace with transactional DB repositories."""
from datetime import date, timedelta
from app.domain import CapacityBucket, Reservation, SupplyLot, SupplyStatus, SupplyType


class InMemoryRepository:
    def __init__(self):
        today = date.today()
        self.supply = [
            SupplyLot(id="FG-DEMO-001", plant="PUNE", material="CR-012",
                grade="IS513-DD", thickness_mm=1.2, width_mm=1250,
                quantity_mt=8, available_date=today, supply_type=SupplyType.FINISHED_GOODS),
            SupplyLot(id="WIP-DEMO-001", plant="PUNE", material="CR-012",
                grade="IS513-DD", thickness_mm=1.2, width_mm=1250,
                quantity_mt=10, available_date=today + timedelta(days=2),
                supply_type=SupplyType.WIP, remaining_operations=["SLITTING"]),
            SupplyLot(id="INB-DEMO-001", plant="PUNE", material="CR-012",
                grade="IS513-DD", thickness_mm=1.2, width_mm=1250,
                quantity_mt=15, available_date=today + timedelta(days=5),
                supply_type=SupplyType.INBOUND),
            SupplyLot(id="FG-DEMO-QA", plant="PUNE", material="CR-012",
                grade="IS513-DD", thickness_mm=1.2, width_mm=1250,
                quantity_mt=50, available_date=today, supply_type=SupplyType.FINISHED_GOODS,
                status=SupplyStatus.QA_HOLD),
        ]
        self.capacity = [
            CapacityBucket(plant="PUNE", operation="SLITTING",
                work_date=today + timedelta(days=i), available_mt=12)
            for i in range(31) if (today + timedelta(days=i)).weekday() < 5
        ]
        self.reservations: list[Reservation] = []

    def active_reserved(self, lot_id, now):
        return sum(r.quantity_mt for r in self.reservations
                   if r.supply_lot_id == lot_id and not r.released and r.expires_at > now)


repository = InMemoryRepository()
