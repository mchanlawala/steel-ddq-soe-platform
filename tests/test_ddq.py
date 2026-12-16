from datetime import date, datetime, timedelta, timezone
from app.domain import CapacityBucket, QuoteRequest, Reservation, SupplyLot, SupplyType
from app.repository import InMemoryRepository
from app.services.ddq import evaluate_quote


def make_request(qty=6, operations=None, width=1250):
    return QuoteRequest(customer="TEST", plant="PUNE", material="CR-012",
        grade="IS513-DD", thickness_mm=1.2, width_mm=width,
        quantity_mt=qty, requested_date=date.today() + timedelta(days=10),
        operations=operations or [])


def make_repo(qty=10):
    repo = InMemoryRepository()
    repo.supply = [SupplyLot(id="FG-1", plant="PUNE", material="CR-012",
        grade="IS513-DD", thickness_mm=1.2, width_mm=1250, quantity_mt=qty,
        available_date=date.today(), supply_type=SupplyType.FINISHED_GOODS)]
    repo.capacity = []
    return repo


def test_full_quantity_feasible():
    result = evaluate_quote(make_request(), make_repo())
    assert result.status == "FEASIBLE"
    assert result.feasible_quantity_mt == 6
    assert result.reservation_eligible


def test_supply_shortfall():
    result = evaluate_quote(make_request(qty=12), make_repo(qty=5))
    assert result.status == "PARTIALLY_FEASIBLE"
    assert result.feasible_quantity_mt == 5
    assert result.shortage_mt == 7
    assert not result.reservation_eligible


def test_active_reservation_is_deducted():
    repo = make_repo()
    now = datetime.now(timezone.utc)
    repo.reservations.append(Reservation(quote_id="Q-OLD", supply_lot_id="FG-1",
        quantity_mt=7, expires_at=now + timedelta(minutes=10)))
    result = evaluate_quote(make_request(qty=5), repo, now=now)
    assert result.feasible_quantity_mt == 3
    assert result.shortage_mt == 2


def test_qa_held_supply_excluded():
    repo = make_repo()
    repo.supply[0].status = "QA_HOLD"
    result = evaluate_quote(make_request(), repo)
    assert result.feasible_quantity_mt == 0
    assert result.status == "NOT_FEASIBLE"


def test_process_quote_requires_capacity_calendar():
    result = evaluate_quote(make_request(operations=["SLITTING"]), make_repo())
    assert result.proposed_promise_date is None
    assert not result.reservation_eligible
    assert any("capacity calendar" in c for c in result.constraints)


def test_specification_mismatch_not_accepted():
    result = evaluate_quote(make_request(width=1300), make_repo())
    assert result.feasible_quantity_mt == 0
    assert result.status == "NOT_FEASIBLE"


def test_process_quote_uses_available_capacity_date():
    repo = make_repo()
    work_date = date.today() + timedelta(days=2)
    repo.capacity = [CapacityBucket(plant="PUNE", operation="SLITTING",
        work_date=work_date, available_mt=8)]
    result = evaluate_quote(make_request(operations=["SLITTING"]), repo)
    assert result.proposed_promise_date == work_date
    assert result.reservation_eligible
