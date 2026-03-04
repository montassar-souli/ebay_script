import asyncio
import os
import json
import csv
from datetime import datetime
from pydoll.browser.chromium import Chrome
from pydoll.browser.options import ChromiumOptions

async def scrape_ebay_page(tab, category_url, category_name, page_num):
    """Scrape a single page of eBay listings"""
    ebay_url = f'{category_url}&_pgn={page_num}&rt=nc'
    
    products = []
    
    print(f"[Page {page_num}] Navigating to: {ebay_url}")
    await tab.go_to(ebay_url)
        
    # Wait longer for the page to load dynamically - increase wait time for later pages
    wait_time = 5 + (page_num // 5) * 2  # Add 2 seconds for every 5 pages
    print(f"[Page {page_num}] Waiting for page to fully load... ({wait_time}s)")
    await asyncio.sleep(wait_time)
    
    # Scroll down multiple times to trigger lazy loading of all products
    print(f"[Page {page_num}] Scrolling to load all products...")
    for i in range(8):  # Increased scroll count
        await tab.execute_script(f"window.scrollTo(0, {(i+1) * 1000});")
        await asyncio.sleep(1.5)  # Longer pause between scrolls
    
    # Scroll to bottom
    await tab.execute_script("window.scrollTo(0, document.body.scrollHeight);")
    await asyncio.sleep(5)  # Increased wait time
        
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
            'url': 'https://www.ebay.com/sch/i.html?_nkw=gaming+mouse+-parts+-broken&_sacat=23160&LH_Sold=1&LH_Complete=1'
        },
        '2': {
            'name': 'Gaming Keyboard',
            'url': 'https://www.ebay.com/sch/i.html?_nkw=gaming+keyboard+-parts+-broken&_sacat=33963&LH_Sold=1&LH_Complete=1'
        },
        '3': {
            'name': 'Gaming Headset',
            'url': 'https://www.ebay.com/sch/i.html?_nkw=gaming+headset+-parts+-broken&_sacat=80077&LH_Sold=1&LH_Complete=1'
        },
        '4': {
            'name': 'External Hard Drive/SSD',
            'url': 'https://www.ebay.com/sch/i.html?_nkw=external+hard+drive+SSD+-parts+-broken&_sacat=131553&LH_Sold=1&LH_Complete=1'
        },
        '5': {
            'name': 'All Categories',
            'url': 'all'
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
    
    # Get number of pages
    try:
        num_pages = int(input("How many pages do you want to scrape per category? (default: 100): ") or "100")
    except ValueError:
        num_pages = 100
    
    # Determine which categories to scrape
    if category_choice == '5':
        selected_categories = [categories[k] for k in ['1', '2', '3', '4']]
    else:
        selected_categories = [categories[category_choice]]
    
    # Calculate estimated time
    avg_time_per_page = 31  # seconds (includes wait time)
    total_pages = num_pages * len(selected_categories)
    estimated_time_seconds = total_pages * avg_time_per_page
    estimated_hours = estimated_time_seconds // 3600
    estimated_minutes = (estimated_time_seconds % 3600) // 60
    
    print(f"\n{'='*60}")
    print(f"Scraping Plan:")
    print(f"{'='*60}")
    print(f"Categories: {len(selected_categories)}")
    print(f"Pages per category: {num_pages}")
    print(f"Total pages: {total_pages}")
    print(f"Estimated time: {estimated_hours}h {estimated_minutes}m")
    print(f"{'='*60}\n")
    
    confirm = input("Continue? (y/n): ").strip().lower()
    if confirm != 'y':
        print("Scraping cancelled.")
        return
    
    
    # Create timestamped filename base
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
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
            
            # Create category-specific filename
            safe_name = category['name'].replace('/', '_').replace(' ', '_').lower()
            csv_filename = f"ebay_{safe_name}_{timestamp}.csv"
            json_filename = f"ebay_{safe_name}_{timestamp}.json"
            
            all_products = []
            
            # Scrape each page
            for page_num in range(1, num_pages + 1):
                print(f"\n{'='*60}")
                print(f"SCRAPING PAGE {page_num} of {num_pages}")
                print(f"{'='*60}\n")
                
                page_products = await scrape_ebay_page(tab, category['url'], category['name'], page_num)
                all_products.extend(page_products)
                
                print(f"\n[Page {page_num}] Collected {len(page_products)} products")
                print(f"[Progress] Total products so far: {len(all_products)}")
                
                # Save progress incrementally after each page
                if all_products:
                    # Write to CSV
                    fieldnames = ['title', 'price', 'condition', 'sold_date', 'shipping', 'rating', 'reviews_count', 'seller_feedback', 'url']
                    with open(csv_filename, 'w', newline='', encoding='utf-8') as csvfile:
                        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                        writer.writeheader()
                        for product in all_products:
                            writer.writerow(product)
                    
                    # Also save to JSON as backup
                    with open(json_filename, 'w', encoding='utf-8') as f:
                        json.dump(all_products, f, indent=2, ensure_ascii=False)
                    
                    print(f"[Checkpoint] Progress saved: {len(all_products)} products saved to {csv_filename}")
                
                # Wait between pages to avoid rate limiting - increase delay after page 4
                if page_num < num_pages:
                    delay = 5 if page_num >= 4 else 3  # Longer delay after page 4
                    print(f"\nWaiting {delay} seconds before next page...")
                    await asyncio.sleep(delay)
            
            print(f"\n{'='*60}")
            print(f"CATEGORY COMPLETE: {category['name']}")
            print(f"{'='*60}")
            if all_products:
                print(f"✓ Successfully scraped {len(all_products)} products from {num_pages} page(s)")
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