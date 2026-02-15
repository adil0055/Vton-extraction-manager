
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
import pandas as pd
import os
import shutil
import time
from werkzeug.utils import secure_filename
from PIL import Image

app = Flask(__name__)
CORS(app)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_ROOT = os.path.join(BASE_DIR, '..', 'ajio final')

@app.route('/api/products', methods=['GET'])
def get_products():
    all_products = []
    
    if not os.path.exists(DATA_ROOT):
        return jsonify([])

    # Walk through directory to find all catalogue.csv files
    for root, dirs, files in os.walk(DATA_ROOT):
        for file in files:
            if file == 'catalogue.csv':
                csv_path = os.path.join(root, file)
                try:
                    df = pd.read_csv(csv_path)
                    
                    # Robustly handle NaN/Inf values
                    df = df.where(pd.notnull(df), None)
                    
                    # Calculate relative path
                    rel_path = os.path.relpath(root, DATA_ROOT)

                    # Convert to list of dicts
                    products = df.to_dict(orient='records')
                    
                    # Add directory context to each product for saving back later
                    for p in products:
                        # Double check for NaN values in the dictionary just in case
                        for k, v in p.items():
                            if isinstance(v, float) and (v != v): # Check for NaN
                                p[k] = None
                                
                        p['_source_csv'] = csv_path
                        p['_rel_path'] = rel_path
                        
                    all_products.extend(products)
                except Exception as e:
                    print(f"Error reading {csv_path}: {e}")

    return jsonify(all_products)

@app.route('/api/images/<path:filepath>')
def get_image(filepath):
    # filepath will be like: Men/T-Shirts/garment/123456/image.jpg
    full_path = os.path.join(DATA_ROOT, filepath)
    
    if request.args.get('thumbnail') == 'true':
        directory = os.path.dirname(full_path)
        filename = os.path.basename(full_path)
        thumb_filename = f"thumb_{filename}"
        thumb_path = os.path.join(directory, thumb_filename)
        
        if not os.path.exists(thumb_path):
            if os.path.exists(full_path):
                try:
                    with Image.open(full_path) as img:
                        img.thumbnail((300, 300))
                        img.save(thumb_path)
                except Exception as e:
                    print(f"Error creating thumbnail for {filepath}: {e}")
                    # Fallback to original if thumbnail creation fails
                    return send_from_directory(DATA_ROOT, filepath)
            else:
                return "Image not found", 404
        
        # Serve the thumbnail
        return send_from_directory(directory, thumb_filename)

    return send_from_directory(DATA_ROOT, filepath)

@app.route('/api/save_catalogue', methods=['POST'])
def save_catalogue():
    data = request.json
    products = data.get('products', [])
    
    if not products:
        return jsonify({"success": True})

    # Group products by their source CSV to save back correctly
    products_by_file = {}
    
    for p in products:
        source = p.get('_source_csv')
        if source:
            if source not in products_by_file:
                products_by_file[source] = []
            
            # Remove internal fields before saving (any key starting with _)
            p_copy = {k: v for k, v in p.items() if not k.startswith('_')}
            products_by_file[source].append(p_copy)
    
    # Enforce strict column order matching the template
    ORDERED_COLUMNS = [
        'id', 'Name', 'Brand', 'MRP', 'Discount %', 'Category', 
        'Sub_Category', 'Gender', 'Color', 'Description', 
        'Material Care', 'sizes', 'Thumbnail Image Filename', 
        'Vton Ready Image Filename', 'Other images filename', 
        'size_chart'
    ]

    # Save each group
    try:
        for csv_path, rows in products_by_file.items():
            df = pd.DataFrame(rows)
            # Reorder columns, keeping only those in schema, adding missing if needed
            # (Though rows should have them)
            existing_cols = [c for c in ORDERED_COLUMNS if c in df.columns]
            
            # If there are extra columns in df that are NOT in schema (e.g. user added custom cols?), 
            # ideally we should keep them or drop them?
            # User request implies strict adherence to template.
            # But let's append extra columns at the end just in case to avoid data loss, 
            # OR strict mode? "csv schema order should be like this".
            # I will strictly enforce the order for the KNOWN columns at the start.
            
            remaining_cols = [c for c in df.columns if c not in ORDERED_COLUMNS]
            final_order = existing_cols + remaining_cols
            
            df = df[final_order]
            df.to_csv(csv_path, index=False)
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

import requests
import time

# ... (existing imports match top of file) ...


TEMP_DIR = os.path.join(DATA_ROOT, '_temp_extraction')
if not os.path.exists(TEMP_DIR):
    os.makedirs(TEMP_DIR)

@app.route('/api/temp/<path:filename>')
def get_temp_image(filename):
    return send_from_directory(TEMP_DIR, filename)

