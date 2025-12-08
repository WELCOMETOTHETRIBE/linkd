# Railway Deployment Guide

## Quick Setup

1. **Connect your GitHub repository** to Railway
2. **Set Environment Variables** in Railway dashboard:
   - `SECRET_KEY` - Generate a secure random key: `python -c "import secrets; print(secrets.token_urlsafe(32))"`
   - `BASE_URL` - Will be auto-set from Railway's domain, but you can override if needed
   - `GOOGLE_CLIENT_ID` - (Optional) For Google OAuth dashboard login
   - `GOOGLE_CLIENT_SECRET` - (Optional) For Google OAuth dashboard login
   - `INTERNAL_SITE_USERNAME` - (Optional) LinkedIn email
   - `INTERNAL_SITE_PASSWORD` - (Optional) LinkedIn password

3. **Important Notes:**
   - Railway automatically provides `PORT` and `RAILWAY_PUBLIC_DOMAIN` environment variables
   - The app will use `RAILWAY_PUBLIC_DOMAIN` for OAuth redirects automatically
   - Make sure to add `https://your-railway-domain.railway.app/auth/google/callback` to your Google OAuth authorized redirect URIs

## Playwright on Railway

Playwright requires browser binaries. Railway's build process should install them automatically, but if you encounter issues:

1. The build process runs `playwright install chromium` automatically
2. If browsers aren't available, the app will fall back to WeasyPrint for PDF generation

## Database

The app uses SQLite by default. On Railway, the database file will be stored in the project directory. For production, consider using Railway's PostgreSQL addon.

## Static Files

Static files are served from `app/web/static/`. Make sure this directory exists (it's created automatically on startup).

## Troubleshooting

- **Build fails**: Check that `requirements.txt` is up to date
- **App won't start**: Check Railway logs for errors
- **OAuth redirects fail**: Make sure `BASE_URL` is set correctly and matches your Railway domain

