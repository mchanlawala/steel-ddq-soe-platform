"""FastAPI service endpoints."""
import os
from datetime import datetime, timedelta, timezone
from uuid import UUID
from fastapi import FastAPI, HTTPException
from app.domain import QuoteEvaluation, QuoteRequest, Reservation
from app.repository import repository
from app.services.ddq import evaluate_quote

app = FastAPI(title="Steel DDQ / S&OE Platform", version="0.1.0",
    description="Synthetic-data MVP for ATP evaluation and temporary reservations.")
evaluations: dict[str, QuoteEvaluation] = {}


@app.get("/health")
def health():
    return {"status": "ok", "service": "steel-ddq-soe-platform"}


@app.post("/api/v1/quotes/evaluate", response_model=QuoteEvaluation)
def evaluate(request: QuoteRequest):
    result = evaluate_quote(request, repository)
    evaluations[result.quote_id] = result
    return result


@app.post("/api/v1/quotes/{quote_id}/reserve", response_model=list[Reservation])
def reserve(quote_id: str):
    result = evaluations.get(quote_id)
    if result is None:
        raise HTTPException(status_code=404, detail="Quote evaluation not found.")
    if not result.reservation_eligible:
        raise HTTPException(status_code=409, detail="Full-quantity reservation is not eligible.")
    now = datetime.now(timezone.utc)
    ttl = int(os.getenv("QUOTE_TTL_MINUTES", "30"))
    staged = []
    for allocation in result.allocations:
        lot = next(x for x in repository.supply if x.id == allocation.supply_lot_id)
        reserved = repository.active_reserved(lot.id, now)
        if lot.quantity_mt - reserved < allocation.quantity_mt:
            raise HTTPException(status_code=409, detail="Supply changed; re-evaluate quote.")
        staged.append(Reservation(quote_id=quote_id, supply_lot_id=lot.id,
            quantity_mt=allocation.quantity_mt, expires_at=now + timedelta(minutes=ttl)))
    # Append only after every allocation passes validation (atomic within this process).
    repository.reservations.extend(staged)
    return staged


@app.post("/api/v1/reservations/{reservation_id}/release")
def release(reservation_id: UUID):
    for reservation in repository.reservations:
        if reservation.id == reservation_id:
            reservation.released = True
            return {"reservation_id": str(reservation_id), "status": "RELEASED"}
    raise HTTPException(status_code=404, detail="Reservation not found.")