def map_category_to_inference(category):
    """Map product category to inference API category (upper/lower/dress)"""
    if not category:
        return 'dress'  # Default
    
    category_lower = category.lower().strip()
    
    # Exact category mapping based on actual folder names
    # UPPER - Tops/Upper Body
    upper_categories = {
        't-shirts', 'tshirts', 'shirts', 'tops', 
        'hoodies sweatshirts', 'sweatshirts',
        'kurtas'
    }
    
    # LOWER - Bottoms/Lower Body  
    lower_categories = {
        'jeans',  # Handles both "Jeans" and "jeans" (case-insensitive)
        'trousers'
    }
    
    # DRESS - Full Body/One Piece
    dress_categories = {
        'dresses', 
        'saree',
        'ethnic-tops'  # Moved from upper to dress
    }
    
    # Check exact match first
    if category_lower in upper_categories:
        return 'upper'
    
    if category_lower in lower_categories:
        return 'lower'
    
    if category_lower in dress_categories:
        return 'dress'
    
    # Fallback: check if category contains keywords
    if any(word in category_lower for word in ['shirt', 'top', 'kurta', 'hoodie', 'sweatshirt']):
        return 'upper'
    
    if any(word in category_lower for word in ['jean', 'trouser', 'pant']):
        return 'lower'
    
    if any(word in category_lower for word in ['dress', 'saree', 'gown']):
        return 'dress'
    
    # Default to dress for unknown categories
    return 'dress'

