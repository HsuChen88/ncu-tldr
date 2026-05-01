# ARQ Job Result Fields (Redis)

This document explains the fields stored in Redis for ARQ job results in this project.

## Example

```json
{
  "t": 1,
  "f": "cleanup_expired_tokens_task",
  "a": [],
  "k": {},
  "et": 1777626738916,
  "s": true,
  "r": {
    "deleted": 2
  },
  "st": 1777626738977,
  "ft": 1777626739022,
  "q": "arq:background_queue",
  "id": "34d84391bd574dd58dafcdc36d3d503c"
}
```

## Field Reference

- `t`: Internal status code (ARQ)
- `f`: Task function name
- `a`: Positional args
- `k`: Keyword args
- `et`: Enqueue time (Unix milliseconds)
- `s`: Success flag
- `r`: Task return value
- `st`: Start time (Unix milliseconds)
- `ft`: Finish time (Unix milliseconds)
- `q`: Queue name (Redis key)
- `id`: Job ID

## Notes

- All time fields are Unix timestamps in milliseconds.
- The meaning of `t` values depends on the ARQ version in use. If you need the exact mapping,
  confirm it against the installed ARQ version and update this document.
