import time
import pandas as pd
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager

def setup_driver():
    options = webdriver.ChromeOptions()
    # options.add_argument('--headless') # Keep visible for debugging/user trust
    options.add_argument('--start-maximized')
    options.add_argument('--disable-gpu')
    options.add_argument('--no-sandbox')
    options.add_argument('--disable-dev-shm-usage')
    
    # Add some user-agent to avoid detection
    options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36")
    
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
    return driver

def scrape_kalyan_silks():
    driver = setup_driver()
    base_url = "https://www.kalyansilks.com/collections/sarees"
    
    all_products = []
    page_number = 1
    
    try:
        while True:
            url = f"{base_url}?page={page_number}"
            print(f"Scraping page {page_number}: {url}")
            driver.get(url)
            
            # Wait for products to load
            try:
                WebDriverWait(driver, 10).until(
                    EC.presence_of_element_located((By.XPATH, "//div[contains(@class, 'card-wrapper')] | //li[contains(@class, 'grid__item')]"))
                )
            except:
                print("Timeout waiting for products or no more products found.")
                break
            
            # Find product cards
            # Shopify themes often use 'grid__item' for the list item and 'card-wrapper' inside
            product_cards = driver.find_elements(By.XPATH, "//div[contains(@class, 'card-wrapper')]")
            
            if not product_cards:
                product_cards = driver.find_elements(By.XPATH, "//li[contains(@class, 'grid__item')]")
            
            print(f"Found {len(product_cards)} products on page {page_number}")
            
            if len(product_cards) == 0:
                break
                
            for card in product_cards:
                try:
                    product_data = {}
                    
                    # Extract Name and Link
                    try:
                        # Try multiple common selectors for title
                        title_elem = card.find_element(By.XPATH, ".//h3[contains(@class, 'card__heading')]/a | .//a[contains(@class, 'full-unstyled-link')] | .//a[contains(@href, '/products/')]")
                        product_data['name'] = title_elem.text.strip()
                        product_data['link'] = title_elem.get_attribute('href')
                    except Exception as e:
                        # print(f"Error extracting title: {e}")
                        product_data['name'] = "N/A"
                        product_data['link'] = "N/A"
                        
                    # Extract Image
                    try:
                        # Try to find the main image
                        img_elem = card.find_element(By.XPATH, ".//div[contains(@class, 'media')]//img")
                        
                        # Get src or data-src or srcset
                        src = img_elem.get_attribute('src')
                        if not src:
                            src = img_elem.get_attribute('data-src')
                        
                        # Sometimes src is a small loader, check srcset
                        srcset = img_elem.get_attribute('srcset')
                        if srcset:
                            # Take the last URL in srcset (usually highest res)
                            src = srcset.split(',')[-1].strip().split(' ')[0]
                            
                        # Fix protocol relative URLs
                        if src and src.startswith('//'):
                            src = 'https:' + src
                            
                        product_data['image_url'] = src
                    except:
                        product_data['image_url'] = "N/A"
                    
                    # Only add if we found a valid link (basic validation)
                    if product_data['link'] != "N/A":
                        all_products.append(product_data)
                        
                except Exception as e:
                    print(f"Error processing a card: {e}")
                    continue
            
            # Check for Next button
            try:
                # Look for pagination 'next' button
                next_button = driver.find_elements(By.XPATH, "//a[contains(@class, 'pagination__item--next')] | //a[@aria-label='Next page'] | //link[@rel='next']")
                
                # Also check if we just reached the end by checking if the number of products is small? 
                # No, better to rely on the button.
                
                if not next_button:
                    print("No next button found. Ending scrape.")
                    break
                
                # If found, we just increment page_number and loop, 
                # but we should check if the button is disabled or hidden?
                # Usually if it's not there, it's the end.
                
            except:
                print("Error checking pagination. Ending scrape.")
                break
            
            page_number += 1
            time.sleep(2) # Be polite
            
    except Exception as e:
        print(f"An error occurred: {e}")
        
    finally:
        driver.quit()
        
        # Save to CSV
        if all_products:
            df = pd.DataFrame(all_products)
            df.to_csv('kalyan_silks_sarees.csv', index=False)
            print(f"Successfully scraped {len(all_products)} products. Saved to kalyan_silks_sarees.csv")
        else:
            print("No products scraped.")

if __name__ == "__main__":
    scrape_kalyan_silks()
