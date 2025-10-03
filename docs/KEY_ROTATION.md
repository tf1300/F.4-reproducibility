# Oracle HMAC Key Rotation

- Current key version: `KEY_VERSION` (env), secret in `WATERMARK_KEY_HEX` (hex).
- Rotation steps:
  1. Add new secret as `WATERMARK_KEY_HEX_NEW` and bump `KEY_VERSION_NEW` (e.g., current+1).
  2. Deploy oracle with **both** keys available:
     - `ALLOWED_KEYS = { OLD_VERSION: OLD_SECRET, NEW_VERSION: NEW_SECRET }`
     - Respond with `key_version = NEW_VERSION` for all new signatures.
  3. After all downstream verifiers accept NEW_VERSION (and any caches expire), remove OLD_VERSION.
- The API response always includes `{ signature, key_version }`. Verifiers must check both fields.


(If you want the code to accept both keys during a grace period, change ALLOWED_KEYS to load from env list and allow selecting key_version via a query/header.)
