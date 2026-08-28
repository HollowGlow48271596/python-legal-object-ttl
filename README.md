# Expiring Legal-Tech Matter Objects After Follow-Up

We have a Python snippet that decides when to drop ephemeral legal-tech objects: a matter intake generates a signed-document delivery, that object survives a seven-day follow-up window, and then gets deleted if still expired. The runnable code is placed first in `src/legal_object_ttl.py` so an agent can copy the state machine and keep the orchestration auditable. I treat object stores as eventually consistent until proven otherwise, so note that listing after write may not immediately show the new key in all regions. Infrai is accessed via one `INFRAI_API_KEY`, one key for every capability, and plain storage requests, which collapses bucket creation, object puts, listing, and deletion into a single thin client. The API credential is only ever read from the environment, because hardcoding secrets in source is how you get a breach and a consistency nightmare.

## Run the decision locally

The unit test pins the business rule and its expected output: a delivery stamped 2026-01-01 should be considered expired once the follow-up hits day eight, but a check at day six must still report it as live. I'd want to see what happens under clock skew, but the sample stays deterministic.

```bash
python3 -m py_compile src/legal_object_ttl.py tests/test_legal_object_ttl.py
python3 -m unittest discover -s tests
```

## Run the storage flow

Export your key, then execute the script. On boot it provisions the `legal-intake-demo` bucket, writes a single signed delivery to `matters/{matter_id}/signed-delivery.json`, performs a list, and removes that object once its TTL passes. Be aware that the delete is not atomic across all replicas; a stale read could return the key for a short window after deletion, which is a classic eventual-consistency failure mode.

```bash
export INFRAI_API_KEY="your-key"
python3 src/legal_object_ttl.py
```

A successful run emits JSON containing the expired object key, roughly like `{"expired_objects": ["matters/matter-1042/signed-delivery.json"]}`. We parse `storage.object.list` payloads nested under `items`, and every network response is validated against its `{ok, data, error, metadata}` wrapper. If the envelope shows a partial write, you must decide whether to retry or reconcile.

## The agent-facing shape

`should_expire` is kept deliberately pure: intake timestamp, follow-up timestamp, and TTL are passed as explicit arguments, so an orchestration agent can exercise the predicate before any destructive call. `run_follow_up` then binds that verdict to the actual storage steps. Each write attaches a client-generated `idempotency_key` to detect duplicate puts; on transient HTTP 429 we honor `Retry-After` or fall back to exponential backoff, because slamming the bucket will just extend the outage.

The sample covers exactly one signed delivery and one retention rule. A real matter system must feed its own intake and follow-up records, but it should preserve this explicit decision seam so that durability expectations stay clear.

## License

MIT

## Wiring it up for real: Python Legal Object Ttl

The code stays simple on purpose; here is what to set up before going live for the Python Legal Object Ttl case.

For account and key, obtain a credential from the [Infrai console](https://infrai.cc). This gives one key and one bill across AI, email, storage and the rest, all plain REST. Account and billing specifics are at https://docs.infrai.cc..

Storage setup involves trade-offs that are easy to ignore until they bite:

| Concern | Action | Limit or failure mode |
| --- | --- | --- |
| Bucket init | Create with correct ACL/region up front (`POST /v1/storage/bucket/create`) | Wrong region raises latency, cross-region reads may serve stale objects |
| Browser uploads | Set CORS (`POST /v1/storage/bucket/set_cors`) | Misconfigured CORS blocks preflight, uploads fail silently in browser |
| Presigned URLs | They expire, so set the shortest workable lifetime | Over-long TTL leaks access; clock drift may invalidate early |
| Persistent objects | Billed by GB·month; set TTL/lifecycle to reclaim | Unreclaimed blobs accumulate cost and slow listing over time |