# Security review (Phase 5)

Scope: manual code review of the backend security paths plus the changes below.
**Not done:** penetration test, dependency scan of the final Docker images, load test, review of the
Next.js build output, or any legal/compliance assessment. New tests were written but **not yet run**.

## Confirmed good (from code review)
- Every analysis/report lookup is filtered by owner; another user's id returns "not found" (no IDOR).
- Passwords: Argon2id, constant-time check even for unknown emails, policy enforced server-side.
- Sessions: random token, only its hash stored, HTTP-only cookie, CSRF token bound to the session (HMAC).
- Reset/verify tokens: random, hashed in the database, single use, expiring; reset signs out all sessions.
- Uploads: size cap while streaming, magic-byte check, pixel cap, random server-side names, private folder,
  partial files removed on failure, no file name ever used as a path.
- Admin endpoints return counts, accounts and logs only; no files or file names.
- Public share page returns the result category only and is rate-limited.

## Fixed in this phase
1. **Password change now signs out all other devices** (before, a stolen session survived it) and is rate-limited.
2. **Account deletion now requires the password** (before, a hijacked session alone could erase everything).
3. **Emails are sent after the response** so response time no longer reveals whether an email has an account.
4. **Receipt model loads with `weights_only=True`**, so a tampered model file cannot run code when loaded.

## Added after the first review
5. **Two-factor sign-in (TOTP)**: setup needs the password, codes can't be replayed, wrong codes are rate-limited (5 per 15 min), recovery codes are single-use and stored hashed.
6. **Account deletion now erases the email, name and password hash** on the account record, not just the files.
7. **Content-Security-Policy** and Permissions-Policy headers on the web pages.

## Open risks (not fixed)
- Video decoding uses OpenCV/FFmpeg on untrusted files. Keep the API container non-root (done) and update
  OpenCV regularly; consider a separate locked-down worker later.
- Rate-limit counters live in process memory and reset on restart; no Redis yet.
- Jobs run in an in-process thread: a long video delays others (availability, not confidentiality).
- The web pages now send a Content-Security-Policy, but it still allows inline scripts ('unsafe-inline') because Next.js needs them without nonces. Add nonces later for a stricter policy.
- No HSTS until HTTPS is enabled (the API adds it when `COOKIE_SECURE=true`).
- Two-factor sign-in (authenticator app + recovery codes) exists but is optional and not enforced for admins. The authenticator secret is stored unencrypted in the database, so a database leak would expose it (use disk/database encryption). No admin-action alerts beyond the audit log.
- The two remaining `npm audit` items are inside Next.js's bundled PostCSS (build-time only).
- Uploaded files are not encrypted at rest by the application; use an encrypted disk/volume on the server.
- Privacy Policy and Terms are placeholders; no regulatory compliance is claimed.
