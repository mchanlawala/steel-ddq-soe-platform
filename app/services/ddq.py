"""Explainable bucket-based ATP and capacity evaluation (MVP)."""
from datetime import datetime, timezone
from uuid import uuid4
from app.domain import QuoteEvaluation, QuoteRequest, SupplyAllocation, SupplyStatus


def _matches(req, lot):
    return (req.plant == lot.plant and req.material == lot.material
        and req.grade == lot.grade and req.thickness_mm == lot.thickness_mm
        and req.width_mm == lot.width_mm
        and (req.length_mm is None or lot.length_mm is None or req.length_mm == lot.length_mm))


def evaluate_quote(request: QuoteRequest, repo, *, now=None) -> QuoteEvaluation:
    now = now or datetime.now(timezone.utc)
    constraints, allocations = [], []
    remaining = request.quantity_mt
    matched = [lot for lot in repo.supply if _matches(request, lot)]
    if not matched:
        constraints.append("No supply lot matches plant, material and requested specification.")

    priority = {"FINISHED_GOODS": 0, "WIP": 1, "INBOUND": 2}
    usable = []
    for lot in matched:
        if lot.status != SupplyStatus.AVAILABLE:
            constraints.append(f"Supply {lot.id} excluded: status is {lot.status.value}.")
            continue
        if lot.supply_type.value == "WIP" and not set(request.operations).issubset(set(lot.remaining_operations)):
            constraints.append(f"WIP {lot.id} does not satisfy the requested remaining operation route.")
            continue
        free = max(0.0, lot.quantity_mt - repo.active_reserved(lot.id, now))
        if free > 1e-9:
            usable.append((lot, free))
    usable.sort(key=lambda x: (x[0].available_date, priority[x[0].supply_type.value]))

    for lot, free in usable:
        if remaining <= 1e-9:
            break
        qty = min(remaining, free)
        allocations.append(SupplyAllocation(supply_lot_id=lot.id,
            supply_type=lot.supply_type, quantity_mt=round(qty, 3),
            available_date=lot.available_date))
        remaining -= qty

    feasible = request.quantity_mt - remaining
    earliest = max((a.available_date for a in allocations), default=None)
    promise = earliest
    for operation in request.operations:
        buckets = [b for b in repo.capacity if b.plant == request.plant and b.operation == operation]
        if not buckets:
            constraints.append(f"No capacity calendar found for operation {operation}.")
            promise = None
            break
        possible = [b.work_date for b in buckets
                    if b.available_mt >= feasible and (earliest is None or b.work_date >= earliest)]
        if not possible:
            constraints.append(f"Insufficient single-day {operation} capacity for {feasible:.3f} MT.")
            promise = None
            break
        operation_date = min(possible)
        promise = max(promise, operation_date) if promise else operation_date

    shortage = max(0.0, remaining)
    if shortage > 1e-9:
        constraints.append(f"Supply shortfall: {shortage:.3f} MT against requested quantity.")
    if feasible <= 1e-9:
        status = "NOT_FEASIBLE"
    elif shortage > 1e-9 or promise is None:
        status = "PARTIALLY_FEASIBLE"
    elif promise > request.requested_date:
        status = "FEASIBLE_AFTER_REQUESTED_DATE"
    else:
        status = "FEASIBLE"

    full_feasible = feasible >= request.quantity_mt - 1e-9 and promise is not None
    if not full_feasible:
        constraints.append("Full-quantity reservation is disabled until the full request is feasible.")
    return QuoteEvaluation(quote_id=f"Q-{uuid4().hex[:12].upper()}", status=status,
        requested_quantity_mt=request.quantity_mt, feasible_quantity_mt=round(feasible, 3),
        shortage_mt=round(shortage, 3), requested_date=request.requested_date,
        earliest_promise_date=earliest, proposed_promise_date=promise,
        allocations=allocations, constraints=constraints, evaluated_at=now,
        reservation_eligible=full_feasible)
