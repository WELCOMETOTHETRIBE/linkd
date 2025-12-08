# LinkedIn Authentication Setup

This guide explains how to configure LinkedIn authentication for scraping candidate profiles.

## Authentication Methods

The scraper supports two methods to authenticate with LinkedIn:

### 1. Email/Password Login (Default)

Use your LinkedIn email and password directly.

**Configuration in `.env`:**
```bash
INTERNAL_SITE_BASE_URL=https://www.linkedin.com/login
INTERNAL_SITE_USERNAME=your_linkedin_email@example.com
INTERNAL_SITE_PASSWORD=your_linkedin_password
LINKEDIN_USE_GOOGLE_OAUTH=false
```

### 2. Google OAuth via LinkedIn (Recommended)

LinkedIn allows signing in with Google. This method:
- Uses Google OAuth through LinkedIn's interface
- More secure (no password stored)
- Handles 2FA automatically if configured on Google account

**Configuration in `.env`:**
```bash
INTERNAL_SITE_BASE_URL=https://www.linkedin.com/login
INTERNAL_SITE_USERNAME=your_google_email@gmail.com
INTERNAL_SITE_PASSWORD=your_google_password
LINKEDIN_USE_GOOGLE_OAUTH=true
```

**Note:** You must use the same Google account that's linked to your LinkedIn account.

## How It Works

1. **Dashboard Login (Google OAuth)**: Users log into the web dashboard using Google OAuth
2. **LinkedIn Login (Browser Automation)**: When scraping, the browser automatically logs into LinkedIn using either:
   - Email/password directly
   - Google OAuth (if `LINKEDIN_USE_GOOGLE_OAUTH=true`)

## Setup Steps

### For Email/Password Login:

1. Update `.env`:
   ```bash
   INTERNAL_SITE_USERNAME=your_linkedin_email@example.com
   INTERNAL_SITE_PASSWORD=your_linkedin_password
   LINKEDIN_USE_GOOGLE_OAUTH=false
   ```

2. Test the login:
   ```bash
   # The scraper will automatically use these credentials when running jobs
   ```

### For Google OAuth Login:

1. Ensure your LinkedIn account is linked to a Google account
2. Update `.env`:
   ```bash
   INTERNAL_SITE_USERNAME=your_google_email@gmail.com
   INTERNAL_SITE_PASSWORD=your_google_password
   LINKEDIN_USE_GOOGLE_OAUTH=true
   ```

3. Test the login - the scraper will:
   - Click "Continue with Google" on LinkedIn
   - Enter your Google credentials
   - Complete the OAuth flow
   - Return to LinkedIn authenticated

## Troubleshooting

### "Login verification failed"

**Possible causes:**
- LinkedIn requires 2FA verification
- Incorrect credentials
- LinkedIn detected automated login

**Solutions:**
1. **2FA**: If your LinkedIn account has 2FA enabled, you may need to:
   - Temporarily disable 2FA for automation
   - Or use Google OAuth method (handles 2FA better)
   - Or manually complete 2FA on first login, then use browser context persistence

2. **Incorrect credentials**: Double-check your email/password in `.env`

3. **LinkedIn bot detection**: 
   - Try running in non-headless mode first to see what's happening
   - LinkedIn may require CAPTCHA - this needs manual intervention
   - Consider using browser context persistence (see below)

### "Could not find email input field"

**Solution:**
- LinkedIn's page structure may have changed
- Check `app/auth.py` and update selectors if needed
- Run in non-headless mode to debug: Set `headless=False` in `app/workflow.py`

### Browser Context Persistence (Advanced)

To avoid logging in every time, you can persist the browser context:

1. Modify `app/browser.py` to save/load browser context
2. This allows reusing authenticated sessions
3. Reduces login frequency and 2FA prompts

## Testing Authentication

Test LinkedIn login directly:

```python
from app.browser import get_page
from app.auth import login

async def test_login():
    async with get_page(headless=False) as page:  # Non-headless to see what happens
        await login(page)
        # Should be logged into LinkedIn now
```

## Security Notes

- **Never commit `.env` file** - it contains sensitive credentials
- **Use environment-specific credentials** - different for dev/prod
- **Rotate passwords regularly** - especially if using direct password login
- **Consider using Google OAuth** - more secure than password storage

## LinkedIn Rate Limits

LinkedIn may rate limit automated access:
- Don't scrape too aggressively
- Add delays between requests
- Respect LinkedIn's Terms of Service
- Consider using LinkedIn's official API for production use

