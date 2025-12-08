"""Search functionality for LinkedIn"""
from playwright.async_api import Page
import logging

logger = logging.getLogger(__name__)

# LinkedIn search selectors (updated for current LinkedIn structure)
LINKEDIN_SEARCH_INPUT = "input[placeholder*='Search'], input.search-global-typeahead__input, input[aria-label*='Search']"
LINKEDIN_SEARCH_BUTTON = "button[aria-label*='Search'], button.search-global-typeahead__button"
LINKEDIN_PEOPLE_TAB = "button[data-control-name='nav.search_vertical_people'], a[href*='people']"
# Updated result selectors for current LinkedIn
LINKEDIN_RESULT_CARD = ".reusable-search__result-container, .entity-result, li[data-chameleon-result-urn], .search-result, [data-test-id='search-result']"
LINKEDIN_PROFILE_NAME = ".entity-result__title-text a, .search-result__info h3, .entity-result__title a, .search-result__title-link"
LINKEDIN_PROFILE_HEADLINE = ".entity-result__primary-subtitle, .search-result__snippets, .entity-result__summary"
LINKEDIN_PROFILE_LOCATION = ".entity-result__secondary-subtitle, .search-result__location"
LINKEDIN_PROFILE_LINK = "a[href*='/in/'], .entity-result__title-text a, .search-result__result-link"


