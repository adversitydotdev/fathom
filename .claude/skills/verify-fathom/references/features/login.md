# Sign-in (`/login`)

## Sub-features

- Optional CMMC system use notice (`FATHOM_LOGIN_NOTICE` / `LoginNotice`).
- OIDC continue via `/v1/auth/oidc/{provider}/begin`.

## How to get to it (user POV)

- Open `/login?provider={name}&redirect_to=/path`.
- Or hit OIDC begin with a notice configured: the API redirects to `/login` first.

## Driving it

- `pnpm drive aria /login?provider=google&redirect_to=/`
- With notice: checkbox must be checked before **Continue to sign in** navigates.
- `e2e/login-notice.spec.ts` covers notice on and off (mock `/v1/auth/login`).

## Gotchas

- Login options load client-side from `GET /v1/auth/login`.
- Empty notice skips the checkbox (today's OIDC behavior).