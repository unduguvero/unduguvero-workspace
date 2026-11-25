# Concurrent Development

Use the workspace isolation check before device, Docker or service work. It
reports occupied ports and canonical remotes without changing unrelated services.

The E2E database `uvse_e2e` on loopback port 5546 is preserved read-only.
Destructive integration mutations are allowed only against the explicitly
confirmed disposable `uvse_foundation_test` database on port 32768.