async def search_candidates(
    page: Page,
    query: str,
    max_results: int | None = None
) -> list[dict]:
    """
    Run a search on LinkedIn and return a list of candidate summaries with row indices.
    Note: LinkedIn results are clickable rows without href attributes, so we return
    indices to click later instead of URLs.
    
    Args:
        page: Playwright page object
        query: Search query string
        max_results: Maximum number of results to return (None for all)
        
    Returns:
        List of candidate summary dicts with keys:
        - index: int (row index to click)
        - candidate_name: str
        - role: str | None
        - location: str | None
        - profile_url: str | None (may be None until clicked)
    """
    logger.info(f"Searching LinkedIn for: {query}")
    
    # Set longer timeout for search operations
    page.set_default_timeout(60000)
    page.set_default_navigation_timeout(60000)
    
    # Format query for URL encoding
    # LinkedIn search URLs support "AND" in the URL, so we can keep it
    import urllib.parse
    encoded_query = urllib.parse.quote(query)
    
    # Construct LinkedIn search URL directly
    # Format: https://www.linkedin.com/search/results/people/?keywords=QUERY&origin=GLOBAL_SEARCH_HEADER
    search_url = f"https://www.linkedin.com/search/results/people/?keywords={encoded_query}&origin=GLOBAL_SEARCH_HEADER"
    
    logger.info(f"Navigating directly to LinkedIn search URL: {search_url}")
    
    # Navigate directly to the search results page
    try:
        await page.goto(search_url, wait_until="domcontentloaded", timeout=60000)
        logger.info("Successfully navigated to search results page")
    except:
        # Fallback: try without strict waiting
        await page.goto(search_url, timeout=60000)
        logger.info("Navigated to search results page (fallback)")
    
    await page.wait_for_timeout(3000)  # Wait for page to load
    
    # Check current URL to confirm we're on the search results page
    current_url = page.url
    logger.info(f"Current URL: {current_url}")
    
    # Verify we're on the people search results page
    if "/search/results/people/" not in current_url:
        logger.warning(f"Not on people search page. Current URL: {current_url}")
        # Try to click People tab if we're on all results
        if "/search/results/all/" in current_url:
            logger.info("On 'all results' page, trying to click People tab")
            try:
                await page.wait_for_selector(LINKEDIN_PEOPLE_TAB, timeout=5000)
                await page.click(LINKEDIN_PEOPLE_TAB)
                await page.wait_for_timeout(3000)
                current_url = page.url
                logger.info(f"Clicked People tab. New URL: {current_url}")
            except Exception as e:
                logger.warning(f"Could not click People tab: {e}")
    
    # Give it more time for content to render - LinkedIn loads results dynamically
    logger.info("Waiting for results to render...")
    await page.wait_for_timeout(5000)
    
    # Try to wait for any result elements to appear
    try:
        # Wait for any of the result selectors to appear
        await page.wait_for_selector(".reusable-search__result-container, .entity-result, li[data-chameleon-result-urn]", timeout=15000)
        logger.info("Result elements detected on page")
    except:
        logger.warning("No result elements detected after wait, but continuing...")
    
    # Parse results
    candidates = []
    
    # Scroll to load more results (with timeout protection)
    logger.info("Scrolling to load more results")
    for i in range(3):  # Scroll 3 times to load more
        try:
            await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            await page.wait_for_timeout(3000)  # Wait longer for lazy-loaded content
            logger.info(f"Scroll {i+1}/3 completed")
        except Exception as e:
            logger.warning(f"Error during scroll {i+1}: {e}")
            # Continue anyway
            await page.wait_for_timeout(1000)
    
    # Wait a bit more for content to load
    await page.wait_for_timeout(2000)
    
    # Final check - take a screenshot for debugging if no results
    current_url = page.url
    logger.info(f"Final URL before extracting results: {current_url}")
    
    # Find result cards - try multiple strategies
    logger.info("Looking for result cards")
    result_elements = []
    
    # Strategy 1: Try primary selector
    result_elements = await page.query_selector_all(LINKEDIN_RESULT_CARD)
    logger.info(f"Primary selector found {len(result_elements)} result elements")
    
    # Strategy 2: If no results, try alternative selectors
    if len(result_elements) == 0:
        logger.warning("No results found with primary selector, trying alternatives")
        alt_selectors = [
            ".reusable-search__result-container",
            ".entity-result",
            "li[data-chameleon-result-urn]",
            ".search-result",
            "[data-test-id='search-result']",
            "ul.search-results__list > li",
            ".search-result__wrapper",
            "[data-chameleon-result-urn]"
        ]
        for selector in alt_selectors:
            try:
                elements = await page.query_selector_all(selector)
                if len(elements) > 0:
                    result_elements = elements
                    logger.info(f"Found {len(result_elements)} results with selector: {selector}")
                    break
            except:
                continue
    
    # NEW APPROACH: Find clickable result rows (they don't have href attributes)
    logger.info("Finding clickable result rows on LinkedIn search page")
    
    # Use JavaScript to find all clickable result rows/cards with improved extraction
    result_rows_data = await page.evaluate("""
        () => {
            const rows = [];
            // Try multiple selectors for result rows
            const selectors = [
                '.reusable-search__result-container',
                '.entity-result',
                'li[data-chameleon-result-urn]',
                '.search-result',
                '[data-test-id="search-result"]',
                '.search-result__wrapper',
                'div[class*="result"]',
                'div[class*="entity"]',
                'ul.search-results__list > li',
                'div[data-chameleon-result-urn]'
            ];
            
            let foundElements = [];
            for (let selector of selectors) {
                try {
                    const elements = document.querySelectorAll(selector);
                    if (elements.length > 0) {
                        foundElements = Array.from(elements);
                        console.log(`Found ${foundElements.length} elements with selector: ${selector}`);
                        break;
                    }
                } catch (e) {
                    continue;
                }
            }
            
            // If no specific selector worked, try to find clickable divs/spans in search results area
            if (foundElements.length === 0) {
                const searchArea = document.querySelector('.search-results, [class*="search-results"], main, [role="main"]');
                if (searchArea) {
                    // Find clickable elements that might be result rows
                    const clickables = searchArea.querySelectorAll('div[role="button"], a, button, [onclick], li');
                    foundElements = Array.from(clickables).filter(el => {
                        // Filter to likely result rows (have some text content, not just icons)
                        const text = el.textContent || '';
                        const hasProfileLink = el.querySelector('a[href*="/in/"]') !== null;
                        return (text.length > 10 || hasProfileLink) && 
                               !text.includes('See more') && 
                               !text.includes('Show less') &&
                               !text.includes('Load more');
                    });
                    console.log(`Found ${foundElements.length} elements using fallback method`);
                }
            }
            
            // Extract data from each row
            foundElements.forEach((el, index) => {
                let name = 'Unknown';
                let profileUrl = null;
                let role = null;
                let location = null;
                
                // FIRST: Try to find profile URL from any link in the element
                const profileLinks = el.querySelectorAll('a[href*="/in/"]');
                if (profileLinks.length > 0) {
                    for (let link of profileLinks) {
                        const href = link.getAttribute('href');
                        if (href && href.includes('/in/')) {
                            // Extract clean URL
                            const urlMatch = href.match(/\\/in\\/([^\\/\\?&#]+)/);
                            if (urlMatch && urlMatch[1]) {
                                profileUrl = `https://www.linkedin.com/in/${urlMatch[1]}`;
                                // Try to extract name from URL slug
                                const slug = urlMatch[1];
                                const nameFromSlug = slug.split('-').map(word => 
                                    word.charAt(0).toUpperCase() + word.slice(1)
                                ).join(' ');
                                if (nameFromSlug && nameFromSlug.length > 2) {
                                    name = nameFromSlug;
                                }
                            }
                            break;
                        }
                    }
                }
                
                // Try to find name from text (even if obscured as "LinkedIn Member")
                const nameSelectors = [
                    '.entity-result__title-text',
                    '.entity-result__title-text a',
                    '.search-result__title-link',
                    '.search-result__info h3',
                    'h3',
                    'h2',
                    '[class*="name"]',
                    '[class*="title-text"]',
                    'a[href*="/in/"]',
                    'span[class*="name"]',
                    'div[class*="name"]'
                ];
                
                for (let sel of nameSelectors) {
                    try {
                        const nameEl = el.querySelector(sel);
                        if (nameEl) {
                            const nameText = (nameEl.textContent || nameEl.innerText || '').trim();
                            if (nameText && nameText.length > 0) {
                                // Even if it says "LinkedIn Member", use it as a placeholder
                                if (nameText.toLowerCase().includes('linkedin member')) {
                                    name = `LinkedIn Member ${index + 1}`;
                                } else if (nameText.length > 1) {
                                    name = nameText;
                                }
                                // If we found a real name, break
                                if (!name.toLowerCase().includes('linkedin member') && name.length > 2) {
                                    break;
                                }
                            }
                        }
                    } catch (e) {
                        continue;
                    }
                }
                
                // Try to find role/headline
                const roleSelectors = [
                    '.entity-result__primary-subtitle',
                    '.entity-result__summary',
                    '.search-result__snippets',
                    '[class*="headline"]',
                    '[class*="primary-subtitle"]',
                    '[class*="subtitle"]',
                    'span[class*="subtitle"]',
                    'div[class*="subtitle"]'
                ];
                for (let sel of roleSelectors) {
                    try {
                        const roleEl = el.querySelector(sel);
                        if (roleEl) {
                            role = (roleEl.textContent || roleEl.innerText || '').trim();
                            if (role && role.length > 0 && !role.toLowerCase().includes('linkedin member')) {
                                break;
                            }
                        }
                    } catch (e) {
                        continue;
                    }
                }
                
                // Try to find location
                const locSelectors = [
                    '.entity-result__secondary-subtitle',
                    '.search-result__location',
                    '[class*="location"]',
                    '[class*="secondary-subtitle"]',
                    'span[class*="location"]',
                    'div[class*="location"]'
                ];
                for (let sel of locSelectors) {
                    try {
                        const locEl = el.querySelector(sel);
                        if (locEl) {
                            location = (locEl.textContent || locEl.innerText || '').trim();
                            if (location && location.length > 0 && !location.toLowerCase().includes('linkedin member')) {
                                break;
                            }
                        }
                    } catch (e) {
                        continue;
                    }
                }
                
                // Fallback: if still no name, use index-based name
                if (name === 'Unknown' || name.length < 2) {
                    name = `Profile ${index + 1}`;
                }
                
                rows.push({
                    index: index,
                    name: name,
                    role: role,
                    location: location,
                    profile_url: profileUrl,
                    elementClass: (el.className || '').substring(0, 100), // Limit length
                    hasClickHandler: !!(el.onclick || el.getAttribute('onclick') || el.getAttribute('role') === 'button' || el.tagName === 'A')
                });
            });
            
            console.log(`Extracted ${rows.length} candidate rows`);
            return rows;
        }
    """)
    
    if not result_rows_data or len(result_rows_data) == 0:
        logger.warning("No result rows found - taking screenshot for debugging")
        try:
            screenshot_path = f"search_results_empty_{int(__import__('time').time())}.png"
            await page.screenshot(path=screenshot_path, full_page=True)
            logger.warning(f"Screenshot saved to {screenshot_path}")
            
            # Also log page HTML structure
            page_structure = await page.evaluate("""
                () => {
                    const main = document.querySelector('main, [role="main"]');
                    if (main) {
                        return {
                            className: main.className,
                            childCount: main.children.length,
                            firstChildClass: main.children[0] ? main.children[0].className : null
                        };
                    }
                    return null;
                }
            """)
            logger.warning(f"Page structure: {page_structure}")
        except Exception as e:
            logger.error(f"Error taking debug screenshot: {e}")
        return []
    
    logger.info(f"✅ Found {len(result_rows_data)} clickable result rows!")
    
    # Log sample of extracted data for debugging
    if len(result_rows_data) > 0:
        sample = result_rows_data[0]
        logger.info(f"Sample extracted data: name='{sample.get('name')}', role='{sample.get('role')}', location='{sample.get('location')}', profile_url='{sample.get('profile_url')}'")
    
    # Limit results if needed
    if max_results:
        result_rows_data = result_rows_data[:max_results]
    
    # Return candidates with indices and URLs (if found)
    candidates = []
    for row_data in result_rows_data:
        candidates.append({
            "index": row_data["index"],
            "candidate_name": row_data.get("name", f"Profile {row_data['index'] + 1}"),
            "role": row_data.get("role"),
            "location": row_data.get("location"),
            "profile_url": row_data.get("profile_url")  # May be None, will be set when we click
        })
    
    # Log summary
    urls_found = sum(1 for c in candidates if c.get("profile_url"))
    logger.info(f"Prepared {len(candidates)} candidates for clicking ({urls_found} with URLs found)")
    return candidates


