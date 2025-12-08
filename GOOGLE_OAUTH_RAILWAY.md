# Google OAuth Setup for Railway

## ✅ Google OAuth Works on Railway!

The warning message you see is **only** about LinkedIn browser-based authentication. Google OAuth for dashboard login works perfectly on Railway.

## Setup Steps

### 1. Get Google OAuth Credentials

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create or select a project
3. Go to **APIs & Services** > **Credentials**
4. Click **+ CREATE CREDENTIALS** > **OAuth client ID**
5. Configure OAuth consent screen if needed
6. Create OAuth Client ID:
   - Application type: **Web application**
   - Name: "LinkD Dashboard"
   - **Authorized JavaScript origins:**
     - `https://your-app.railway.app` (your Railway domain)
   - **Authorized redirect URIs:**
     - `https://your-app.railway.app/auth/google/callback` (your Railway domain + callback path)
   - Click **Create**
7. Copy the **Client ID** and **Client Secret**

### 2. Set Environment Variables in Railway

1. Go to your Railway project dashboard
2. Click on your service
3. Go to **Variables** tab
4. Add these variables:

```
GOOGLE_CLIENT_ID=your_client_id_here.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=your_client_secret_here
SECRET_KEY=generate-a-random-secret-key-here
BASE_URL=https://your-app.railway.app
```

**Generate SECRET_KEY:**
```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

### 3. Important Notes

- **BASE_URL**: Railway automatically sets `RAILWAY_PUBLIC_DOMAIN`, but you should also set `BASE_URL` explicitly to your Railway domain (with `https://`)
- **Redirect URI**: Must match exactly in Google Console: `https://your-app.railway.app/auth/google/callback`
- **HTTPS**: Railway provides HTTPS automatically, so use `https://` in your redirect URI

### 4. Test It

1. After setting variables, Railway will redeploy
2. Visit your Railway domain: `https://your-app.railway.app`
3. You should be redirected to `/login`
4. Click "Sign in with Google"
5. Complete the OAuth flow
6. You should be redirected back to the dashboard

## Troubleshooting

### "OAuth not configured" error
- Make sure `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` are set in Railway variables
- Check that variables don't have extra spaces or quotes

### "Redirect URI mismatch" error
- Go to Google Cloud Console > Credentials
- Check that the redirect URI in Google Console **exactly** matches: `https://your-app.railway.app/auth/google/callback`
- Make sure you're using `https://` not `http://`
- The domain must match your Railway domain exactly

### "Access blocked" error
- If your app is in testing mode, add your email as a test user in Google Cloud Console
- Go to **OAuth consent screen** > **Test users** > **Add users**

## Summary

- ✅ **Google OAuth for dashboard login** = Works on Railway
- ❌ **LinkedIn browser-based auth** = Doesn't work on Railway (use environment variables instead)

Both are separate features and don't affect each other!

