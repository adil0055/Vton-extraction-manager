
# Ajio Scraper & Catalogue Manager

This tool allows you to scrape products from Ajio and manage their images (select VTON images) via a web interface.

## Prerequisites

1.  **Python**: Installed and added to PATH.
2.  **Node.js**: Installed (for the web app).
3.  **Chrome**: Installed (for Selenium).

## Setup

1.  Open a terminal in this folder (`c:\Users\OMEN\Desktop\ajio scraper`).
2.  Install Python dependencies:
    ```bash
    pip install -r scraper/requirements.txt
    ```
3.  Install Web App dependencies:
    ```bash
    cd selection-app
    npm install
    cd ..
    ```

## Usage

### Step 1: Scrape Data
Run the scraper to download products and images.
```bash
python scraper/ajio_scraper.py
```
*   Follow the prompts in the terminal.
*   Data will be saved to `catalogue.csv`.
*   Images will be saved to `images/`.

### Step 2: Run the Manager App
You need to run **two** separate terminals.

**Terminal 1 (Backend Server):**
```bash
python scraper/server.py
```
*   Helper API running on http://localhost:5000

**Terminal 2 (Frontend App):**
```bash
cd selection-app
npm run dev
```
*   Open the link shown (usually http://localhost:5173).

### Step 3: Manage
*   Open the Web App in your browser.
*   Select the "VTON" image for each product by clicking on it (Green border appears).
*   Click **Save Changes** at the top right to update `catalogue.csv`.
*   Click the Trash icon to delete products.
