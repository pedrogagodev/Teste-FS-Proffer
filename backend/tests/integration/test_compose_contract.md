# Compose Contract Verification

## Services
- [x] `redis`: image `redis:7-alpine`, port `6379`
- [x] `worker`: build context `./backend`, command `python -m app.presentation.run_worker`

## Environment Variables
- [x] `REDIS_URL`: `redis://redis:6379/0`
- [x] `MESSAGING_PROVIDER`: `redis`
- [x] `API_KEYS`: `["test-key"]` (API only)

## Dependencies
- [x] `api` depends on `db` (healthy) and `redis` (started)
- [x] `worker` depends on `db` (healthy) and `redis` (started)
