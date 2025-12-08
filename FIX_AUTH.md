# Fixing Authentication Issues

## Problem
Authentication isn't working or not redirecting back to localhost.

## Common Issues and Solutions

### 1. Missing BASE_URL in .env
**Problem:** The callback URL can't be constructed properly.

**Solution:** Add to your `.env` file:
```bash
BASE_URL=http://localhost:8000
```

### 2. Redirect URI Mismatch in Google Console
**Problem:** Google OAuth rejects the callback because the redirect URI doesn't match.

**Solution:**
1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Navigate to **APIs & Services** > **Credentials**
3. Click on your OAuth 2.0 Client ID
4. Under **Authorized redirect URIs**, make sure you have:
   - `http://localhost:8000/auth/google/callback` (exact match, no trailing slash)
5. Under **Authorized JavaScript origins**, make sure you have:
   - `http://localhost:8000` (exact match, no trailing slash)
6. Click **Save**

### 3. Missing Google OAuth Credentials
**Problem:** Google OAuth isn't configured.

**Solution:** Add to your `.env` file:
```bash
GOOGLE_CLIENT_ID=your_client_id_here.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=your_client_secret_here
```

### 4. Missing SECRET_KEY
**Problem:** Sessions aren't persisting.

**Solution:** Generate and add to `.env`:
```bash
SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')
```

### 5. Server Not Restarted After .env Changes
**Problem:** Changes to .env aren't loaded.

**Solution:** Restart the server:
```bash
# Stop the server (Ctrl+C) and restart
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

## Quick Fix Checklist

- [ ] `.env` file exists and has `BASE_URL=http://localhost:8000`
- [ ] `.env` file has `SECRET_KEY` set (generate with: `python3 -c 'import secrets; print(secrets.token_urlsafe(32))'`)
- [ ] `.env` file has `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` (if using Google OAuth)
- [ ] Google Console has redirect URI: `http://localhost:8000/auth/google/callback`
- [ ] Google Console has JavaScript origin: `http://localhost:8000`
- [ ] Server has been restarted after .env changes
- [ ] Browser cookies are enabled
- [ ] You're accessing via `http://localhost:8000` (not `127.0.0.1`)

## Testing

1. Visit `http://localhost:8000/login`
2. Click "Sign in with Google"
3. You should be redirected to Google
4. After authentication, you should be redirected back to `http://localhost:8000/`

If you see a "redirect_uri_mismatch" error, double-check the redirect URI in Google Console matches exactly: `http://localhost:8000/auth/google/callback`

