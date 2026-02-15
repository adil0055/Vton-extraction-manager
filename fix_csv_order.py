import os
import pandas as pd

ROOT_DIR = "ajio final"
REQUIRED_COLUMNS = [
    "id", "Name", "Brand", "MRP", "Discount %", "Category", 
    "Sub_Category", "Gender", "Color", "Description", 
    "Material Care", "sizes", "Thumbnail Image Filename", 
    "Vton Ready Image Filename", "Other images filename", 
    "size_chart"
]

def fix_csv_files(root_folder):
    print(f"Scanning {root_folder}...")
    for root, dirs, files in os.walk(root_folder):
        for file in files:
            if file == "catalogue.csv":
                file_path = os.path.join(root, file)
                print(f"Fixing {file_path}...")
                
                try:
                    df = pd.read_csv(file_path)
                    
                    # 1. Add missing columns with empty values
                    for col in REQUIRED_COLUMNS:
                        if col not in df.columns:
                            df[col] = ""
                            print(f"  - Added missing column: {col}")
                    
                    # 2. Reorder columns (and drop extras if strict, but maybe keep extras at end?)
                    # User requested "apply the changes... take reference for the schema order"
                    # We will enforce the exact required columns first.
                    # Any extra columns will be appended at the end to avoid data loss.
                    
                    existing_cols = df.columns.tolist()
                    extra_cols = [c for c in existing_cols if c not in REQUIRED_COLUMNS]
                    
                    final_order = REQUIRED_COLUMNS + extra_cols
                    df = df[final_order]
                    
                    # Save back
                    df.to_csv(file_path, index=False)
                    print("  - Saved.")
                    
                except Exception as e:
                    print(f"  - Error processing {file_path}: {e}")

if __name__ == "__main__":
    if os.path.exists(ROOT_DIR):
        fix_csv_files(ROOT_DIR)
    else:
        print(f"Directory {ROOT_DIR} not found.")
