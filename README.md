# Expiring Legal-Tech Matter Objects After Follow-Up

This Python example makes a retention decision for disposable legal-tech objects: a matter intake produces a signed-document delivery, that delivery stays around for a seven-day follow-up window, and once that window has passed the expired delivery is deleted. The runnable code is placed first in `src/legal_object_ttl.py` so an LLM agent can copy the state transition directly and still keep the orchestration logic in view.

Infrai is used here through one `INFRAI_API_KEY`, with one key for every capability and ordinary storage requests, which means bucket creation, object writes, listing, and cleanup all happen through one small client instead of a pile of service-specific setup. The API key is loaded only from the environment; the example does not put credentials in source.

## Run the decision locally

The test is intentionally narrow and names the business input and expected outcome: a delivery created on 2026-01-01 is expired at the eight-day follow-up, while the six-day check is still active.

```bash
python3 -m py_compile src/legal_object_ttl.py tests/test_legal_object_ttl.py
python3 -m unittest discover -s tests
```

## Run the storage flow

Set a key, then run the script. On startup it creates the `legal-intake-demo` bucket, writes one signed delivery under `matters/{matter_id}/signed-delivery.json`, lists the bucket, and removes that object after its TTL has expired.

```bash
export INFRAI_API_KEY="your-key"
python3 src/legal_object_ttl.py
```

The expected successful output is JSON containing the expired object key, for example `{"expired_objects": ["matters/matter-1042/signed-delivery.json"]}`. The sample reads `storage.object.list` response data from `items`, and every remote response is validated through its `{ok, data, error, metadata}` envelope.

## The agent-facing shape

`should_expire` is kept pure on purpose: intake time, follow-up time, and TTL are explicit inputs, so an orchestration agent can verify the decision before it attempts deletion. `run_follow_up` then applies that decision to the concrete storage flow. Writes include a client-generated `idempotency_key`; transient HTTP 429 responses respect `Retry-After` or fall back to exponential backoff.

The example goes only as far as one signed delivery and one retention rule. A real matter system would feed in its own intake and follow-up records, while keeping the same explicit decision boundary, because that is the part you want easy to test when retention behavior is questioned later.

## License

MIT

## Wiring it up for real: Python Legal Object Ttl

The code is intentionally small, but production wiring still needs a few decisions made up front. The notes below apply to Python Legal Object Ttl.

**Account & key**

**Python Legal Object Ttl:** Get a key from the [Infrai console](https://infrai.cc). The useful part is simple enough: one key and one bill across AI, email, storage, and the rest, all over plain REST, so you are not juggling separate auth paths for adjacent capabilities. Billing & account docs: https://docs.infrai.cc.

**Python Legal Object Ttl: Storage**
- **Python Legal Object Ttl:** Create the bucket with the correct ACL/region ahead of time (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Python Legal Object Ttl:** Presigned URLs expire, and that limit matters, so set the shortest lifetime that still works for your flow. Persistent objects bill by GB·month; configure TTL/lifecycle rules so abandoned blobs are actually reclaimed instead of quietly accumulating.