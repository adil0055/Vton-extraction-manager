
import os
import time
import json
import csv
import requests
import pandas as pd
import undetected_chromedriver as uc
# Standard selenium imports for typing/exceptions if needed, but UC handles the driver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# --- Configuration ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if os.path.basename(BASE_DIR) == 'scraper':
    OUTPUT_DIR = os.path.join(BASE_DIR, '..')
else:
    OUTPUT_DIR = BASE_DIR

CATALOGUE_CSV = os.path.join(OUTPUT_DIR, 'catalogue.csv')
IMAGES_DIR = os.path.join(OUTPUT_DIR, 'images')

if not os.path.exists(IMAGES_DIR):
    os.makedirs(IMAGES_DIR)

def setup_driver():
    options = uc.ChromeOptions()
    # options.add_argument('--headless') 
    options.add_argument('--disable-gpu')
    options.add_argument('--no-sandbox')
    options.add_argument('--incognito')
    
    # Speed optimization: Don't wait for full page load (images/css/ads)
    options.page_load_strategy = 'eager'
    
    try:
        # Try to force version 144 to match browser if possible
        driver = uc.Chrome(options=options, version_main=144)
    except Exception as e:
        print(f"UC Driver Error with version_main=144: {e}. Trying auto.")
        try:
             driver = uc.Chrome(options=options)
        except Exception as e2:
            print(f"Critical Driver Error: {e2}")
            # Fallback to standard selenium?
            # It might fail bot check but clearer error.
            raise e2
            
    driver.maximize_window()
    return driver

def load_cookie_from_file():
    cookie_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cookie.txt')
    if os.path.exists(cookie_path):
        with open(cookie_path, 'r', encoding='utf-8') as f:
            return f.read().strip()
    return None

def add_cookies(driver, cookie_str, target_url=None):
    """
    Parses a cookie string and adds to driver.
    Navigates to target_url if provided, otherwise ajio.com.
    """
    if not cookie_str:
        return
        
    print("Setting cookies...")
    try:
        # Navigate to domain first (use target URL if provided to avoid extra redirect)
        initial_url = target_url if target_url else "https://www.ajio.com"
        driver.get(initial_url)
        time.sleep(1.5)
        
        cookies = []
        for pair in cookie_str.split(';'):
            if '=' in pair:
                name, value = pair.strip().split('=', 1)
                cookies.append({'name': name, 'value': value, 'domain': '.ajio.com', 'path': '/'})
        
        for cookie in cookies:
            try:
                driver.add_cookie(cookie)
            except:
                pass
                
        # Force refresh to apply cookies
        driver.refresh()
        time.sleep(1)
        print("Cookies added, page refreshed.")
    except Exception as e:
        import traceback
        traceback.print_exc()
        print(f"Error adding cookies: {e}")

def download_image(url, filepath):
    try:
        # Timeout added to avoid hanging
        response = requests.get(url, stream=True, timeout=10)
        if response.status_code == 200:
            with open(filepath, 'wb') as f:
                for chunk in response.iter_content(1024):
                    f.write(chunk)
            return True
    except Exception as e:
        print(f"Error downloading {url}: {e}")
    return False

def extract_from_next_data(driver):
    try:
        script_tag = driver.find_element(By.ID, "__NEXT_DATA__")
        if script_tag:
            data = json.loads(script_tag.get_attribute('innerHTML'))
            return data
    except Exception as e:
        # print(f"Error extracting __NEXT_DATA__: {e}")
        pass
    return None

