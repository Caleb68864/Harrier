# Spec 11 - render path: bound decompressed bodies (O37)

Task: L11
Depends: none
Verify: tests/test_hardening_1214_render.py tests/test_render_pinning.py tests/test_verify.py
Requires: tests/test_hardening_1214_render.py

Allowed files: `src/harrier/verify.py`, `tests/test_hardening_1214_render.py` (new).
Read first: `_decode_body`, `_RENDER_MAX_BODY` and their callers in `src/harrier/verify.py`.

`_decode_body` calls `zlib.decompress` with no output limit, so a small gzip/deflate body can
inflate to gigabytes. Rewrite it with `zlib.decompressobj(wbits)` and
`decompress(body, _RENDER_MAX_BODY + 1)`; if the output exceeds `_RENDER_MAX_BODY`, or
`unconsumed_tail` is non-empty (more data would follow), return `None` (the body is dropped,
exactly like br/zstd today). Keep: identity/empty encoding returns the body; gzip/x-gzip use
`16 + zlib.MAX_WBITS`; deflate tries zlib-wrapped then raw (`-zlib.MAX_WBITS`); a corrupt
stream returns `None`; unknown encodings return `None`. Also handle a truncated stream
(decompressobj does not raise; treat `not eof` as corrupt -> `None`).
Tests, all pure in-memory:
1. gzip of 1 KB text decodes back to the same bytes.
2. deflate (zlib-wrapped) and raw deflate both decode.
3. gzip of `b"\0" * (_RENDER_MAX_BODY + 10)` (compresses to a few KB) returns `None`, and the
   call takes well under 5 s and does not allocate more than ~2x the cap (assert only that it
   returns None quickly).
4. a body exactly `_RENDER_MAX_BODY` bytes inflated is returned.
5. garbage with `gzip` encoding returns `None`; `br` returns `None`; `None`/`identity` returns
   the input unchanged.
6. a truncated gzip stream returns `None`.
Out of scope: everything else in verify.py.