async def get_result_row_locator(page: Page, index: int):
    """
    Get a locator for a specific result row by index.
    Uses JavaScript to dynamically find rows each time (handles SPA re-renders).
    """
    # Use JavaScript to find all result rows dynamically
    row_info = await page.evaluate("""
        (targetIndex) => {
            const selectors = [
                '.reusable-search__result-container',
                '.entity-result',
                'li[data-chameleon-result-urn]',
                '.search-result',
                '[data-test-id="search-result"]',
                'div[class*="result"]',
                'div[class*="entity"]'
            ];
            
            let foundElements = [];
            for (let selector of selectors) {
                const elements = document.querySelectorAll(selector);
                if (elements.length > 0) {
                    foundElements = Array.from(elements);
                    break;
                }
            }
            
            // If no specific selector worked, find clickable elements in search area
            if (foundElements.length === 0) {
                const searchArea = document.querySelector('.search-results, [class*="search-results"], main');
                if (searchArea) {
                    const clickables = searchArea.querySelectorAll('div[role="button"], a, button, [onclick]');
                    foundElements = Array.from(clickables).filter(el => {
                        const text = el.textContent || '';
                        return text.length > 10 && !text.includes('See more') && !text.includes('Show less');
                    });
                }
            }
            
            if (foundElements.length <= targetIndex) {
                return null;
            }
            
            const targetElement = foundElements[targetIndex];
            
            // Return a unique identifier we can use to find it again
            // Try to find a stable identifier
            let identifier = null;
            
            // Try data attributes
            if (targetElement.getAttribute('data-chameleon-result-urn')) {
                identifier = { type: 'data-urn', value: targetElement.getAttribute('data-chameleon-result-urn') };
            } else if (targetElement.getAttribute('data-test-id')) {
                identifier = { type: 'data-test-id', value: targetElement.getAttribute('data-test-id') };
            } else if (targetElement.id) {
                identifier = { type: 'id', value: targetElement.id };
            } else {
                // Use a combination of class and position
                const classes = targetElement.className || '';
                const parent = targetElement.parentElement;
                const siblings = parent ? Array.from(parent.children) : [];
                const position = siblings.indexOf(targetElement);
                identifier = { 
                    type: 'class-position', 
                    value: classes.split(' ')[0] || 'unknown',
                    position: position,
                    parent: parent ? (parent.className || '').split(' ')[0] : null
                };
            }
            
            return {
                found: true,
                total: foundElements.length,
                identifier: identifier,
                text: (targetElement.textContent || '').substring(0, 50)
            };
        }
    """, index)
    
    if not row_info or not row_info.get("found"):
        raise Exception(f"Could not find result row at index {index}. Total rows found: {row_info.get('total', 0) if row_info else 0}")
    
    # Now find the element using the identifier
    identifier = row_info["identifier"]
    
    if identifier["type"] == "data-urn":
        return page.locator(f'[data-chameleon-result-urn="{identifier["value"]}"]').first
    elif identifier["type"] == "data-test-id":
        return page.locator(f'[data-test-id="{identifier["value"]}"]').first
    elif identifier["type"] == "id":
        return page.locator(f'#{identifier["value"]}').first
    else:
        # Fallback: use selector with nth
        selectors = [
            '.reusable-search__result-container',
            '.entity-result',
            'li[data-chameleon-result-urn]',
            '.search-result'
        ]
        for selector in selectors:
            try:
                rows = page.locator(selector)
                count = await rows.count()
                if count > index:
                    return rows.nth(index)
            except:
                continue
        raise Exception(f"Could not locate row at index {index} after finding it")


