# Week 2 Frontend Security Notes

## Day 1: JWT Login Flow + Protected API Testing

### What was implemented
- React login page at `/login`.
- Access token stored in `sessionStorage`.
- Axios request interceptor attaches `Authorization: Bearer <token>`.
- Axios response interceptor clears token and redirects to `/login` on `401`.
- Protected routes require authentication before rendering dashboard pages.

### Common frontend auth mistakes
- Storing tokens in `localStorage` (long-lived exposure risk).
- Not handling `401` globally, causing silent stale-session bugs.
- Forgetting to protect routes client-side, exposing internal data views.
- Mixing API base URLs (`localhost` vs `127.0.0.1`) and then misdiagnosing CORS/auth issues.

### API protection validation matrix
- No JWT: expected `401 Authentication credentials were not provided`.
- Invalid JWT: expected `401 token_not_valid`.
- Valid JWT: expected `200` and owner-scoped data only.

## Day 2: API Keys in UI

### What was implemented
- On agent creation, UI requests one API key and displays it once.
- Each listed agent includes `Regenerate key` action.
- Regeneration requests backend rotation endpoint and displays new one-time key.
- Warning panel explains safe API-key handling.

### How API keys should be exposed
- Show only at creation/rotation time.
- Encourage immediate copy into secret manager (Vault/SSM/etc.).
- Never re-display plaintext keys from backend.

### How API keys should NOT be exposed
- Do not store in browser persistent storage.
- Do not log in console/network diagnostics.
- Do not include in screenshots, tickets, or version control.
- Do not send to execution services as user JWT substitutes.

