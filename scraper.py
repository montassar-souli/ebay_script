import asyncio
import os
import json
import csv
from pydoll.browser.chromium import Chrome
from pydoll.browser.options import ChromiumOptions


FIELDNAMES = ['title', 'price', 'condition', 'sold_date', 'shipping', 'rating', 'reviews_count', 'seller', 'seller_feedback', 'url']


def load_existing_products(csv_filename, json_filename):
    """Load previously saved products so new runs update existing files."""
    if os.path.exists(json_filename):
        try:
            with open(json_filename, 'r', encoding='utf-8') as f:
                data = json.load(f)
            if isinstance(data, list):
                return data
        except (json.JSONDecodeError, OSError):
            pass

    if os.path.exists(csv_filename):
        try:
            with open(csv_filename, 'r', newline='', encoding='utf-8') as csvfile:
                return list(csv.DictReader(csvfile))
        except OSError:
            pass

    return []


def merge_products(existing_products, new_products):
    """Merge products while removing duplicates using URL, then title+price fallback."""
    merged = []
    seen_urls = set()
    seen_fallback = set()

    for product in existing_products + new_products:
        if not isinstance(product, dict):
            continue

        normalized = {field: product.get(field, 'N/A') for field in FIELDNAMES}

        url_key = (normalized.get('url') or '').strip().lower()
        title_key = (normalized.get('title') or '').strip().lower()
        price_key = (normalized.get('price') or '').strip().lower()
        fallback_key = (title_key, price_key)

        if url_key and url_key != 'n/a':
            if url_key in seen_urls:
                continue
            seen_urls.add(url_key)
        else:
            if fallback_key in seen_fallback:
                continue
            seen_fallback.add(fallback_key)

        merged.append(normalized)

    return merged

