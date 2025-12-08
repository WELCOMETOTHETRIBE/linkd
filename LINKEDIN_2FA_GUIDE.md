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

### Option 3: Export Browser Cookies (Advanced)

If you're already logged into LinkedIn in a browser:

1. Use browser extensions to export cookies (e.g., "Cookie-Editor" for Chrome/Firefox)
2. Export cookies for `linkedin.com`
3. Import them into the app (this feature would need to be implemented)

### Option 4: Use LinkedIn Session Cookies

If you have an active LinkedIn session in your browser, you can extract the cookies and use them. However, cookies expire, so this is a temporary solution.

## Why This Happens

LinkedIn detects automated login attempts and requires additional verification to protect your account. This is a security feature, not a bug.

## Current Status

The app will detect 2FA requirements and provide clear error messages explaining the situation. Automated 2FA bypass is not possible due to LinkedIn's security measures.