@app.route('/api/extract_image', methods=['POST'])
def extract_image():
    try:
        data = request.json
        product_id = data.get('product_id')
        filename = data.get('filename')
        category = data.get('category', '')  # Get product category
        
        if not product_id or not filename:
            return jsonify({"error": "Missing product_id or filename"}), 400

        # Map category to inference type
        inference_category = map_category_to_inference(category)
        print(f"Product category: '{category}' → Inference category: '{inference_category}'")

        # Find file logic
        file_path = None
        
        # 1. Check if it is a temp/cropped file
        if filename.startswith('crop_'):
            possible_temp = os.path.join(TEMP_DIR, filename)
            if os.path.exists(possible_temp):
                file_path = possible_temp

        # 2. If not found, search in Data Root
        if not file_path:
             for root, dirs, files in os.walk(DATA_ROOT):
                  if str(product_id) in root:
                     if filename in files:
                         file_path = os.path.join(root, filename)
                         break
        
        if not file_path:
            return jsonify({"error": "Image file not found"}), 404

        # Prepare for Inference
        INFER_URL = "http://82.141.118.37:19587/infer"
        
        # Save to TEMP folder first
        timestamp = int(time.time())
        output_filename = f"extracted_{product_id}_{timestamp}.png"
        output_path = os.path.join(TEMP_DIR, output_filename)

        with open(file_path, 'rb') as f:
            files = {'image': (filename, f, 'image/png')}
            payload = { 
                'category': inference_category,  # Add category
                'seed': 42, 
                'steps': 4, 
                'cfg': 1.0 
            }
            
            try:
                response = requests.post(INFER_URL, files=files, data=payload)
            except requests.exceptions.ConnectionError:
                return jsonify({"error": f"Inference API ({INFER_URL}) not reachable"}), 503

            if response.status_code == 200:
                with open(output_path, 'wb') as out_f:
                    out_f.write(response.content)
                
                return jsonify({
                    "success": True,
                    "original_filename": filename,
                    "extracted_filename": output_filename, # Temp filename
                    "is_temp": True,
                    "category_used": inference_category  # Return which category was used
                })
            else:
                return jsonify({"error": f"Inference failed: {response.text}"}), 500

    except Exception as e:
        print(f"Extraction error: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/approve_extraction', methods=['POST'])
def approve_extraction():
    try:
        data = request.json
        temp_filename = data.get('temp_filename')
        product_id = data.get('product_id')
        
        if not temp_filename or not product_id:
            return jsonify({"error": "Missing data"}), 400
            
        temp_path = os.path.join(TEMP_DIR, temp_filename)
        if not os.path.exists(temp_path):
             return jsonify({"error": "Temp file expired or not found"}), 404
             
        # Find product folder to move it to
        target_dir = None
        for root, dirs, files in os.walk(DATA_ROOT):
             if os.path.basename(root) == str(product_id):
                target_dir = root
                break
        
        if not target_dir:
            print(f"[Error] Could not find folder for product {product_id}")
            return jsonify({"error": f"Product folder for ID {product_id} not found"}), 404
            
        # Move file
        final_filename = temp_filename # Keep the unique name
        final_path = os.path.join(target_dir, final_filename)
        shutil.move(temp_path, final_path)
        
        # Update CSV immediately
        source_csv = data.get('source_csv')
        if source_csv and os.path.exists(source_csv):
            try:
                df = pd.read_csv(source_csv)
                # Ensure ID column is same type for matching
                df['id'] = df['id'].astype(str)
                mask = df['id'] == str(product_id)
                if mask.any():
                    df.loc[mask, 'Vton Ready Image Filename'] = final_filename
                    df.to_csv(source_csv, index=False)
                    print(f"Updated CSV: {source_csv}")
            except Exception as e:
                print(f"Failed to update CSV: {e}")
        
        return jsonify({"success": True, "final_filename": final_filename})

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/delete_product', methods=['POST'])
def delete_product():
    try:
        data = request.json
        product_id = str(data.get('product_id'))
        source_csv = data.get('source_csv')
        
        print(f"Deleting product {product_id} from {source_csv}")

        # 1. Update CSV
        if source_csv and os.path.exists(source_csv):
            df = pd.read_csv(source_csv)
            # Ensure ID column is string for comparison
            df['id'] = df['id'].astype(str)
            
            original_len = len(df)
            df = df[df['id'] != product_id]
            
            if len(df) < original_len:
                df.to_csv(source_csv, index=False)
                print(f"Removed row from CSV.")
            else:
                 print("Product ID not found in CSV.")
        
        # 2. Delete Folder
        # Path: We need to find the folder. We can assume it is in "dir(csv)/garment/{id}"
        # But let's fallback to searching if that fails.
        product_folder = None
        
        if source_csv:
            csv_dir = os.path.dirname(source_csv)
            possible_path = os.path.join(csv_dir, 'garment', product_id)
            if os.path.exists(possible_path):
                product_folder = possible_path
        
        # Backup search if not found
        if not product_folder:
             for root, dirs, files in os.walk(DATA_ROOT):
                 if os.path.basename(root) == product_id:
                     product_folder = root
                     break
        
        if product_folder and os.path.exists(product_folder):
            shutil.rmtree(product_folder)
            print(f"Deleted folder: {product_folder}")
            return jsonify({"success": True})
        else:
            print("Folder not found.")
            # Success even if folder missing, as likely already gone
            return jsonify({"success": True, "details": "Folder not found but CSV updated"})

    except Exception as e:
        print(f"Delete error: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/delete_file', methods=['POST'])
def delete_file():
    try:
        data = request.json
        product_id = str(data.get('product_id'))
        filename = data.get('filename')
        source_csv = data.get('source_csv')

        print(f"Deleting file {filename} for product {product_id}")

        # 1. Update CSV (Remove reference if it matches)
        if source_csv and os.path.exists(source_csv):
            df = pd.read_csv(source_csv)
            df['id'] = df['id'].astype(str)
            mask = df['id'] == product_id
            if mask.any():
                current_val = str(df.loc[mask, 'Vton Ready Image Filename'].values[0])
                if current_val == filename:
                    df.loc[mask, 'Vton Ready Image Filename'] = ''
                    df.to_csv(source_csv, index=False)
                    print(f"Removed reference from CSV")

        # 2. Delete File from Disk
        target_file = None
        
        csv_dir = os.path.dirname(source_csv) if source_csv else None
        if csv_dir:
            possible_path = os.path.join(csv_dir, 'garment', product_id, filename)
            if os.path.exists(possible_path):
                target_file = possible_path
        
        if not target_file:
             for root, dirs, files in os.walk(DATA_ROOT):
                 if os.path.basename(root) == product_id and filename in files:
                     target_file = os.path.join(root, filename)
                     break
        
        if target_file and os.path.exists(target_file):
            os.remove(target_file)
            print(f"Deleted file: {target_file}")
            
            # Also delete thumbnail if exists
            directory = os.path.dirname(target_file)
            filename = os.path.basename(target_file)
            thumb_path = os.path.join(directory, f"thumb_{filename}")
            if os.path.exists(thumb_path):
                os.remove(thumb_path)
                print(f"Deleted thumbnail: {thumb_path}")
            
            return jsonify({"success": True})
        else:
            return jsonify({"success": True, "message": "Reference removed, file not found on disk"})

    except Exception as e:
        print(f"Delete file error: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/upload_temp', methods=['POST'])
def upload_temp():
    try:
        if 'file' not in request.files:
            return jsonify({'error': 'No file part'}), 400
        file = request.files['file']
        if file.filename == '':
            return jsonify({'error': 'No selected file'}), 400

        # Create a unique filename for the crop
        timestamp = int(time.time())
        original_name = secure_filename(file.filename)
        new_filename = f"crop_{timestamp}_{original_name}"
        save_path = os.path.join(TEMP_DIR, new_filename)
        
        file.save(save_path)
        print(f"Uploaded temp file: {save_path}")
        
        return jsonify({'success': True, 'filename': new_filename})
    except Exception as e:
        print(f"Upload temp error: {e}")
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
