# Auth testing (custom JWT + bcrypt)
- Login: POST /api/auth/login {email,password} → access_token
- Forgot: POST /api/auth/forgot-password {email} → always 200; creates db.password_reset_tokens (sha256 token_hash, 60-min expiry, max 3 per 10 min) and emails /reset-password?token=…
- Reset: POST /api/auth/reset-password {token,new_password(≥8)} → 200 {ok,email}; token single-use; invalid/expired → 400
- Admin fallback: POST /api/auth/admin/reset-user-password {email|user_id, new_password?} (admin token)
- UI: /login "Forgotten password?" link → /forgot-password → /reset-password?token=
- Credentials: /app/memory/test_credentials.md
