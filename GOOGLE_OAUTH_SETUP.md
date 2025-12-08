# Google OAuth Setup Guide

This guide will help you set up Google OAuth authentication for the Candidate Pool Scraper dashboard.

## Step 1: Create Google Cloud Project

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Click on the project dropdown at the top
3. Click **New Project**
4. Enter a project name (e.g., "Candidate Pool Scraper")
5. Click **Create**

## Step 2: Enable Google+ API

1. In your project, go to **APIs & Services** > **Library**
2. Search for "Google+ API"
3. Click on it and click **Enable**

## Step 3: Create OAuth Credentials

1. Go to **APIs & Services** > **Credentials**
2. Click **+ CREATE CREDENTIALS** > **OAuth client ID**
3. If prompted, configure the OAuth consent screen:
   - Choose **External** (unless you have a Google Workspace)
   - Fill in:
     - App name: "Candidate Pool Scraper"
     - User support email: Your email
     - Developer contact: Your email
   - Click **Save and Continue**
   - Add scopes: `email`, `profile`, `openid`
   - Click **Save and Continue**
   - Add test users (your email) if needed
   - Click **Save and Continue**
   - Review and click **Back to Dashboard**

4. Create OAuth Client ID:
   - Application type: **Web application**
   - Name: "Candidate Pool Scraper Web Client"
   - Authorized JavaScript origins:
     - `http://localhost:8000` (for development)
     - `https://yourdomain.com` (for production)
   - Authorized redirect URIs:
     - `http://localhost:8000/auth/google/callback` (for development)
     - `https://yourdomain.com/auth/google/callback` (for production)
   - Click **Create**

5. Copy the **Client ID** and **Client Secret**

## Step 4: Configure Environment Variables

Add to your `.env` file:

```bash
GOOGLE_CLIENT_ID=your_client_id_here.apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=your_client_secret_here
SECRET_KEY=generate-a-random-secret-key-here-use-openssl-rand-hex-32
BASE_URL=http://localhost:8000
```

**Generate a secure SECRET_KEY:**
```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Or using OpenSSL:
```bash
openssl rand -hex 32
```

## Step 5: Restart the Server

Restart your FastAPI server to load the new configuration:

```bash
# Stop the server (Ctrl+C) and restart
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

## Testing

1. Visit `http://localhost:8000`
2. You should be redirected to `/login`
3. Click "Sign in with Google"
4. Select your Google account
5. Grant permissions
6. You should be redirected back to the dashboard

## Production Setup

For production:

1. Update `BASE_URL` in `.env` to your production domain
2. Add production callback URL in Google Cloud Console:
   - `https://yourdomain.com/auth/google/callback`
3. Update authorized JavaScript origins:
   - `https://yourdomain.com`
4. If your app is still in testing mode, add all user emails that should have access
5. Consider publishing your app in Google Cloud Console for public access

## Troubleshooting

**"OAuth not configured" error:**
- Make sure `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` are set in `.env`
- Restart the server after updating `.env`

**"Redirect URI mismatch" error:**
- Ensure the callback URL in Google Console exactly matches: `http://localhost:8000/auth/google/callback`
- Check that `BASE_URL` in `.env` matches your server URL

**"Access blocked" error:**
- If your app is in testing mode, add your email as a test user in Google Cloud Console
- Go to **OAuth consent screen** > **Test users** > **Add users**

**Session not persisting:**
- Make sure `SECRET_KEY` is set and is a secure random string
- Check that cookies are enabled in your browser

