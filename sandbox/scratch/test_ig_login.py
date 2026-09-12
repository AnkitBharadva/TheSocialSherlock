import sys, asyncio
sys.stdout.reconfigure(encoding='utf-8')
from playwright.async_api import async_playwright
from app.nodes.crawler import create_stealth_context, apply_stealth_to_page
from app.scrapers.social.cookie_loader import get_instagram_playwright_cookies

async def test():
    async with async_playwright() as p:
        browser, context = await create_stealth_context(p)
        cookies = get_instagram_playwright_cookies()
        await context.add_cookies(cookies)
        page = await context.new_page()
        await apply_stealth_to_page(page)
        
        target_url = 'https://www.instagram.com/instagram/'
        print(f"Navigating to {target_url}...")
        await page.goto(target_url, wait_until='domcontentloaded', timeout=30000)
        await asyncio.sleep(3)
        
        # Check if Continue button is visible
        selectors = [
            'button:has-text("Continue")',
            '[role="button"]:has-text("Continue")',
            'button:has-text("Log In")',
            'button:has-text("Not now")',
            'button:has-text("Decline optional cookies")',
            '[aria-label="Close"]',
        ]
        for sel in selectors:
            try:
                btn = page.locator(sel).first
                if await btn.is_visible(timeout=1500):
                    print(f"Clicking: {sel}")
                    await btn.click()
                    await asyncio.sleep(2)
            except Exception as e:
                pass
        
        # If redirected to feed or home, navigate to target profile
        if '/instagram/' not in page.url:
            print(f"Current URL is {page.url}, navigating back to target profile {target_url}...")
            await page.goto(target_url, wait_until='domcontentloaded', timeout=30000)
            await asyncio.sleep(4)
        
        print("Final URL:", page.url)
        print("Final Title:", await page.title())
        
        header = await page.evaluate('''() => {
            const h = document.querySelector('header');
            return h ? h.innerText : 'No header';
        }''')
        print("Header text:\n", header[:400])
        
        # Posts count
        posts = await page.evaluate('''() => {
            const items = document.querySelectorAll('article a[href*="/p/"], main a[href*="/p/"]');
            return items.length;
        }''')
        print("Post links found on page:", posts)
        
        await browser.close()

if __name__ == "__main__":
    asyncio.run(test())
