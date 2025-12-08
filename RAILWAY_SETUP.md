# Railway Setup Guide for LinkedIn Authentication

## Option 1: Use Environment Variables (Recommended for Railway)

### Step 1: Set Environment Variables in Railway

1. Go to your Railway project dashboard
2. Click on your service
3. Go to the **Variables** tab
4. Add these environment variables:

```
INTERNAL_SITE_USERNAME=your_linkedin_email@example.com
INTERNAL_SITE_PASSWORD=your_linkedin_password
```

**Important Security Note:**
- Never commit these credentials to git
- Railway encrypts environment variables at rest
- Only set these if you trust Railway's security

### Step 2: How It Works

Once set, the app will:
- Automatically use these credentials when scraping LinkedIn profiles
- Log in to LinkedIn programmatically (headless browser)
- Store session cookies for reuse
- Work without requiring interactive browser authentication

### Step 3: Test It

1. After setting the variables, Railway will automatically redeploy
2. Try creating a scrape job or scraping a URL directly
3. The app should authenticate automatically using your credentials

## Option 2: Import Cookies (Advanced)

If you prefer to connect LinkedIn locally and export cookies:

### Step 1: Connect Locally

1. Run the app locally on your machine
2. Go to `/linkedin/connect` and complete the browser-based authentication
3. The cookies will be stored in the database

### Step 2: Export Cookies

You can export cookies from the database or session storage. The cookies are stored in the `linkedin_sessions` table or in session storage.

### Step 3: Import to Railway

This would require:
- Access to Railway's database
- Or a cookie import endpoint (not currently implemented)

**Note:** This option is more complex and not recommended unless you have specific requirements.

## Option 3: Direct URL Scraping (Works with Stored Cookies)

If you've previously authenticated (either via environment variables or locally), you can:

1. Use the `/scrape-url` endpoint directly
2. The app will use stored cookies if available
3. If cookies are expired, it will re-authenticate using environment variables (if set)

## Troubleshooting

### "Authentication failed" errors

1. **Check credentials are correct:**
   - Verify `INTERNAL_SITE_USERNAME` and `INTERNAL_SITE_PASSWORD` are set correctly
   - Make sure there are no extra spaces or quotes

2. **LinkedIn 2FA:**
   - If you have 2FA enabled, you may need to use an app-specific password
   - Or temporarily disable 2FA for the scraping account

3. **LinkedIn blocking:**
   - LinkedIn may block automated logins
   - Try using a less frequently used account
   - Add delays between requests

### "No cookies available" errors

- Make sure environment variables are set
- Check Railway logs for authentication errors
- The app will attempt to authenticate automatically when needed

## Security Best Practices

1. **Use a dedicated LinkedIn account** for scraping (not your personal account)
2. **Rotate credentials** periodically
3. **Monitor Railway logs** for authentication issues
4. **Use Railway's secrets management** (environment variables are encrypted)
5. **Don't share credentials** or commit them to version control

