# DDQ / S&OE architecture

## Evaluation flow
1. Validate request and customer/material master data.
2. Match supply by plant and product specification.
3. Exclude blocked and QA-held supply; verify WIP remaining route.
4. Deduct active, unexpired reservations.
5. Peg eligible supply by availability date (FG, WIP, inbound priority on ties).
6. Check requested work-centre capacity on/after supply availability.
7. Return quantity, shortage, earliest supply date, proposed date and constraints.
8. Reserve only through an explicit endpoint.

## Reservation invariants
- Quote evaluation is read-only.
- Expired/released reservations do not consume ATP.
- Multi-line reservation creation must be atomic.
- Production requires database transactions, row locks or optimistic versioning.
- Order conversion must be idempotent and auditable.
- Store source timestamps/revisions used by each quote.

## MVP limitations
This is a simple date-bucket check, not a finite-capacity optimiser. It does not yet model sequence-dependent setup, operation precedence across multiple calendars, yield loss, split-date schedules, transport, alternate material equivalence, customer credit/holds or database-backed concurrency. Replace the in-memory repository before multi-user deployment.
