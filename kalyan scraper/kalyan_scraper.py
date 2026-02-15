
import os
import json
import requests
import pandas as pd
from urllib.parse import urlparse, parse_qs
from concurrent.futures import ThreadPoolExecutor, as_completed
import re
from html import unescape

# --- Configuration ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(BASE_DIR, '..', 'kalyan final')


def download_image(url, filepath, retries=3):
    """Download image with retry logic"""
    for attempt in range(retries):
        try:
            if url.startswith('//'):
                url = 'https:' + url
                
            response = requests.get(url, stream=True, timeout=10)
            if response.status_code == 200:
                with open(filepath, 'wb') as f:
                    for chunk in response.iter_content(1024):
                        f.write(chunk)
                return True
        except Exception as e:
            if attempt == retries - 1:  # Last attempt
                print(f"  ✗ Failed: {os.path.basename(filepath)} (after {retries} attempts)")
            else:
                continue  # Retry
    return False

def clean_description(html_text):
    """Clean HTML description - remove tags, decode entities, fix encoding"""
    if not html_text:
        return ''
    
    # Remove HTML tags
    text = re.sub(r'<[^>]+>', ' ', html_text)
    
    # Decode HTML entities (e.g., &nbsp;, &amp;)
    text = unescape(text)
    
    # Fix common encoding issues
    text = text.replace('â€™', "'")  # Right single quotation mark
    text = text.replace('â€œ', '"')  # Left double quotation mark
    text = text.replace('â€', '"')   # Right double quotation mark
    text = text.replace('Â°', '°')   # Degree symbol
    text = text.replace('Â', ' ')    # Non-breaking space
    
    # Remove extra whitespace
    text = re.sub(r'\s+', ' ', text)
    
    # Remove leading/trailing whitespace
    text = text.strip()
    
    return text

def fetch_collection_json(collection_url, page=1):
    """
    Shopify exposes collection data as JSON at /collections/{handle}/products.json
    """
    try:
        # Parse URL to get collection handle
        parsed = urlparse(collection_url)
        path_parts = parsed.path.strip('/').split('/')
        
        # Find 'collections' index
        if 'collections' in path_parts:
            idx = path_parts.index('collections')
            if idx + 1 < len(path_parts):
                handle = path_parts[idx + 1]
            else:
                print("Invalid collection URL format")
                return None
        else:
            print("Not a collection URL")
            return None
            
        # Build JSON API URL
        json_url = f"https://www.kalyansilks.com/collections/{handle}/products.json?page={page}&limit=250"
        
        print(f"Fetching: {json_url}")
        response = requests.get(json_url, timeout=15)
        
        if response.status_code == 200:
            return response.json()
        else:
            print(f"Failed to fetch JSON: {response.status_code}")
            return None
            
    except Exception as e:
        print(f"Error fetching collection JSON: {e}")
        return None

