# Security notes

ServeX is currently a portfolio/demo MVP, not a reviewed production service.

## Before deployment

- Replace the shared demo `SERVEX_ADMIN_KEY` with a long, random secret and do not commit `.env`.
- Add individual staff accounts, password hashing, session management, role-based permissions and account recovery.
- Add rate limits and abuse monitoring to public order creation and tracking endpoints.
- Review exposure of customer names, table numbers, order notes and order references; implement retention and deletion policies.
- Add tenant provisioning and verify tenant isolation for every read/write path before onboarding multiple restaurants.
- Deploy only behind HTTPS and configure trusted hosts, CORS and CSRF protections according to the final architecture.
- Use managed PostgreSQL with migrations, backups and restore drills for a hosted multi-restaurant deployment.
- Integrate payments only through a verified gateway flow with signed server-side webhooks and reconciliation. Never trust a client-side payment-success flag.
- Have tax calculations, invoices, privacy notices and restaurant operating workflows reviewed by qualified people in the launch jurisdiction.

## Current safeguards

- Staff endpoints require an `X-ServeX-Admin-Key` header and use constant-time key comparison.
- SQL statements use bound parameters; dynamic SQL is limited to placeholder counts and fixed query fragments.
- Order prices are read from the server-side menu, not trusted from browser input.
- Order items store a name and price snapshot so later menu changes do not rewrite historical tickets.
- Order status changes follow a defined transition graph.
- An optional idempotency key prevents duplicate orders when a customer retries a request.

These safeguards do not replace a security review or production authentication system.