async def scrape_ebay_page(tab, category_url, category_name, page_num):
    """Scrape a single page of eBay listings"""
    # Replace the page number in the URL
    import re
    ebay_url = re.sub(r'_pgn=\d+', f'_pgn={page_num}', category_url)
    
    products = []
    
    print(f"[Page {page_num}] Navigating to: {ebay_url}")
    await tab.go_to(ebay_url)
        
    # Wait longer for the page to load dynamically - increase wait time for later pages
    wait_time = 8 + (page_num // 5) * 2  # Increased initial wait for 240 items
    print(f"[Page {page_num}] Waiting for page to fully load... ({wait_time}s)")
    await asyncio.sleep(wait_time)
    
    # Scroll down multiple times to trigger lazy loading of all 240 products
    print(f"[Page {page_num}] Scrolling to load all 240 products...")
    for i in range(15):  # Increased scroll count for 4x more items
        await tab.execute_script(f"window.scrollTo(0, {(i+1) * 1500});")
        await asyncio.sleep(1.5)  # Longer pause between scrolls
    
    # Scroll to bottom
    await tab.execute_script("window.scrollTo(0, document.body.scrollHeight);")
    await asyncio.sleep(8)  # Increased wait time for all items to load
        
    # Get page HTML content using JavaScript
    print(f"[Page {page_num}] Getting page HTML...")
    html_result = await tab.execute_script("document.documentElement.outerHTML;")
        
    # Extract the HTML value from the result
    page_html = ""
    if isinstance(html_result, dict):
        if 'result' in html_result and 'result' in html_result['result']:
            result_data = html_result['result']['result']
            if 'value' in result_data:
                page_html = result_data['value']
    
    if not page_html:
        print(f"[Page {page_num}] Could not get page HTML. Trying alternative method...")
        # Try to get just the body
        body_result = await tab.execute_script("document.body.innerHTML;")
        if isinstance(body_result, dict) and 'result' in body_result:
            result_data = body_result['result'].get('result', {})
            page_html = result_data.get('value', '')
    
    if not page_html:
        print(f"[Page {page_num}] Failed to extract HTML content")
        await tab.take_screenshot(path=f'debug_screenshot_page{page_num}.png')
        return []
    
    print(f"[Page {page_num}] HTML extracted successfully ({len(page_html)} characters)")
    
    # Parse HTML using simple string parsing or regex
    from html.parser import HTMLParser
    
    class EbayParser(HTMLParser):
        def __init__(self):
            super().__init__()
            self.products = []
            self.current_item = {}
            self.in_s_item = False
            self.in_title = False
            self.in_price = False
            self.in_shipping = False
            self.current_data = []
            
        def handle_starttag(self, tag, attrs):
            attrs_dict = dict(attrs)
            class_name = attrs_dict.get('class', '')
            
            if 's-item__wrapper' in class_name or 's-item s-item' in class_name:
                if self.current_item and self.current_item.get('title'):
                    self.products.append(self.current_item)
                self.current_item = {}
                self.in_s_item = True
                
            if self.in_s_item:
                if 's-item__title' in class_name:
                    self.in_title = True
                    self.current_data = []
                elif 's-item__price' in class_name:
                    self.in_price = True
                    self.current_data = []
                elif 's-item__shipping' in class_name:
                    self.in_shipping = True
                    self.current_data = []
                elif tag == 'a' and 's-item__link' in class_name:
                    self.current_item['url'] = attrs_dict.get('href', 'N/A')
                    
        def handle_data(self, data):
            data = data.strip()
            if data:
                if self.in_title:
                    self.current_data.append(data)
                elif self.in_price:
                    self.current_data.append(data)
                elif self.in_shipping:
                    self.current_data.append(data)
                    
        def handle_endtag(self, tag):
            if self.in_title:
                self.current_item['title'] = ' '.join(self.current_data)
                self.in_title = False
            elif self.in_price:
                self.current_item['price'] = ' '.join(self.current_data)
                self.in_price = False
            elif self.in_shipping:
                self.current_item['shipping'] = ' '.join(self.current_data)
                self.in_shipping = False
    
    parser = EbayParser()
    try:
        parser.feed(page_html)
        if parser.current_item and parser.current_item.get('title'):
            parser.products.append(parser.current_item)
            
        print(f"[Page {page_num}] Found {len(parser.products)} listings via HTML parsing")
        
        for idx, product in enumerate(parser.products, 1):
            if product.get('title') and 'Shop on eBay' not in product.get('title', ''):
                # Fill in missing fields
                product.setdefault('price', 'N/A')
                product.setdefault('shipping', 'N/A')
                product.setdefault('sold_date', 'N/A')
                product.setdefault('condition', 'N/A')
                product.setdefault('url', 'N/A')
                product.setdefault('rating', 'N/A')
                product.setdefault('reviews_count', 'N/A')
                product.setdefault('seller', 'N/A')
                product.setdefault('seller_feedback', 'N/A')
                
                products.append(product)
                
    except Exception as e:
        print(f"[Page {page_num}] Error parsing HTML: {e}")
        import traceback
        traceback.print_exc()
    
    # If no products found, try alternative using regex
    if not products:
        print(f"[Page {page_num}] Trying alternative regex-based extraction...")
        import re
        
        # Find all listing items
        items = []
        
        # Pattern 1: su-card-container
        list_pattern = r'<div class="su-card-container[^"]*">(.*?)</div>\s*</div>\s*</div>\s*</div>'
        items = re.findall(list_pattern, page_html, re.DOTALL)
        
        # Pattern 2: More flexible su-card-container
        if len(items) < 10:
            list_pattern = r'<div[^>]*class="[^"]*su-card-container[^"]*"[^>]*>((?:(?!</div>\s*</div>\s*</div>\s*</div>).)*)</div>\s*</div>\s*</div>\s*</div>'
            items = re.findall(list_pattern, page_html, re.DOTALL)
        
        # Pattern 3: Try li s-item pattern (older eBay structure)
        if len(items) < 10:
            list_pattern = r'<li[^>]*class="s-item[^"]*"[^>]*>(.*?)</li>'
            items = re.findall(list_pattern, page_html, re.DOTALL)
        
        print(f"[Page {page_num}] Found {len(items)} product listings")
        
        for idx, item_html in enumerate(items, 1):  # Process all items, no limit
            product = {}
            
            # Extract title - look for s-card__title with su-styled-text primary default
            title_patterns = [
                r'<span class="su-styled-text primary default">(.*?)</span>',
                r'role="heading"[^>]*>[\s\S]*?<span[^>]*>(.*?)</span>',
                r'class="s-card__title"[^>]*>[\s\S]*?<span[^>]*>(.*?)</span>'
            ]
            for pattern in title_patterns:
                title_match = re.search(pattern, item_html, re.DOTALL)
                if title_match:
                    title_text = re.sub(r'<[^>]+>', '', title_match.group(1)).strip()
                    # Remove "Opens in a new window or tab" text
                    title_text = re.sub(r'Opens in a new window or tab', '', title_text).strip()
                    if title_text and len(title_text) > 3:
                        product['title'] = title_text
                        break
            
            # Skip non-product items early
            if not product.get('title'):
                continue
                
            # Skip "Shop on eBay", "Sponsored", and other non-product entries
            if any(skip in product['title'] for skip in ['Shop on eBay', 'Sponsored', 'Shop now', 'Advertisement']):
                continue
            
            # Extract price - look for s-card__price with exact class
            price_patterns = [
                r'class="su-styled-text positive bold[^"]*s-card__price">([\$\d.,]+)</span>',
                r's-card__price">([\$\d.,]+)</span>',
                r'<span[^>]*class="[^"]*s-card__price[^"]*"[^>]*>([\$\d.,]+)</span>'
            ]
            for pattern in price_patterns:
                price_match = re.search(pattern, item_html)
                if price_match:
                    product['price'] = price_match.group(1).strip()
                    break
            
            # Extract URL - look for href in s-card__link or image-treatment
            url_patterns = [
                r'class="s-card__link[^"]*"[^>]*href="([^"]+)"',
                r'class="[^"]*image-treatment[^"]*"[^>]*href="([^"]+)"',
                r'href="(https://www\.ebay\.com/itm/\d+[^"]*)"'
            ]
            for pattern in url_patterns:
                url_match = re.search(pattern, item_html)
                if url_match:
                    url = url_match.group(1)
                    # Clean up the URL if needed
                    if 'ebay.com/itm/' in url:
                        product['url'] = url
                        break
            
            # Extract shipping info - look for delivery text
            shipping_patterns = [
                r'class="su-styled-text secondary large">(\+\$[\d.,]+\s*delivery)</span>',
                r'>(\+\$[\d.,]+\s*(?:shipping|delivery))<',
                r'class="su-styled-text secondary large">(\+[\$\d.,]+[^<]*(?:shipping|delivery)[^<]*)</span>'
            ]
            for pattern in shipping_patterns:
                shipping_match = re.search(pattern, item_html, re.IGNORECASE)
                if shipping_match:
                    product['shipping'] = shipping_match.group(1).strip()
                    break
            
            # Extract condition - look for s-card__subtitle
            condition_patterns = [
                r'class="s-card__subtitle"[^>]*>[\s\S]*?<span[^>]*class="su-styled-text secondary default">(.*?)</span>',
                r'<span class="su-styled-text secondary default">((?:New|Open Box|Pre-Owned|Used|Refurbished|Brand New)[^<]*)</span>'
            ]
            for pattern in condition_patterns:
                condition_match = re.search(pattern, item_html)
                if condition_match:
                    condition_text = re.sub(r'<[^>]+>', '', condition_match.group(1)).strip()
                    if condition_text and any(cond in condition_text for cond in ['New', 'Open', 'Pre-Owned', 'Used', 'Refurbished', 'Brand']):
                        product['condition'] = condition_text
                        break
            
            # Extract sold date - look for "Sold" text with positive style and aria-label
            sold_patterns = [
                r'class="su-styled-text positive default"[^>]*aria-label="Sold Item"[^>]*>(Sold\s+[^<]+)</span>',
                r'aria-label="Sold Item"[^>]*>(Sold\s+[^<]+)</span>',
                r'class="su-styled-text positive[^"]*"[^>]*>(Sold\s+[A-Za-z]+\s+\d+,\s+\d{4})</span>'
            ]
            for pattern in sold_patterns:
                sold_match = re.search(pattern, item_html)
                if sold_match:
                    product['sold_date'] = sold_match.group(1).strip()
                    break
            
            # Extract rating - look for "X out of 5 stars"
            rating_pattern = r'<span class="clipped">([\d.]+)\s+out of 5 stars\.</span>'
            rating_match = re.search(rating_pattern, item_html)
            if rating_match:
                product['rating'] = rating_match.group(1).strip()
            else:
                product['rating'] = 'N/A'
            
            # Extract number of reviews - look for "X product ratings"
            reviews_patterns = [
                r'<span aria-hidden="false">(?:<!--F#f_0-->)?([\d,]+)\s+product ratings',
                r'>([\d,]+)\s+product ratings<'
            ]
            for pattern in reviews_patterns:
                reviews_match = re.search(pattern, item_html)
                if reviews_match:
                    product['reviews_count'] = reviews_match.group(1).strip()
                    break
            else:
                product['reviews_count'] = 'N/A'

            # Extract seller name (e.g. "2014xcess") from seller + feedback row
            seller_patterns = [
                r'<div class="su-card-container__attributes__secondary">[\s\S]*?<div class="s-card__attribute-row">[\s\S]*?<span class="su-styled-text primary large">\s*([^<]+?)\s*</span>\s*<span class="su-styled-text primary large">\s*[\d.]+%\s+positive\s+\([^\)]+\)\s*</span>',
                r'<span class="su-styled-text primary large">\s*([^<]+?)\s*</span>\s*<span class="su-styled-text primary large">\s*[\d.]+%\s+positive\s+\([^\)]+\)\s*</span>',
                r'class="s-item__seller-info-text">\s*([^<]+?)\s*</span>'
            ]
            for pattern in seller_patterns:
                seller_match = re.search(pattern, item_html, re.DOTALL)
                if seller_match:
                    product['seller'] = seller_match.group(1).strip()
                    break
            else:
                product['seller'] = 'N/A'
            
            # Extract seller feedback - look for "X% positive (Y)" pattern
            seller_feedback_patterns = [
                r'<span class="su-styled-text primary large">([\d.]+%\s+positive\s+\(\d+\))</span>',
                r'class="su-styled-text primary large">[\s\S]*?([\d.]+%\s+positive\s+\([^\)]+\))',
                r'([\d.]+%\s+positive\s+\(\d+\))'
            ]
            for pattern in seller_feedback_patterns:
                feedback_match = re.search(pattern, item_html)
                if feedback_match:
                    product['seller_feedback'] = feedback_match.group(1).strip()
                    break
            else:
                product['seller_feedback'] = 'N/A'
            
            # Only add if we have a title
            if product.get('title'):
                product.setdefault('price', 'N/A')
                product.setdefault('shipping', 'N/A')
                product.setdefault('sold_date', 'N/A')
                product.setdefault('condition', 'N/A')
                product.setdefault('url', 'N/A')
                product.setdefault('rating', 'N/A')
                product.setdefault('reviews_count', 'N/A')
                product.setdefault('seller', 'N/A')
                product.setdefault('seller_feedback', 'N/A')
                
                products.append(product)
    
    return products

async def main():
    print("="*60)
    print("eBay Multi-Category Scraper")
    print("="*60)
    
    # Define categories
    categories = {
        '1': {
            'name': 'Gaming Mouse',
            'url': 'https://www.ebay.com/sch/i.html?_nkw=gaming+mouse&_sacat=3676&_from=R40&LH_Complete=1&LH_Sold=1&_ipg=240&_pgn=1&rt=nc',
            'default_pages': 47
        },
        '2': {
            'name': 'Gaming Keyboard',
            'url': 'https://www.ebay.com/sch/i.html?_nkw=gaming+keyboard&_sacat=3676&_from=R40&LH_Complete=1&LH_Sold=1&_ipg=240&_pgn=1&rt=nc',
            'default_pages': 31
        },
        '3': {
            'name': 'Gaming Headset',
            'url': 'https://www.ebay.com/sch/i.html?_nkw=gaming+headset&_sacat=9394&_from=R40&LH_Complete=1&LH_Sold=1&_ipg=240&_pgn=1&rt=nc',
            'default_pages': 2
        },
        '4': {
            'name': 'External Hard Drive',
            'url': 'https://www.ebay.com/sch/i.html?_nkw=external+hard+drive&_sacat=182085&_from=R40&LH_Complete=1&LH_Sold=1&_ipg=240&_pgn=1&rt=nc',
            'default_pages': 69
        },
        '5': {
            'name': 'All Categories',
            'url': 'all',
            'default_pages': 100
        }
    }
    
    # Display categories
    print("\nAvailable categories:")
    for key, cat in categories.items():
        print(f"  {key}. {cat['name']}")
    
    # Get category selection
    category_choice = input("\nSelect category (1-5): ").strip()
    if category_choice not in categories:
        print("Invalid choice. Defaulting to Gaming Mouse.")
        category_choice = '1'
    
    # Get the default page count for selected category
    if category_choice == '5':
        # For "All Categories", show combined defaults
        default_info = "Gaming Mouse: 47, Keyboard: 31, Headset: 2, Hard Drive: 69"
        # Sum of all individual defaults
        default_pages = sum(categories[k]['default_pages'] for k in ['1', '2', '3', '4'])  # Total: 149
    else:
        default_pages = categories[category_choice]['default_pages']
        default_info = str(default_pages)
    
    # Get starting page number
    try:
        start_page = int(input("Starting page number (default: 1): ") or "1")
    except ValueError:
        start_page = 1
    
    # Get number of pages
    use_individual_defaults = False
    if category_choice == '5':
        # Automatically use individual defaults for each category
        use_individual_defaults = True
        num_pages = None
        print(f"\nUsing individual defaults: {default_info}")
    else:
        try:
            num_pages = int(input(f"How many pages do you want to scrape per category? (default: {default_info}): ") or str(default_pages))
        except ValueError:
            num_pages = default_pages
    
    # Determine which categories to scrape
    if category_choice == '5':
        selected_categories = [categories[k] for k in ['1', '2', '3', '4']]
    else:
        selected_categories = [categories[category_choice]]
    
    # Calculate estimated time (longer per page due to 240 items)
    avg_time_per_page = 50  # seconds (includes wait time for 240 items)
    if use_individual_defaults:
        total_pages = sum(cat['default_pages'] for cat in selected_categories)
    else:
        total_pages = num_pages * len(selected_categories)
    estimated_time_seconds = total_pages * avg_time_per_page
    estimated_hours = estimated_time_seconds // 3600
    estimated_minutes = (estimated_time_seconds % 3600) // 60
    
    print(f"\n{'='*60}")
    print(f"Scraping Plan:")
    print(f"{'='*60}")
    print(f"Categories: {len(selected_categories)}")
    if use_individual_defaults:
        for cat in selected_categories:
            print(f"  - {cat['name']}: {cat['default_pages']} pages")
    else:
        print(f"Pages per category: {num_pages}")
    print(f"Starting page: {start_page}")
    print(f"Total pages: {total_pages}")
    print(f"Estimated time: {estimated_hours}h {estimated_minutes}m")
    print(f"{'='*60}\n")
    
    confirm = input("Continue? (y/n): ").strip().lower()
    if confirm != 'y':
        print("Scraping cancelled.")
        return
    

    # Initialize browser options with better anti-detection
    options = ChromiumOptions()
    options.add_argument('--headless=new')
    options.add_argument('--start-maximized')
    options.add_argument('--disable-notifications')
    options.add_argument('--disable-blink-features=AutomationControlled')
    options.add_argument('--disable-dev-shm-usage')
    options.add_argument('--no-sandbox')
    options.add_argument('--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
    
    async with Chrome(options=options) as browser:
        tab = await browser.start()
        
        # Process each category
        for cat_idx, category in enumerate(selected_categories, 1):
            print(f"\n{'='*60}")
            print(f"CATEGORY {cat_idx}/{len(selected_categories)}: {category['name']}")
            print(f"{'='*60}\n")
            
            # Determine pages for this category
            category_pages = category['default_pages'] if use_individual_defaults else num_pages
            
            # Use stable category-specific filenames so files are updated across runs
            safe_name = category['name'].replace('/', '_').replace(' ', '_').lower()
            csv_filename = f"ebay_{safe_name}.csv"
            json_filename = f"ebay_{safe_name}.json"

            all_products = load_existing_products(csv_filename, json_filename)
            if all_products:
                print(f"[Info] Found existing file data: {len(all_products)} products in {csv_filename}. New scrape will update this file.")
            
            # Scrape each page
            for page_num in range(start_page, start_page + category_pages):
                current_page_index = page_num - start_page + 1
                print(f"\n{'='*60}")
                print(f"SCRAPING PAGE {current_page_index} of {category_pages} (Page #{page_num})")
                print(f"{'='*60}\n")
                
                page_products = await scrape_ebay_page(tab, category['url'], category['name'], page_num)
                all_products.extend(page_products)
                
                print(f"\n[Page {page_num}] Collected {len(page_products)} products")
                all_products = merge_products(all_products, page_products)
                print(f"[Progress] Total unique products so far: {len(all_products)}")
                
                # Save progress incrementally after each page
                if all_products:
                    # Write to CSV
                    with open(csv_filename, 'w', newline='', encoding='utf-8') as csvfile:
                        writer = csv.DictWriter(csvfile, fieldnames=FIELDNAMES)
                        writer.writeheader()
                        for product in all_products:
                            writer.writerow(product)
                    
                    # Also save to JSON as backup
                    with open(json_filename, 'w', encoding='utf-8') as f:
                        json.dump(all_products, f, indent=2, ensure_ascii=False)
                    
                    print(f"[Checkpoint] Progress saved: {len(all_products)} products saved to {csv_filename}")
                
                # Wait between pages to avoid rate limiting - increase delay after page 4
                if page_num < start_page + category_pages - 1:
                    delay = 7 if page_num >= 4 else 5  # Longer delay for 240 items per page
                    print(f"\nWaiting {delay} seconds before next page...")
                    await asyncio.sleep(delay)
            
            print(f"\n{'='*60}")
            print(f"CATEGORY COMPLETE: {category['name']}")
            print(f"{'='*60}")
            if all_products:
                print(f"✓ Successfully scraped {len(all_products)} products from {category_pages} page(s)")
                print(f"✓ Data saved to CSV: {csv_filename}")
                print(f"✓ Data saved to JSON: {json_filename}")
            else:
                print(f"\n✗ No products were scraped for this category")
            
            # Wait before next category
            if cat_idx < len(selected_categories):
                print(f"\nWaiting 10 seconds before next category...")
                await asyncio.sleep(10)
    
    print(f"\n{'='*60}")
    print(f"ALL SCRAPING COMPLETE")
    print(f"{'='*60}")
    print(f"\n✓ All categories have been scraped successfully!")

if __name__ == "__main__":
    asyncio.run(main())