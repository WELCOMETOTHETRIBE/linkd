# Google OAuth Setup Checklist for Railway

## Step 1: Check Current Status

After Railway redeploys, visit this URL to check if credentials are loaded:
```
https://your-app.railway.app/auth/google/status
```

This will show you:
- Whether Google OAuth is enabled
- If credentials are set
- What the BASE_URL is

## Step 2: Set Environment Variables in Railway

1. Go to Railway Dashboard → Your Service → **Variables** tab
2. Click **"New Variable"** and add these **exactly** as shown:

### Required Variables:

```
GOOGLE_CLIENT_ID=your_client_id_here.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=your_client_secret_here
SECRET_KEY=your-generated-secret-key-here
BASE_URL=https://linkd-production.up.railway.app
```

**Important:**
- No spaces around the `=` sign
- No quotes around values
- `BASE_URL` must start with `https://`
- Replace `linkd-production.up.railway.app` with your actual Railway domain

### Generate SECRET_KEY:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

## Step 3: Get Google OAuth Credentials

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Select or create a project
3. Go to **APIs & Services** → **Credentials**
4. Click **+ CREATE CREDENTIALS** → **OAuth client ID**
5. Configure OAuth consent screen if prompted
6. Create OAuth Client ID:
   - **Application type**: Web application
   - **Name**: LinkD Dashboard
   - **Authorized JavaScript origins**: 
     - `https://linkd-production.up.railway.app`
   - **Authorized redirect URIs**:
     - `https://linkd-production.up.railway.app/auth/google/callback`
   - Click **Create**
7. Copy the **Client ID** and **Client Secret**

## Step 4: Verify Setup

1. **Check Railway logs** - Look for:
   ```
   Google OAuth registered successfully
   Login page - Google OAuth enabled: True
   ```

2. **Visit the status endpoint**:
   ```
   https://your-app.railway.app/auth/google/status
   ```
   Should show `"google_enabled": true`

3. **Visit login page**:
   ```
   https://your-app.railway.app/login
   ```
   The "Sign in with Google" button should be **clickable** (not greyed out)

## Step 5: Test Authentication

1. Click "Sign in with Google"
2. You should be redirected to Google
3. Sign in with your Google account
4. You should be redirected back to the dashboard

## Troubleshooting

### Button Still Greyed Out

1. **Check Railway Variables**:
   - Make sure variables are named exactly: `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`
   - No typos or extra spaces
   - Values don't have quotes

2. **Check Railway Logs**:
   - Look for: `Google OAuth not configured`
   - Check what it says about `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`

3. **Verify Railway Redeployed**:
   - After adding variables, Railway should auto-redeploy
   - Wait for deployment to complete

4. **Check Status Endpoint**:
   - Visit `/auth/google/status` to see what's detected

### "Redirect URI Mismatch" Error

- Go to Google Cloud Console → Credentials
- Check that redirect URI **exactly** matches: `https://your-app.railway.app/auth/google/callback`
- Must use `https://` not `http://`
- Domain must match your Railway domain exactly

### Still Not Working?

1. Check Railway logs for errors
2. Visit `/auth/google/status` to see configuration
3. Make sure you're using the correct Railway domain in all places

