# Authenticated HTTP Smoke — 2026-11-27

## Method

```text
app = create_app()
test_client session:
  user_id   = local
  workspace = ws_default
```

No user creation, no write endpoint, no data mutation.

## Results

| Path | Status |
|---|---:|
| /api/claims | 200 |
| /api/claims/claim_hcc_triple_os | 200 |
| /api/claims/claim_hcc_triple_os/evidence-audit | 200 |
| /api/claim-proposals | 200 |
| /api/artifacts | 200 |
| /api/artifacts/art_d77a7535c5ad457f | 200 |
| /api/artifacts/art_d77a7535c5ad457f/projection | 200 |
| /api/artifacts/art_d77a7535c5ad457f/events | 200 |

## Conclusion

```text
PASS
```

Claims / Publication schema 迁移后的认证读路径全部可用。

## Script

```bash
python scripts/http_smoke_authed.py
```
