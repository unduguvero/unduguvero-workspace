# Local Services

Start and stop only dedicated UVSE services. Application startup, migrations,
seeding and provider calls remain separate explicit operations.

Do not prune Docker resources or stop containers outside the named UVSE Compose
project. Never mutate the preserved `uvse_e2e` database.