def main():
    print("--- Kalyan Scraper (JSON Mode) ---")
    category_url = input("Enter Category Link: ").strip()
    
    try:
        max_products = input("Enter Max Products to Scrape (or press Enter for all): ").strip()
        if max_products == "":
            max_products = 9999
        else:
            max_products = int(max_products)
    except ValueError:
        print("Invalid number input.")
        return

    category_name = input("Enter Category Name (e.g., Sarees, Kurtas): ").strip()
    if not category_name:
        category_name = "Ethnic Wear"
    
    gender = input("Enter Gender (Men/Women/Unisex): ").strip()
    if not gender:
        gender = "Women"

    print(f"\nWill scrape up to {max_products} products.")
    print(f"Target URL: {category_url}\n")
    
    all_products = []
    page = 1
    
    while len(all_products) < max_products:
        print(f"Fetching page {page}...")
        data = fetch_collection_json(category_url, page)
        
        if not data or 'products' not in data:
            print("No more products found.")
            break
            
        products = data['products']
        
        if not products:
            print("Empty page, ending.")
            break
            
        print(f"Found {len(products)} products on page {page}")
        
        for product in products:
            if len(all_products) >= max_products:
                break
                
            all_products.append(product)
        
        page += 1
    
    print(f"\nCollected {len(all_products)} products. Processing...")
    
    # Process each product
    brand = "Kalyan Silks"
    safe_brand = brand.replace('/', '_').strip()
    safe_gender = gender.replace('/', '_').strip()
    safe_category = category_name.replace('/', '_').strip()
    
    CATEGORY_ROOT = os.path.join(OUTPUT_DIR, safe_brand, safe_gender, safe_category)
    csv_path = os.path.join(CATEGORY_ROOT, 'catalogue.csv')
    
    for idx, product in enumerate(all_products):
        print(f"Processing {idx+1}/{len(all_products)}: {product.get('title', 'Unknown')}")
        
        try:
            # Extract data
            p_id = str(product.get('id', ''))
            if not p_id:
                continue
                
            name = product.get('title', 'Unknown')
            handle = product.get('handle', p_id)
            
            
            # Price (first variant)
            variants = product.get('variants', [])
            if variants:
                variant = variants[0]
                mrp = variant.get('price', '0')
                compare_price = variant.get('compare_at_price', '0')
                
                # Calculate discount if compare price exists
                try:
                    if compare_price and float(compare_price) > float(mrp):
                        discount = int(((float(compare_price) - float(mrp)) / float(compare_price)) * 100)
                    else:
                        discount = 0
                except:
                    discount = 0
            else:
                mrp = '0'
                discount = 0
            
            # Extract sizes from all variants
            sizes = []
            for variant in variants:
                size = variant.get('option1') or variant.get('title')
                if size and size not in sizes:
                    sizes.append(size)
            sizes_str = ';'.join(sizes) if sizes else 'Free Size'
            
            # Extract color from product title using common color words
            color_keywords = ['Red', 'Blue', 'Green', 'Yellow', 'Pink', 'Purple', 'Orange', 'Black', 
                            'White', 'Grey', 'Gray', 'Brown', 'Beige', 'Maroon', 'Navy', 'Teal',
                            'Olive', 'Cream', 'Gold', 'Silver', 'Multi', 'Multicolor', 'Printed']
            
            color = 'Unknown'
            name_lower = name.lower()
            for color_word in color_keywords:
                if color_word.lower() in name_lower:
                    color = color_word
                    break
            
            
            # Description - clean HTML properly
            raw_description = product.get('body_html', '')
            description = clean_description(raw_description)


            
            # Images
            images = product.get('images', [])
            image_urls = [img.get('src', '') for img in images if img.get('src')]
            
            # Create product folder using numeric ID (not handle)
            safe_id = str(p_id)
            PRODUCT_FOLDER = os.path.join(CATEGORY_ROOT, 'garment', safe_id)
            os.makedirs(PRODUCT_FOLDER, exist_ok=True)
            
            
            # Download images in parallel (much faster)
            print(f"  Downloading {len(image_urls)} images...")
            saved_filenames = []
            download_tasks = []
            
            with ThreadPoolExecutor(max_workers=5) as executor:
                for i, img_url in enumerate(image_urls):  # Download ALL images (removed [:8] limit)
                    ext = 'jpg'
                    if '.png' in img_url:
                        ext = 'png'
                    
                    suffix = "_thumb" if i == 0 else f"_{i}"
                    fname = f"{safe_id}{suffix}.{ext}"
                    save_path = os.path.join(PRODUCT_FOLDER, fname)
                    
                    if not os.path.exists(save_path):
                        future = executor.submit(download_image, img_url, save_path)
                        download_tasks.append((future, fname))
                    else:
                        saved_filenames.append(fname)
                
                # Wait for all downloads to complete
                for future, fname in download_tasks:
                    try:
                        if future.result(timeout=15):
                            saved_filenames.append(fname)
                            print(f"  ✓ {fname}")
                    except:
                        pass
            
            print(f"  Successfully downloaded {len(saved_filenames)}/{len(image_urls)} images")
            
            # Sort filenames to maintain order (thumb first, then numbered)
            saved_filenames.sort(key=lambda x: (0 if '_thumb' in x else int(x.split('_')[-1].split('.')[0]) if '_' in x else 999))
            
            
            thumbnail = saved_filenames[0] if saved_filenames else ""
            others = "; ".join(saved_filenames[1:])
            
            # Build row
            row = {
                'id': p_id,
                'Name': name,
                'Brand': brand,
                'MRP': mrp,
                'Discount %': discount,
                'Category': category_name,
                'Sub_Category': 'General',
                'Gender': gender,
                'Color': color,
                'Description': description[:500] if description else '',  # Limit length
                'Material Care': '',
                'sizes': sizes_str,
                'Thumbnail Image Filename': thumbnail,
                'Vton Ready Image Filename': '',
                'Other images filename': others,
                'size_chart': 'null'  # Literal string "null"
            }
            
            # Write to CSV
            header = ['id', 'Name', 'Brand', 'MRP', 'Discount %', 'Category', 
                      'Sub_Category', 'Gender', 'Color', 'Description', 
                      'Material Care', 'sizes', 'Thumbnail Image Filename', 
                      'Vton Ready Image Filename', 'Other images filename', 
                      'size_chart']
            
            file_exists = os.path.exists(csv_path)
            
            # Check for duplicates
            skip = False
            if file_exists:
                try:
                    existing = pd.read_csv(csv_path)
                    if str(p_id) in existing['id'].astype(str).values:
                        print(f"  Product {p_id} already exists, skipping.")
                        skip = True
                except:
                    pass
            
            if not skip:
                df = pd.DataFrame([row])
                df = df[header]
                df.to_csv(csv_path, mode='a', header=not file_exists, index=False)
                print(f"  Saved {safe_id}")
                
        except Exception as e:
            print(f"  Error processing product: {e}")
            continue
    
    print(f"\n✓ Scraping complete! Saved to: {csv_path}")

if __name__ == "__main__":
    main()
