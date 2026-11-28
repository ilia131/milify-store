# Milify — Phase 2.1 Financial & Admin Completion Audit

## PostgreSQL 17 and migration

A new loopback-only PostgreSQL cluster was initialized with no application tables and no preinstalled extension in the database. It used PostgreSQL **17.12**, extracted from the official postgres:17-bookworm linux/amd64 image (manifest sha256:c7a16500f728a9c09731e772f228ee7a29615585e8019772f05b620522f62d03). Redis 6.2.14 ran locally for test cache and the Channels layer. No production data was copied.

The full historical Django migration graph ran with normal settings. Historical migrations installed pg_trgm 1.6 automatically. The fresh database recorded live_events/0001 and 0002, and subscriptions/0013–0015. The unique_ticket_order_ledger_entry index was present. migrate --check and makemigrations --check --dry-run for live_events, subscriptions, listening_rooms and mobile_auth succeeded. Historical migration files were preserved. This confirms a clean installation. Applying 0015 to a populated database with pre-existing duplicates would fail. Before upgrading a populated deployment, check:

```sql
SELECT ticket_order_id, transaction_type, count(*)
FROM subscriptions_wallettransaction
WHERE ticket_order_id IS NOT NULL
  AND transaction_type IN ('TICKET_PURCHASE', 'REFUND')
GROUP BY ticket_order_id, transaction_type
HAVING count(*) > 1;
```

Investigate any rows and reconcile with source records. Do not delete ledger entries to force migration.

## Django Admin

- Live Events offers Superuser-only actions for approval, rejection, return to draft, opening and closing sales, completion and cancellation. Rejected events are hidden from other users. Admin and REST share the same transition service, row lock and audit write.
- Ticket Orders lists reservations and purchases, supports filtering, and can find orders by order ID, Payment ID or customer email. Tickets and Finance Audit are viewable with standard Django model permissions. Wallet, Payment and WalletTransaction records remain read-only in Admin. Payment includes purpose and searchable request identifiers.
- Ticket Orders offers a Superuser-only Refund action. The shared refund service enforces the same permission, eligibility, event lock and audit requirements as REST.
- Ticket Orders links to the Superuser-only net revenue report, with Milify and artist totals and paginated artist breakdown. It excludes refunded orders and preserves their historical snapshots. Commission Policy remains an append-only history through Admin, with Superuser-only additions and a finance audit entry.

## Financial review

Wallet Purchase locks the event and order and locks the wallet before checking and decrementing balance. The debit, Payment, commission snapshot, tickets and audit are committed together. Retried purchases reuse the paid order. Wallet Refund uses the same locking pattern, posts a separate positive adjustment, transitions the order to REFUNDED and writes an audit record. Repeat refund does not post another credit or audit event. The new partial unique constraint enforces at most one debit and at most one refund ledger row per ticket order even if a duplicate writer bypasses the application flow.

Pending intents retain the existing key and amount checks. Direct gateway remains **Deferred**. Callback always returns 503 and never marks a payment paid, credits Wallet or issues tickets. PaymentProvider currently specifies the integration boundary, not a settlement implementation. The eventual implementation must use a server-side verification result, match merchant reference and amount, enforce uniqueness on provider reference, and explicitly settle late payments after expiry. No bank settlement or artist payout was tested.

Venue and refund policies were preserved. Direct DB writers remain privileged and outside Admin protections. The new index prevents duplicate ticket ledger rows, not arbitrary balance edits by a privileged database account. Existing legacy ledger balances were not reconciled. Cancellation does not bulk refund orders.

Frontend, Listening Rooms implementation and Artist Dashboard were left untouched.

## Tests

36 Django tests passed on PostgreSQL 17.12 and real Redis with the **full** migration graph, using local media storage and a fast test-only password hasher. Scope was live_events, listening_rooms, subscriptions, mobile_auth and users. An initial test run with unconfigured production-style storage did not yield a passing baseline. The final isolated run passed without skips. It included last-seat contention, competing wallet debits, repeated purchase/refund, a direct duplicate ledger insert rejected by PostgreSQL, Admin reject/reopen/approve, denied staff revenue access, and Admin refund replay creating exactly one credit and one audit row. It also preserved the room synchronization and OTP regression tests. Django still reports model default-key warnings. git diff --check passed.
