import os
import pandas as pd
import shutil

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_ROOT = os.path.join(BASE_DIR, '..', 'ajio final')

def safe_name(name):
    if not isinstance(name, str): return "Unknown"
    return name.replace('/', '_').strip()

def migrate():
    print(f"Scanning {DATA_ROOT}...")
    
    if not os.path.exists(DATA_ROOT):
        print("Data root not found.")
        return

    # 1. Identify valid source directories (Old Structure)
    # We look for catalogues that aren't compliant with the new structure.
    # New structure depth is likely > 3 (Brand/Gender/Category)
    # But checking if 'Brand' is not in path? 
    # Better: If we find a catalogue, check if it has multiple brands. If so, it needs splitting.
    # If it is inside a Brand folder, it should have only that brand.
    
    datasets_to_process = []
    
    for root, dirs, files in os.walk(DATA_ROOT):
        if 'catalogue.csv' in files and not root.endswith('.migrated'):
             datasets_to_process.append(os.path.join(root, 'catalogue.csv'))
    
    print(f"Found {len(datasets_to_process)} CSVs.")

    for csv_path in datasets_to_process:
        # Check if already migrated
        if not os.path.exists(csv_path): continue
        
        print(f"Analyzing {csv_path}...")
        try:
            df = pd.read_csv(csv_path)
            if df.empty: continue
        except Exception as e:
            print(f"Error reading {csv_path}: {e}")
            continue

        # Get the relative path components of this CSV's folder
        # e.g. "Unisex/Clothing"
        # If the path already has 3 levels ("Gap/Unisex/Clothing"), maybe we shouldn't migrate?
        # But for now, we assume everything found needs to be verified/migrated if it has mix of brands
        # OR force migration of everything to ensure structure.
        
        # Let's assume the user's current structure is Level 1 (Gender) / Level 2 (Category).
        # We want Level 1 (Brand) / Level 2 (Gender) / Level 3 (Category).
        
        # We define relevant path from the bottom up?
        # old_cat_dir = root
        old_cat_dir = os.path.dirname(csv_path)
        garment_root = os.path.join(old_cat_dir, 'garment')
        
        # Extract existing gender/category from path or Rows?
        # Using path is safer for preserving hierarchy.
        rel_path = os.path.relpath(old_cat_dir, DATA_ROOT)
        # e.g. "Unisex\Clothing"
        
        # If this folder is ALREADY a Brand folder, we might mess up?
        # User said "fix the current one".
        # Let's rely on the row 'Brand' column.
        
        migrated_count = 0
        
        for idx, row in df.iterrows():
            brand = row.get('Brand', 'Unknown')
            pid = str(row.get('id'))
            
            safe_brand = safe_name(brand)
            
            # Construct New Path: DATA_ROOT / Brand / {Existing Rel Path from old root?}
            # But if old root was "Unisex/Clothing", we want "Brand/Unisex/Clothing".
            # This works.
            
            # Check edge case: What if 'safe_brand' is already the first part of rel_path?
            # e.g. "Gap/Unisex/Clothing". safe_brand="Gap".
            # Then new path "Gap/Gap/Unisex/Clothing" -> WRONG.
            
            parts = rel_path.split(os.sep)
            if parts[0] == safe_brand:
                # Already correctly placed?
                continue
                
            new_brand_dir = os.path.join(DATA_ROOT, safe_brand, rel_path)
            new_garment_dir = os.path.join(new_brand_dir, 'garment')
            
            # Create Directories
            os.makedirs(new_garment_dir, exist_ok=True)
            
            # Move Product Folder
            old_product_path = os.path.join(garment_root, pid)
            new_product_path = os.path.join(new_garment_dir, pid)
            
            if os.path.exists(old_product_path):
                if not os.path.exists(new_product_path):
                    try:
                        shutil.move(old_product_path, new_garment_dir)
                        # print(f"Moved {pid} to {new_brand_dir}")
                    except Exception as e:
                        print(f"Failed to move {pid}: {e}")
                else:
                    # Target exists, maybe merge?
                    pass
            
            # Add to New CSV
            new_csv_path = os.path.join(new_brand_dir, 'catalogue.csv')
            write_header = not os.path.exists(new_csv_path)
            pd.DataFrame([row]).to_csv(new_csv_path, mode='a', header=write_header, index=False)
            migrated_count += 1
            
        print(f"Migrated {migrated_count} items from {csv_path}")
        
        # Rename processed CSV so it's ignored later (but keep local generic backups?)
        # Only rename if we actually migrated stuff to avoid destroying valid files
        if migrated_count > 0:
             os.rename(csv_path, csv_path + ".migrated")
             # Clean up empty garment folder if empty
             if os.path.exists(garment_root) and not os.listdir(garment_root):
                 os.rmdir(garment_root)

if __name__ == "__main__":
    migrate()
