# Local Services

The API's local Compose configurations use the `uvse-api` project. The standard
stack publishes PostgreSQL database `uvse` on loopback port 5543 and Redis on
loopback port 6381. The separate E2E configuration publishes database
`uvse_e2e` on loopback port 5546 and stores it in the existing
`uvse-api_uvse_e2e_pg_data` volume. These names and ports are read from the
Compose configuration by `make workspace-isolation-check`.

Start and stop only dedicated UVSE services. Application startup, migrations,
seeding and provider calls remain separate explicit operations. The isolation
check renders Compose configuration and reads container/volume metadata only;
it never starts services or connects to a database.

Do not prune Docker resources or stop containers outside the named UVSE Compose
project. Never mutate the preserved `uvse_e2e` database.

The parent Makefile's guarded destructive PostgreSQL target remains restricted
to loopback database `uvse_foundation_test` on port 32768 with its explicit
confirmation variable. Do not change this guard or use port 5546 for test
mutations.
