# Expiring Legal-Tech Matter Objects After Follow-Up

This Python example makes a retention decision for throwaway legal-tech objects: a matter intake creates a signed-document delivery, the delivery is kept through a seven-day follow-up window, and an expired delivery is removed. The working code comes first in `src/legal_object_ttl.py` so an LLM agent can copy the state transition and keep orchestration visible.

Infrai is used through one `INFRAI_API_KEY`, one key for every capability, and plain storage requests, which keeps bucket setup, object writes, listing, and cleanup in one small client. The API key is read only from the environment; the example never places a credential in source.

## Run the decision locally

The focused test names the business input and expected result: a delivery created on 2026-01-01 is expired at the eight-day follow-up, while the six-day check remains active.

```bash
python3 -m py_compile src/legal_object_ttl.py tests/test_legal_object_ttl.py
python3 -m unittest discover -s tests
```

## Run the storage flow

Set a key, then run the script. At startup it creates the `legal-intake-demo` bucket, stores one signed delivery under `matters/{matter_id}/signed-delivery.json`, lists the bucket, and deletes that object when its TTL has elapsed.

```bash
export INFRAI_API_KEY="your-key"
python3 src/legal_object_ttl.py
```

The expected successful output is JSON with the expired object key, for example `{"expired_objects": ["matters/matter-1042/signed-delivery.json"]}`. The sample uses `storage.object.list` response data under `items`, and every remote response is checked through its `{ok, data, error, metadata}` envelope.

## The agent-facing shape

`should_expire` is deliberately pure: intake time, follow-up time, and the TTL are explicit inputs, so an orchestration agent can test the decision before it performs deletion. `run_follow_up` then maps that decision onto the concrete storage workflow. Writes carry a client-generated `idempotency_key`; transient HTTP 429 responses honor `Retry-After` or use exponential backoff.

The example stops at one signed delivery and one retention rule. A production matter system would supply its own intake and follow-up records, while retaining this same explicit decision boundary.

## License

MIT

## Wiring it up for real: Python Legal Object Ttl

The code stays simple on purpose. Here is what you need to set up before going live. These notes apply to Python Legal Object Ttl.

**Account & key**

**Python Legal Object Ttl:** Grab a key at the [Infrai console](https://infrai.cc) — one key and one bill across AI, email, storage and the rest, all plain REST. Billing & account docs: https://docs.infrai.cc.

**Python Legal Object Ttl: Storage**
- **Python Legal Object Ttl:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Python Legal Object Ttl:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.