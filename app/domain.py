"""Domain contracts. Quantities are in metric tonnes (MT)."""
from datetime import date, datetime
from enum import Enum
from typing import Optional
from uuid import UUID, uuid4
from pydantic import BaseModel, ConfigDict, Field


class SupplyType(str, Enum):
    FINISHED_GOODS = "FINISHED_GOODS"
    WIP = "WIP"
    INBOUND = "INBOUND"


class SupplyStatus(str, Enum):
    AVAILABLE = "AVAILABLE"
    QA_HOLD = "QA_HOLD"
    BLOCKED = "BLOCKED"


class SupplyLot(BaseModel):
    id: str
    plant: str
    material: str
    grade: str
    thickness_mm: float = Field(gt=0)
    width_mm: float = Field(gt=0)
    length_mm: Optional[float] = Field(default=None, gt=0)
    quantity_mt: float = Field(ge=0)
    available_date: date
    supply_type: SupplyType
    status: SupplyStatus = SupplyStatus.AVAILABLE
    remaining_operations: list[str] = Field(default_factory=list)


class CapacityBucket(BaseModel):
    plant: str
    operation: str
    work_date: date
    available_mt: float = Field(ge=0)


class Reservation(BaseModel):
    id: UUID = Field(default_factory=uuid4)
    quote_id: str
    supply_lot_id: str
    quantity_mt: float = Field(gt=0)
    expires_at: datetime
    released: bool = False


class QuoteRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    customer: str = Field(min_length=1, max_length=120)
    plant: str = Field(min_length=1, max_length=40)
    material: str = Field(min_length=1, max_length=80)
    grade: str = Field(min_length=1, max_length=80)
    thickness_mm: float = Field(gt=0)
    width_mm: float = Field(gt=0)
    length_mm: Optional[float] = Field(default=None, gt=0)
    quantity_mt: float = Field(gt=0)
    requested_date: date
    operations: list[str] = Field(default_factory=list)


class SupplyAllocation(BaseModel):
    supply_lot_id: str
    supply_type: SupplyType
    quantity_mt: float
    available_date: date


class QuoteEvaluation(BaseModel):
    quote_id: str
    status: str
    requested_quantity_mt: float
    feasible_quantity_mt: float
    shortage_mt: float
    requested_date: date
    earliest_promise_date: Optional[date] = None
    proposed_promise_date: Optional[date] = None
    allocations: list[SupplyAllocation] = Field(default_factory=list)
    constraints: list[str] = Field(default_factory=list)
    evaluated_at: datetime
    reservation_eligible: bool
