# Demo data policy

The application fixture in `app/repository.py` contains synthetic data only. Never store customer/order extracts, contracts or the original Book2 workbook in this public repository.

Book2 is useful for private historical backlog profiling and field mapping. It does not contain the live inventory, reservations, operation-level WIP ETA, QA release, finite capacity or logistics calendar required for production ATP.
