# LinkedIn 2FA (Two-Factor Authentication) Guide

## Problem

LinkedIn requires two-factor authentication (2FA) for security, which prevents automated login using just username and password.

## Solutions

### Option 1: Temporarily Disable 2FA (Not Recommended)

1. Go to LinkedIn Settings → Security
2. Find "Two-step verification" or "2FA"
3. Temporarily disable it
4. Try connecting again
5. **Important**: Re-enable 2FA after successful connection for security

**Security Warning**: Disabling 2FA reduces your account security. Only do this temporarily.

### Option 2: Use "Remember This Device" Feature (Recommended)

1. Log in to LinkedIn manually through a regular browser
2. When prompted for 2FA, complete it
3. Check the "Remember this device" or "Don't ask again on this device" option
4. LinkedIn will remember your device and may not require 2FA for future logins
5. Then try connecting through the app again

**Note**: This may still require 2FA occasionally, especially from new IP addresses.

### Option 3: Export and Import Browser Cookies (Recommended for 2FA)

If you're already logged into LinkedIn in a browser:

1. **Export cookies from your browser:**
   - Install a cookie export extension (e.g., "Cookie-Editor" for Chrome/Firefox)
   - Log in to LinkedIn in your browser
   - Click the extension icon → Export → Select "JSON" format
   - Copy the exported JSON

   **OR use Developer Tools:**
   - Open Developer Tools (F12)
   - Go to Application tab → Cookies → `https://www.linkedin.com`
   - Copy cookies manually or use a cookie export extension

2. **Import cookies into the app:**
   - Go to `/linkedin/connect` page
   - Scroll down to "Alternative: Import Cookies" section
   - Paste your exported cookies JSON into the textarea
   - Click "Import Cookies"
   - The app will validate and save your cookies

**Important cookies to include:**
- `li_at` - Authentication token (most important)
- `JSESSIONID` - Session ID
- `bcookie`, `bscookie` - Browser cookies

**Cookie format example:**
```json
[
  {
    "name": "li_at",
    "value": "your-cookie-value",
    "domain": ".linkedin.com",
    "path": "/"
  },
  {
    "name": "JSESSIONID",
    "value": "your-session-id",
    "domain": ".linkedin.com",
    "path": "/"
  }
]
```

**Note:** Cookies expire after some time (usually 30-90 days), so you may need to re-export and import them periodically.

## Why This Happens

LinkedIn detects automated login attempts and requires additional verification to protect your account. This is a security feature, not a bug.

## Current Status

The app will detect 2FA requirements and provide clear error messages explaining the situation. Automated 2FA bypass is not possible due to LinkedIn's security measures.

