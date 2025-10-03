# Oracle API (v1)

Base URL: `http://<oracle-host>:8091` (or via proxy if configured)

## POST /reportMatch
Accepts an Evidence Manifest and returns a signed payload ready for on-chain `reportMatch`.

### Request body (EvidenceManifest)
```json
{
  "track_id": "0xA1A2A3A4A5A6A7A8",
  "windows": [{"start_ms":0,"end_ms":2000}, {"start_ms":1000,"end_ms":3000}],
  "algo_version": "prf-win-v1",
  "calibration": { "tau": 0.02587, "alpha": 0.02, "sr": 44100, "win_s": 2.0, "hop_s": 1.0, "band_hz": [3000,6000] },
  "audio_sha256": "<64-hex>",
  "created_at": "2025-08-29T12:00:00Z",
  "signer": "oracle@node-01",
  "key_version": 1,
  "status": "provisional"
}
```

### Response (200)
```json
{
  "payload": {
    "tokenId": 1,
    "sources": ["0xSourceA","0xSourceB"],
    "millis":  [1234, 5678],
    "algo_version": "prf-win-v1"
  },
  "payload_hash": "<sha256-hex-of-canonical-payload>",
  "signature": "<HMAC-SHA256-hex>",
  "key_version": 1
}
```

### Notes

`signature` is computed as `HMAC_SHA256(secret_for[key_version], canonical_json(payload))`.

Idempotency: same `payload_hash` ⇒ DB insert is skipped and a 200 is still returned.

## GET /

Health/ready probe. Returns:

```json
{"ok": true}
```

## GET /metrics

Prometheus metrics (text/plain). Exposes:

- `report_match_total`
- `report_match_idempotent_total`
- `report_match_payload_bytes_total`
- `report_match_latency_seconds` (Histogram)


## Check in OpenAPI spec
```bash
# from repo root (oracle running locally on 8091)
curl -s http://localhost:8091/openapi.json > docs/openapi.oracle.json
```

## POST /decode

Decodes an audio file and returns detected watermark windows and metadata.

### Request body

Audio file (multipart/form-data)

### Response (200)

```json
{
  "windows": [],
  "segments": [],
  "meta": {
    "algo_version": "v1-prf-windowed",
    "tau": 0.02587,
    "alpha": 0.02,
    "win_s": 2.0,
    "hop_s": 1.0,
    "band_hz": [3000, 6000]
  }
}
```

#### Example: Zero windows (negative crop)

```json
{
  "windows": [],
  "segments": [],
  "meta": {
    "algo_version": "v1-prf-windowed",
    "tau": 0.015,
    "alpha": 0.035,
    "win_s": 2.0,
    "hop_s": 1.0,
    "band_hz": [3000, 6000]
  }
}
```

#### Example: Positive mix (≥1 window)

```json
{
  "windows": [
    { "start_ms": 1000, "end_ms": 3000 },
    { "start_ms": 4000, "end_ms": 6000 }
  ],
  "segments": [
    { "start_ms": 1000, "end_ms": 3000 },
    { "start_ms": 4000, "end_ms": 6000 }
  ],
  "meta": {
    "algo_version": "v1-prf-windowed",
    "tau": 0.015,
    "alpha": 0.035,
    "win_s": 2.0,
    "hop_s": 1.0,
    "band_hz": [3000, 6000]
  }
}
```