def process_product(product_data, category, sub_category, gender, brand_filter=None):
    try:
        p_id = product_data.get('code')
        name = product_data.get('name')
        brand = product_data.get('brandName') or product_data.get('fnlColorVariantData', {}).get('brandName')
        
        price_info = product_data.get('price', {})
        if isinstance(price_info, dict):
             mrp = price_info.get('value', 0)
             discount = price_info.get('discountPercent', 0)
        else:
             mrp = 0
             discount = 0
        
        # Color
        color = product_data.get('fnlColorVariantData', {}).get('colorFamily')
        if not color:
            color = "Unknown"

        # Images
        images = product_data.get('images', [])
        image_urls = [img.get('url') for img in images]
        
        # Determine sizes
        variant_options = product_data.get('variantOptions', [])
        sizes = []
        for v in variant_options:
            sizes.append(v.get('scStandardSize', ''))
        sizes_str = "; ".join(filter(None, sizes))
        
        description = product_data.get('description', '') 
        material_care = ""

        return {
            'id': p_id,
            'Name': name,
            'Brand': brand,
            'MRP': mrp,
            'Discount %': discount,
            'Category': category,
            'Sub_Category': sub_category,
            'Gender': gender,
            'Color': color,
            'Description': description,
            'Material Care': material_care,
            'sizes': sizes_str,
            'image_urls': image_urls,
            'product_url': f"https://www.ajio.com{product_data.get('url')}"
        }

    except Exception as e:
        print(f"Error parsing product data: {e}")
        return None

