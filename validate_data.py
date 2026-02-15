
import os
import pandas as pd
from collections import defaultdict

def validate_ajio_final(root_dir):
    print(f"--- Starting Validation for: {root_dir} ---\n")
    
    total_products = 0
    missing_folders = []
    missing_images = []
    orphan_folders = []
    orphan_images = []
    csv_errors = []
    
    # Walk through Brand/Gender/Category structure
    for brand in os.listdir(root_dir):
        brand_path = os.path.join(root_dir, brand)
        if not os.path.isdir(brand_path): continue
        
        for gender in os.listdir(brand_path):
            gender_path = os.path.join(brand_path, gender)
            if not os.path.isdir(gender_path): continue
            
            for category in os.listdir(gender_path):
                category_path = os.path.join(gender_path, category)
                if not os.path.isdir(category_path): continue
                
                # Check for catalogue.csv
                csv_path = os.path.join(category_path, 'catalogue.csv')
                garment_path = os.path.join(category_path, 'garment')
                
                if not os.path.exists(csv_path):
                    csv_errors.append(f"MISSING CSV: {csv_path}")
                    continue
                    
                try:
                    df = pd.read_csv(csv_path)
                except Exception as e:
                    csv_errors.append(f"INVALID CSV: {csv_path} ({str(e)})")
                    continue
                
                # List actual product folders in garment/
                actual_folders = set()
                if os.path.exists(garment_path):
                    actual_folders = set(os.listdir(garment_path))
                else:
                    csv_errors.append(f"MISSING GARMENT FOLDER: {garment_path}")
                
                csv_product_ids = set()

                for _, row in df.iterrows():
                    total_products += 1
                    try:
                        p_id = str(row['id']) # Ensure ID is string
                    except:
                        # Handle header mismatch or empty ID
                        continue
                        
                    csv_product_ids.add(p_id)
                    
                    # 1. Check Product Folder Exists
                    product_folder = os.path.join(garment_path, p_id)
                    if p_id not in actual_folders:
                        missing_folders.append(f"Product {p_id} folder missing in {garment_path}")
                        continue # Cannot check images if folder missing
                    
                    # 2. Check Images
                    # Thumbnail
                    thumb = str(row.get('Thumbnail Image Filename', '')).strip()
                    if thumb and thumb != 'nan':
                        thumb_path = os.path.join(product_folder, thumb)
                        if not os.path.exists(thumb_path):
                            missing_images.append(f"Missing Thumbnail: {thumb} (ID: {p_id})")
                    
                    # Other Images
                    others = str(row.get('Other images filename', '')).strip()
                    if others and others != 'nan':
                        for img in others.split(';'):
                            img = img.strip()
                            if img:
                                img_path = os.path.join(product_folder, img)
                                if not os.path.exists(img_path):
                                    missing_images.append(f"Missing Other Image: {img} (ID: {p_id})")
                    
                    # 3. Check for Orphan Images in Product Folder (images exist but not in CSV)
                    # Get actual files in folder
                    try:
                        files_in_folder = set(os.listdir(product_folder))
                        expected_files = set()
                        if thumb and thumb != 'nan': expected_files.add(thumb)
                        if others and others != 'nan':
                            for img in others.split(';'):
                                if img.strip(): expected_files.add(img.strip())
                        
                        # Also allow VTON image if present
                        vton = str(row.get('Vton Ready Image Filename', '')).strip()
                        if vton and vton != 'nan': expected_files.add(vton)

                        # Find orphans
                        for f in files_in_folder:
                            if f not in expected_files and (f.endswith('.jpg') or f.endswith('.png') or f.endswith('.jpeg')):
                                orphan_images.append(f"Orphan Image in {p_id}: {f}")
                                
                    except OSError:
                        pass # Folder access error

                # 4. Check for Orphan Product Folders (folders exist but ID not in CSV)
                for folder in actual_folders:
                     # Check if it looks like a product ID (digits) to avoid confused system folders
                    if folder.isdigit() and folder not in csv_product_ids:
                         orphan_folders.append(f"Orphan Product Folder: {os.path.join(category, 'garment', folder)}")

    # --- Print Report ---
    print(f"\n--- VALIDATION REPORT ---\n")
    print(f"Total Products Scanned: {total_products}")
    
    if csv_errors:
        print(f"\n[!] CSV ERRORS ({len(csv_errors)}):")
        for err in csv_errors: print(f"  - {err}")
    else:
        print("\n[ok] CSV Files structure: OK")

    if missing_folders:
        print(f"\n[!] MISSING PRODUCT FOLDERS ({len(missing_folders)}):")
        for err in missing_folders: print(f"  - {err}")
    else:
        print("\n[ok] All CSV Product IDs have folders.")

    if missing_images:
        print(f"\n[!] MISSING IMAGE FILES ({len(missing_images)}):")
        for err in missing_images[:50]: print(f"  - {err}")
        if len(missing_images) > 50: print(f"  ... and {len(missing_images)-50} more.")
    else:
        print("\n[ok] All referenced images exist.")

    if orphan_folders:
        print(f"\n[?] ORPHAN FOLDERS (Exist on disk but not in CSV) ({len(orphan_folders)}):")
        for err in orphan_folders[:20]: print(f"  - {err}")
        if len(orphan_folders) > 20: print(f"  ... and {len(orphan_folders)-20} more.")

    if orphan_images:
        print(f"\n[?] ORPHAN IMAGES (Extra images in folders not linked in CSV) ({len(orphan_images)}):")
        # Just show count summary
        print(f"  Found {len(orphan_images)} unreferenced images across all folders.")
        # Uncomment to see details
        for err in orphan_images: print(f"  - {err}")
    
    print("\n--- End of Report ---")

import sys

if __name__ == "__main__":
    # Default to ajio final, but allow argument
    target_folder = 'ajio final'
    if len(sys.argv) > 1:
        target_folder = sys.argv[1]
        
    target_dir = os.path.join(os.getcwd(), target_folder)
    if os.path.exists(target_dir):
        validate_ajio_final(target_dir)
    else:
        print(f"Error: Directory not found: {target_dir}")