async def navigate_back_to_results(page: Page):
    """
    Navigate back to search results after viewing a profile.
    Handles both navigation (back button) and modal (close button) cases.
    """
    current_url = page.url
    
    # Check if we're on a profile page (URL contains /in/)
    if '/in/' in current_url and '/search/' not in current_url:
        # Case A: Real navigation - use back button
        try:
            logger.info("Navigating back to search results using browser back")
            await page.go_back()
            await page.wait_for_load_state("domcontentloaded", timeout=30000)
            await page.wait_for_timeout(2000)  # Wait for results to re-render
            logger.info("Successfully navigated back to search results")
            return
        except Exception as e:
            logger.warning(f"Back navigation failed: {e}, trying alternative methods")
    
    # Case B: Modal or side panel - try to close it
    try:
        # Look for close button
        close_selectors = [
            'button[aria-label*="Close"]',
            'button[aria-label*="Dismiss"]',
            '.artdeco-modal__dismiss',
            '[data-test-id="close-button"]',
            'button:has-text("Close")',
            '.close-button'
        ]
        
        for selector in close_selectors:
            try:
                close_btn = page.locator(selector).first
                if await close_btn.is_visible(timeout=2000):
                    await close_btn.click()
                    await page.wait_for_timeout(1000)
                    logger.info("Closed modal/panel")
                    return
            except:
                continue
        
        # If no close button, try pressing Escape
        await page.keyboard.press("Escape")
        await page.wait_for_timeout(1000)
        logger.info("Pressed Escape to close modal")
    except Exception as e:
        logger.warning(f"Could not close modal: {e}")
    
    # Fallback: navigate to search results URL if we know it
    # This would require storing the search URL, but for now just log
    logger.warning("Could not navigate back - may need to re-run search")