def main():
    print("--- AJIO Scraper ---")
    category_url = input("Enter Category Link: ").strip()
    
    try:
        max_products = input("Enter Max Products to Scrape (or press Enter for all): ").strip()
        if max_products == "":
            max_products = 9999  # Effectively unlimited
        else:
            max_products = int(max_products)
    except ValueError:
        print("Invalid number input.")
        return

    # Ask for category name
    category_name = input("Enter Category Name (e.g., T-Shirts, Jeans, Dresses): ").strip()
    if not category_name:
        category_name = "Clothing"  # Default if user doesn't provide
    
    # Ask for gender
    gender = input("Enter Gender (Men/Women/Unisex): ").strip()
    if not gender:
        gender = "Unisex"  # Default if user doesn't provide

    print("\n--- Anti-Bot Configuration ---")
    print("If you are getting Access Denied, please provide your browser cookies.")
    print("To get this: Open Chrome DevTools > Network > Reload Page > Click main request > headers > Request Headers > Cookie")
    print("Checked cookie.txt...")
    
    file_cookie = load_cookie_from_file()
    if file_cookie:
        print("Found cookie in cookie.txt. Using it.")
        cookie_str = file_cookie
    else:
        print("Paste the entire VALUE of the Cookie header below (or press Enter to skip):")
        cookie_str = input("Cookie String: ").strip()

    driver = setup_driver()
    
    # Set cookies on homepage (fast and reliable)
    if cookie_str:
        add_cookies(driver, cookie_str)  # Uses homepage by default
    
    all_products_data = []

    # Prepare CSV file with headers if it doesn't exist
    headers = ['id', 'Name', 'Brand', 'MRP', 'Discount %', 'Category', 'Sub_Category', 'Gender', 'Color', 
               'Description', 'Material Care', 'sizes', 
               'Thumbnail Image Filename', 'Vton Ready Image Filename', 'Other images filename', 'size_chart']
    
    write_header = not os.path.exists(CATALOGUE_CSV)

    print(f"Will scrape up to {max_products} products.")
    
    # Navigate to category URL (no pagination - Ajio uses infinite scroll)
    print(f"Target URL: {category_url}")
    print("Navigating...")
    try:
        driver.get(category_url)
    except Exception as e:
        print(f"Navigation warning: {e}")
        
    print("Page loaded. Waiting for page to stabilize...")
    time.sleep(3)  # Wait for page to fully load
    
    # Infinite scroll to load products until max_products UNIQUE products reached
    print(f"Scrolling to load {max_products} unique products...")
    products_raw = []
    seen_ids = set()  # Track unique product IDs during scrolling
    scroll_attempts = 0
    max_scroll_attempts = 100  # Safety limit (increased since we need unique products)
    
    import re
    
    while len(seen_ids) < max_products and scroll_attempts < max_scroll_attempts:
        # Scroll down
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(1.5)  # Wait for lazy load
        
        # Try to extract products from DOM
        cards = driver.find_elements(By.CSS_SELECTOR, 'div.item, div.rilrtl-products-list__item, a.rilrtl-products-list__link')
        if not cards:
            cards = driver.find_elements(By.CSS_SELECTOR, 'div[role="gridcell"]')
        
        current_count = len(cards)
        
        # Count unique products so far
        temp_unique = set()
        for card in cards:
            try:
                link_elem = card if card.tag_name == 'a' else card.find_element(By.TAG_NAME, 'a')
                href = link_elem.get_attribute('href')
                code_match = re.search(r'/p/(\d+)', href)
                if code_match:
                    temp_unique.add(code_match.group(1))
            except:
                continue
        
        unique_count = len(temp_unique)
        
        if unique_count > len(seen_ids):
            print(f"Loaded {current_count} total products ({unique_count} unique)...")
            seen_ids = temp_unique
            scroll_attempts = 0  # Reset attempts if we found more unique products
        else:
            scroll_attempts += 1
            
        # Check if we have enough unique products
        if unique_count >= max_products:
            print(f"Reached target of {max_products} unique products!")
            break
            
        # Stop if no new products after several attempts
        if scroll_attempts >= 5:
            print(f"No more products loading. Found {unique_count} unique products.")
            break
    
    # Now extract product data from DOM (only unique products)
    print(f"Extracting product data...")
    
    cards = driver.find_elements(By.CSS_SELECTOR, 'div.item, div.rilrtl-products-list__item, a.rilrtl-products-list__link')
    if not cards:
        cards = driver.find_elements(By.CSS_SELECTOR, 'div[role="gridcell"]')
    
    print(f"Found {len(cards)} DOM elements.")
    
    seen_product_ids = set()
    for card in cards:
        # Stop if we have enough unique products
        if len(products_raw) >= max_products:
            break
            
        try:
            product_obj = {}
            
            # Extract ID from href if possible
            try:
                link_elem = card if card.tag_name == 'a' else card.find_element(By.TAG_NAME, 'a')
                href = link_elem.get_attribute('href')
                code_match = re.search(r'/p/(\d+)', href)
                if code_match:
                    product_id = code_match.group(1)
                    # Skip if we've already seen this product ID
                    if product_id in seen_product_ids:
                        continue
                    seen_product_ids.add(product_id)
                    product_obj['code'] = product_id
                else:
                    continue
                product_obj['url'] = href.replace("https://www.ajio.com", "")
            except:
                continue  # Skip if no link
                
            # Brand
            try:
                product_obj['brandName'] = card.find_element(By.CSS_SELECTOR, '.brand').text
            except:
                product_obj['brandName'] = "Unknown Brand"
                
            # Name
            try:
                product_obj['name'] = card.find_element(By.CSS_SELECTOR, '.nameCls, .name').text
            except:
                product_obj['name'] = "Unknown Name"
                
            # Price
            try:
                price_text = card.find_element(By.CSS_SELECTOR, '.price, .orginal-price').text
                price_val = re.sub(r'[^\d]', '', price_text)
                product_obj['price'] = {'value': price_val, 'discountPercent': 0}
                
                try:
                    disc_text = card.find_element(By.CSS_SELECTOR, '.discount').text
                    disc_val = re.sub(r'[^\d]', '', disc_text)
                    product_obj['price']['discountPercent'] = disc_val
                except:
                    pass
            except:
                product_obj['price'] = {'value': 0}
                
            # Images (DOM image usually just thumbnail)
            try:
                img_elem = card.find_element(By.TAG_NAME, 'img')
                src = img_elem.get_attribute('src')
                product_obj['images'] = [{'url': src}]
            except:
                product_obj['images'] = []
                
            products_raw.append(product_obj)
        except Exception as e:
            continue

    # Validate list
    if not products_raw:
        print("No products found. Exiting.")
        driver.quit()
        return
    
    # Deduplicate by product ID (Ajio shows color variants as separate items)
    seen_ids = set()
    unique_products = []
    for product in products_raw:
        product_id = product.get('code')
        if product_id and product_id not in seen_ids:
            seen_ids.add(product_id)
            unique_products.append(product)
    
    products_raw = unique_products
    print(f"After deduplication: {len(products_raw)} unique products.")
            
    print(f"Found {len(products_raw)} products. Starting detailed scraping...")

    # Process each product by visiting the PDP
    for p_index, p_raw in enumerate(products_raw):
        print(f"Scraping Product {p_index + 1}/{len(products_raw)}...")
        
        # 1. Basic Info from Grid
        p_id = p_raw.get('code')
        p_url = p_raw.get('url')
        if not p_url:
             continue
             
        full_p_url = f"https://www.ajio.com{p_url}"
        
        # Navigate to PDP for images
        try:
            driver.get(full_p_url)
            
            # Optimized Wait: Wait for image grid instead of hard sleep
            try:
                WebDriverWait(driver, 5).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, ".img-container, .rilrtl-slider-container, .image-grid-container"))
                )
            except:
                pass # Proceed to scrape what we can

            # --- PDP Image Extraction ---
            pdp_images = []
            
            # Method 1: JSON State Extraction (BEST - contains ALL images)
            try:
                print("Extracting images from JSON state...")
                
                # Execute JS to get the images array
                images_json = driver.execute_script(
                    "return window.__PRELOADED_STATE__.product.productDetails.images;"
                )
                
                if images_json:
                    # Filter for 'product' format which is 473x593H (high quality)
                    # Group by galleryIndex to get unique images
                    seen_indices = set()
                    
                    for img in images_json:
                        fmt = img.get('format', '')
                        gallery_idx = img.get('galleryIndex')
                        url = img.get('url', '')
                        
                        # We want 'product' format (473x593H)
                        if fmt == 'product' and gallery_idx not in seen_indices and url:
                            pdp_images.append(url)
                            seen_indices.add(gallery_idx)
                            print(f"Found image [{gallery_idx}]: {url}")
                    
                    if pdp_images:
                        print(f"Extracted {len(pdp_images)} High-Res images via JSON.")
                        
            except Exception as e:
                print(f"JSON Extraction failed: {e}")

            # Method 2: DOM Fallback (if JSON fails)
            if not pdp_images:
                try:
                    print("Falling back to DOM scraping...")
                    
                    # Helper to force high res
                    def force_high_res(url):
                        if not url: return None
                        import re
                        clean = url.split('?')[0]
                        if "-473Wx593H-" in clean:
                            return clean
                        if re.search(r'-\d+Wx\d+H-', clean):
                            return re.sub(r'-\d+Wx\d+H-', '-473Wx593H-', clean)
                        return clean
                    
                    # Click through carousel to load all images
                    for _ in range(5):
                        try:
                            next_btn = driver.find_element(By.CSS_SELECTOR, '.slick-next')
                            driver.execute_script("arguments[0].click();", next_btn)
                            time.sleep(0.3)
                        except:
                            break
                    
                    # Now extract from loaded images
                    selector = '#myCarousel .slick-slide:not(.slick-cloned) img.img-alignment'
                    elements = driver.find_elements(By.CSS_SELECTOR, selector)
                    seen_urls = set()
                    
                    for img in elements:
                        src = img.get_attribute('src') or img.get_attribute('data-src')
                        if src:
                            high_res = force_high_res(src)
                            if high_res and "data:image" not in high_res and high_res not in seen_urls:
                                pdp_images.append(high_res)
                                seen_urls.add(high_res)
                    
                    if pdp_images:
                        print(f"Extracted {len(pdp_images)} images via DOM.")

                except Exception as e:
                    print(f"DOM Extraction failed: {e}")

            # --- Consolidated JSON Extraction (Color, Sizes, Size Chart) ---
            available_sizes = ""
            product_color = ""
            size_chart_json = "{}"
            description = ""
            
            try:
                print("Extracting all product data from JSON...")
                
                # Single JS call to get all data at once
                product_data = driver.execute_script("""
                    var pd = window.__PRELOADED_STATE__.product.productDetails;
                    return {
                        variantOptions: pd.variantOptions || [],
                        fnlColorVariantData: pd.fnlColorVariantData || {},
                        description: pd.description || ''
                    };
                """)
                
                if product_data:
                    # 1. Extract Sizes from variantOptions
                    variants = product_data.get('variantOptions', [])
                    sizes_list = []
                    for variant in variants:
                        size = variant.get('scDisplaySize', '')
                        if size and size not in sizes_list:
                            sizes_list.append(size)
                    available_sizes = ";".join(sizes_list)
                    print(f"Extracted sizes: {available_sizes}")
                    
                    # 2. Extract Color from fnlColorVariantData
                    color_data = product_data.get('fnlColorVariantData', {})
                    product_color = color_data.get('color', '')
                    print(f"Extracted color: {product_color}")
                    
                    # 3. Extract Size Chart from fnlColorVariantData.sizeGuideDesktop
                    size_guide_str = color_data.get('sizeGuideDesktop', '')
                    if size_guide_str:
                        try:
                            # It's a JSON string, parse it
                            size_guide = json.loads(size_guide_str)
                            # Extract the sizechart array
                            sizechart = size_guide.get('sizechart', [])
                            if sizechart:
                                # Get brickBrandSizes and format nicely (only essential fields)
                                sizes_data = sizechart[0].get('brickBrandSizes', [])
                                formatted_chart = []
                                for size_info in sizes_data:
                                    # Start with Size and Brand Size
                                    row = {
                                        'Size': size_info.get('sizeName', ''),
                                        'Brand Size': size_info.get('brandSize', size_info.get('sizeName', ''))
                                    }
                                    
                                    # Add only measurement attributes (exclude format/universal fields)
                                    for attr in size_info.get('sizeChartAttributes', []):
                                        attr_name = attr.get('attributeName', '').replace('_attribute', '')
                                        attr_value = attr.get('attributeValue', '')
                                        
                                        # Skip format and universal size fields
                                        if attr_value and 'Format' not in attr_name and 'Universal' not in attr_name:
                                            row[attr_name] = attr_value
                                    
                                    formatted_chart.append(row)
                                
                                # Create clean JSON with proper formatting
                                size_chart_json = json.dumps(formatted_chart, ensure_ascii=False)
                                print(f"Extracted Size Chart with {len(formatted_chart)} sizes via JSON.")
                        except Exception as e:
                            print(f"Size chart parsing error: {e}")
                    
                    # 4. Extract Description
                    description = product_data.get('description', '')
                    
            except Exception as e:
                print(f"JSON extraction failed: {e}")
                # Fallback to DOM for sizes
                try:
                    size_btns = driver.find_elements(By.CSS_SELECTOR, '.size-container-content .size-btn')
                    sizes_list = [btn.text.strip() for btn in size_btns if btn.text.strip()]
                    available_sizes = ";".join(sizes_list)
                except:
                    pass

        except Exception as e:
            print(f"Failed to load PDP {full_p_url}: {e}")
            
            # Don't skip, just save what we have from grid
            pdp_images = [img.get('url') for img in p_raw.get('images', [])]
            size_chart_json = "{}"
            available_sizes = ""
            product_color = ""
            description = p_raw.get('description', '')

        # --- Data Construction ---
        # Merge Grid Data with PDP Data
        name = p_raw.get('name', 'Unknown')
        brand = p_raw.get('brandName', 'Unknown')
        
        # Price (Grid is usually reliable)
        price_info = p_raw.get('price', {})
        if isinstance(price_info, dict):
             mrp = price_info.get('value', 0)
             discount = price_info.get('discountPercent', 0)
        else:
             mrp = 0
             discount = 0
             
        # Folder Structure:
        # Gender / Category / garment / ProductID / images
        # Category CSV at Gender / Category / catalogue.csv
        
        # Clean names for paths
        safe_gender = gender.replace('/', '_').strip()
        safe_category = category_name.replace('/', '_').strip()
        safe_id = str(p_id)
        
        safe_brand = brand.replace('/', '_').strip()
        
        # Define Base Paths
        # Using 'ajio final' folder in the project root
        ROOT_OUTPUT = os.path.join(BASE_DIR, '..', 'ajio final')
        CATEGORY_ROOT = os.path.join(ROOT_OUTPUT, safe_brand, safe_gender, safe_category)
        GARMENT_FOLDER = os.path.join(CATEGORY_ROOT, 'garment')
        PRODUCT_FOLDER = os.path.join(GARMENT_FOLDER, safe_id)
        
        # Ensure folders exist
        os.makedirs(PRODUCT_FOLDER, exist_ok=True)
        
        # CSV Path
        csv_path = os.path.join(CATEGORY_ROOT, 'catalogue.csv')
        
        # Download Images
        saved_filenames = []
        for idx, url in enumerate(pdp_images):
            if idx > 10: break # Limit max images
            
            if idx == 0:
                fname = f"{safe_id}_thumb.jpg"
            else:
                fname = f"{safe_id}_{idx}.jpg"
            
            full_path = os.path.join(PRODUCT_FOLDER, fname)
            if not os.path.exists(full_path):
                download_image(url, full_path)
            
            saved_filenames.append(fname)
        
        thumbnail_file = saved_filenames[0] if saved_filenames else ""
        other_files = "; ".join(saved_filenames[1:])
        
        # Row Data
        row = {
            'id': p_id,
            'Name': name,
            'Brand': brand,
            'MRP': mrp,
            'Discount %': discount,
            'Category': category_name,
            'Sub_Category': "General",
            'Gender': gender,
            'Color': product_color if product_color else 'Unknown',
            'Description': description,
            'Material Care': "",
            'sizes': available_sizes,  # Extracted from variantOptions
            'Thumbnail Image Filename': thumbnail_file,
            'Vton Ready Image Filename': '', 
            'Other images filename': other_files,
            'size_chart': size_chart_json
        }
        
        # Write to CSV (check for duplicates first)
        write_header = not os.path.exists(csv_path)
        
        # Check if product already exists in CSV
        product_exists = False
        if os.path.exists(csv_path):
            try:
                existing_df = pd.read_csv(csv_path)
                if p_id in existing_df['id'].values:
                    product_exists = True
                    print(f"Product {safe_id} already exists in CSV. Skipping...")
            except:
                pass  # If CSV is empty or corrupted, proceed
        
        if not product_exists:
            # Enforce strict column order matching the template
            ordered_columns = [
                'id', 'Name', 'Brand', 'MRP', 'Discount %', 'Category', 
                'Sub_Category', 'Gender', 'Color', 'Description', 
                'Material Care', 'sizes', 'Thumbnail Image Filename', 
                'Vton Ready Image Filename', 'Other images filename', 
                'size_chart'
            ]
            
            # Ensure all keys exist in row (fill missing with empty strings)
            for col in ordered_columns:
                if col not in row:
                    row[col] = ""
            
            df = pd.DataFrame([row])
            df = df[ordered_columns] # Reorder columns
            
            df.to_csv(csv_path, mode='a', header=write_header, index=False)
            print(f"Saved {safe_id} to {csv_path}")

    driver.quit()
    print("Scraping Complete!")

if __name__ == "__main__":
    main()
