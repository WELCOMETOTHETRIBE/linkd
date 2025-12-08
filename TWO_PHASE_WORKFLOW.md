# Two-Phase Scraping Workflow

This document explains the two-phase scraping workflow designed to respect LinkedIn's rate limits and company policies.

## Overview

The scraper operates in **two distinct phases** to ensure compliance and respect for LinkedIn's infrastructure:

1. **Phase 1: Search & Collect URLs** - Searches LinkedIn and collects profile URLs (no scraping)
2. **Phase 2: Scrape Profiles** - Visits each profile URL with delays, generates PDFs

## Phase 1: Search & Collect URLs

**What happens:**
- User submits a search query (e.g., "software engineer python")
- System logs into LinkedIn (using Google OAuth)
- Searches LinkedIn for matching profiles
- Collects all profile URLs found
- Stores URLs in database (as JSON array)
- **No profile pages are visited yet**
- Status: `phase1_completed`

**User sees:**
- List of profile URLs that will be scraped
- Can review before proceeding
- Option to start Phase 2

## Phase 2: Scrape Profiles

**What happens:**
- User reviews Phase 1 results and clicks "Start Phase 2"
- System logs into LinkedIn again
- For each profile URL:
  1. Navigate to profile page
  2. Generate PDF
  3. Extract structured data
  4. Save to database
  5. **Wait 20 seconds** before next profile
- Status: `phase2_running` → `completed`

**Rate Limiting:**
- **20 second delay** between each profile scrape (configurable via `SCRAPE_DELAY_SECONDS` in `.env`)
- Prevents overwhelming LinkedIn's servers
- Reduces risk of rate limiting or account restrictions

## Benefits

1. **Policy Compliance**: User can review what will be scraped before actual scraping
2. **Rate Limit Respect**: 20-second delays prevent aggressive scraping
3. **Transparency**: Clear separation between search and scraping
4. **Error Recovery**: If Phase 2 fails, URLs are already saved and can be retried
5. **Selective Scraping**: User can manually edit URL list before Phase 2 (future enhancement)

## Configuration

In your `.env` file:

```bash
# Delay between profile scrapes (seconds)
SCRAPE_DELAY_SECONDS=20

# Use Google OAuth for LinkedIn (recommended)
LINKEDIN_USE_GOOGLE_OAUTH=true
```

## Job Status Flow

```
pending → phase1_running → phase1_completed → phase2_running → completed
                                                      ↓
                                                   failed
```

## Usage

1. **Create Job**: Enter search query on home page
2. **Phase 1 Runs**: Automatically searches and collects URLs
3. **Review Results**: Check job detail page to see collected URLs
4. **Start Phase 2**: Click "Start Phase 2" button when ready
5. **Monitor Progress**: Watch as profiles are scraped with delays
6. **Access Results**: View scraped candidates and download PDFs

## Time Estimates

For a job with **100 profiles**:
- Phase 1: ~2-5 minutes (search + URL collection)
- Phase 2: ~33 minutes (100 profiles × 20 seconds = 2000 seconds)

**Total**: ~35-40 minutes for 100 profiles

## Best Practices

1. **Review Phase 1 results** before starting Phase 2
2. **Don't run multiple Phase 2 jobs simultaneously** - let one complete
3. **Adjust delay** if you encounter rate limiting (increase to 30+ seconds)
4. **Monitor job status** to catch any errors early
5. **Use during off-peak hours** if scraping large batches

## Troubleshooting

**Phase 1 fails:**
- Check LinkedIn login credentials
- Verify Google OAuth is working
- Check LinkedIn search is accessible

**Phase 2 fails mid-way:**
- URLs are already saved, can restart Phase 2
- Check individual profile URLs are accessible
- Some profiles may be private/inaccessible

**Rate limiting:**
- Increase `SCRAPE_DELAY_SECONDS` to 30 or 60
- Reduce batch size (process fewer profiles at once)
- Wait longer between Phase 2 runs

