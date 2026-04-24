import pandas as pd
import time
import random
import logging
import os
import threading
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.common.exceptions import TimeoutException, WebDriverException
from urllib.parse import quote
from webdriver_manager.chrome import ChromeDriverManager

# ===== CONFIG =====
WAIT_TIMEOUT = 30
DEBUG = True

USER_HOME = os.path.expanduser('~')
WHATSAPP_PROFILE_DIR = os.path.join(USER_HOME, 'whatsapp_automation_profile')
os.makedirs(WHATSAPP_PROFILE_DIR, exist_ok=True)

import sys

if getattr(sys, 'frozen', False):
    application_path = os.path.dirname(sys.executable)
else:
    application_path = os.path.dirname(os.path.abspath(__file__))

log_file_path = os.path.join(application_path, "message_log.txt")

logging.basicConfig(
    filename=log_file_path,
    level=logging.DEBUG if DEBUG else logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

driver_pool = []
driver_locks = []

def debug_log(message):
    if DEBUG:
        # Remove unicode characters for Windows console compatibility
        safe_message = message.encode('ascii', 'ignore').decode('ascii')
        print(f"[DEBUG] {safe_message}")
        logging.debug(message)

def initialize_drivers(num_profiles):
    """Initialize Chrome drivers with optimized settings"""
    global driver_pool, driver_locks
    driver_pool = []
    driver_locks = []

    for i in range(num_profiles):
        profile_path = os.path.join(USER_HOME, f'whatsapp_automation_profile_{i}')
        os.makedirs(profile_path, exist_ok=True)

        options = Options()
        options.add_argument(f"--user-data-dir={profile_path}")
        options.add_argument("--profile-directory=Default")
        options.add_argument("--start-maximized")
        options.add_argument("--disable-notifications")
        options.add_argument("--disable-gpu")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-web-security")
        options.add_argument("--disable-site-isolation-trials")
        options.add_argument("--disable-popup-blocking")
        options.add_argument("--disable-extensions")
        options.add_argument("--disable-infobars")
        options.add_argument("--window-size=1920,1080")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option("useAutomationExtension", False)
        options.add_experimental_option("prefs", {
            "profile.default_content_setting_values.notifications": 2,
            "profile.default_content_settings.popups": 0,
            "download.prompt_for_download": False,
        })

        try:
            service = Service(ChromeDriverManager().install())
            driver = webdriver.Chrome(service=service, options=options)
            driver.get("https://web.whatsapp.com")
            driver_pool.append(driver)
            driver_locks.append(threading.Lock())
            debug_log(f"Profile {i} initialized and WhatsApp Web opened.")
        except Exception as e:
            debug_log(f"Failed to start Chrome for profile {i}: {str(e)}")

def get_driver_pool():
    return driver_pool

def close_drivers():
    for driver in driver_pool:
        try:
            driver.quit()
        except Exception as e:
            debug_log(f"Error closing a driver: {e}")

def find_element_with_retry(driver, selectors, timeout=10, clickable=False):
    """Try multiple selectors with retry logic"""
    condition = EC.element_to_be_clickable if clickable else EC.presence_of_element_located
    
    for selector in selectors:
        try:
            element = WebDriverWait(driver, timeout).until(
                condition((By.XPATH, selector))
            )
            if element:
                return element
        except:
            continue
    return None

def send_message_with_image(driver, number, message, name, image_path):
    """Send image with improved attachment button detection"""
    try:
        # Navigate to the contact
        url = f"https://web.whatsapp.com/send?phone={number}"
        driver.get(url)
        debug_log(f"Navigated to chat for {name}")
        
        # Wait for chat to load
        message_box_selectors = [
            "//div[@contenteditable='true'][@data-tab='10']",
            "//div[@contenteditable='true'][@role='textbox']",
            "//div[@title='Type a message']"
        ]
        
        message_box = find_element_with_retry(driver, message_box_selectors, timeout=20)
        
        if not message_box:
            debug_log("Chat did not load in time")
            return False
            
        debug_log("Chat loaded successfully")
        time.sleep(2)  # Allow chat to fully stabilize
        
        # IMPROVED: Find attachment button with comprehensive selectors
        attach_selectors = [
            # 2025 WhatsApp Web selectors
            "//div[@title='Attach']",
            "//button[@aria-label='Attach']",
            "//span[@data-icon='plus']",
            "//span[@data-icon='attach-menu-plus']",
            "//span[@data-icon='clip']",
            "//div[@role='button'][@title='Attach']",
            # Fallback: search by SVG paths
            "//*[name()='svg']/*[name()='path' and contains(@d, 'M9 7v8')]/ancestor::button",
            "//*[name()='svg']/*[name()='path' and contains(@d, 'M9 7v8')]/ancestor::div[@role='button']",
            # More generic approach
            "//div[contains(@aria-label, 'Attach')]",
            "//button[contains(@aria-label, 'Attach')]"
        ]
        
        attach_button = None
        debug_log("Searching for attachment button...")
        
        for idx, selector in enumerate(attach_selectors):
            try:
                elements = driver.find_elements(By.XPATH, selector)
                if elements:
                    debug_log(f"Selector {idx} found {len(elements)} elements")
                    for elem_idx, elem in enumerate(elements):
                        try:
                            is_displayed = elem.is_displayed()
                            is_enabled = elem.is_enabled()
                            debug_log(f"  Element {elem_idx}: displayed={is_displayed}, enabled={is_enabled}")
                            if is_displayed and is_enabled:
                                attach_button = elem
                                debug_log(f"SUCCESS: Found attachment button with selector {idx}")
                                debug_log(f"Selector was: {selector}")
                                break
                        except Exception as elem_err:
                            debug_log(f"  Element {elem_idx} check failed: {str(elem_err)[:50]}")
                            continue
                if attach_button:
                    break
            except Exception as e:
                debug_log(f"Selector {idx} failed completely: {str(e)[:50]}")
                continue
        
        # If still not found, try JavaScript approach
        if not attach_button:
            debug_log("Trying JavaScript search for attachment button...")
            try:
                attach_button = driver.execute_script("""
                    console.log('Starting JS search for attachment button...');
                    
                    // Search by title
                    let btn = document.querySelector('[title="Attach"]');
                    if (btn) {
                        console.log('Found by title');
                        return btn;
                    }
                    
                    // Search by aria-label
                    btn = document.querySelector('[aria-label*="Attach"]');
                    if (btn) {
                        console.log('Found by aria-label');
                        return btn;
                    }
                    
                    // Search for plus icon
                    let plusIcon = document.querySelector('[data-icon="plus"]');
                    if (plusIcon) {
                        console.log('Found plus icon');
                        let parent = plusIcon.closest('button') || plusIcon.closest('[role="button"]');
                        if (parent) return parent;
                    }
                    
                    // Search in footer area
                    let footer = document.querySelector('footer');
                    if (footer) {
                        console.log('Searching in footer...');
                        let buttons = footer.querySelectorAll('button, [role="button"]');
                        console.log('Found ' + buttons.length + ' buttons in footer');
                        
                        for (let i = 0; i < buttons.length; i++) {
                            let b = buttons[i];
                            let svg = b.querySelector('svg');
                            if (svg && b.offsetParent !== null) {
                                console.log('Button ' + i + ' has SVG and is visible');
                                // Return first button with SVG (usually attach)
                                if (i <= 1) {
                                    console.log('Returning button ' + i);
                                    return b;
                                }
                            }
                        }
                    }
                    
                    console.log('No button found');
                    return null;
                """)
                
                if attach_button:
                    debug_log("SUCCESS: Found attachment button via JavaScript")
                else:
                    debug_log("JavaScript search returned null")
            except Exception as e:
                debug_log(f"JavaScript search failed: {str(e)[:100]}")
        
        if not attach_button:
            debug_log("ERROR: Could not find attachment button with any method")
            # Take screenshot for debugging
            try:
                screenshot_path = f"debug_no_attach_{name}_{int(time.time())}.png"
                driver.save_screenshot(screenshot_path)
                debug_log(f"Screenshot saved: {screenshot_path}")
            except:
                pass
            return False
        
        # Click the attachment button
        clicked = False
        try:
            debug_log("Attempting to click attachment button...")
            driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", attach_button)
            time.sleep(0.5)
            driver.execute_script("arguments[0].click();", attach_button)
            debug_log("SUCCESS: Attachment menu opened via JS")
            clicked = True
        except Exception as e:
            debug_log(f"JS click failed: {str(e)[:100]}")
            # Try direct click
            try:
                attach_button.click()
                debug_log("SUCCESS: Attachment menu opened via direct click")
                clicked = True
            except Exception as e2:
                debug_log(f"Direct click also failed: {str(e2)[:100]}")
        
        if not clicked:
            debug_log("ERROR: Could not click attachment button with any method")
            debug_log("Trying keyboard shortcut as last resort...")
            
            # Try using keyboard shortcut Ctrl+Shift+A or click message box and use clip icon
            try:
                message_box.click()
                time.sleep(0.5)
                
                # Try keyboard shortcut
                from selenium.webdriver.common.action_chains import ActionChains
                actions = ActionChains(driver)
                actions.key_down(Keys.CONTROL).key_down(Keys.SHIFT).send_keys('a').key_up(Keys.SHIFT).key_up(Keys.CONTROL).perform()
                time.sleep(1.5)
                
                # Check if menu opened
                try:
                    menu_check = driver.find_element(By.XPATH, "//input[@type='file']")
                    if menu_check:
                        debug_log("SUCCESS: Attachment menu opened via keyboard shortcut")
                        clicked = True
                except:
                    debug_log("Keyboard shortcut did not work either")
            except Exception as kb_err:
                debug_log(f"Keyboard shortcut failed: {str(kb_err)[:100]}")
            
            if not clicked:
                try:
                    screenshot_path = f"debug_click_fail_{name}_{int(time.time())}.png"
                    driver.save_screenshot(screenshot_path)
                    debug_log(f"Screenshot saved: {screenshot_path}")
                except:
                    pass
                return False
        
        time.sleep(1.5)
        
        # Find file input with improved detection
        debug_log("Searching for file input...")
        file_input = None
        
        # Strategy 1: Look for image-specific input
        try:
            file_inputs = driver.find_elements(By.XPATH, "//input[@type='file']")
            debug_log(f"Found {len(file_inputs)} file inputs")
            
            for idx, inp in enumerate(file_inputs):
                try:
                    accept = inp.get_attribute('accept') or ''
                    debug_log(f"Input {idx}: accept='{accept}'")
                    if 'image' in accept.lower():
                        file_input = inp
                        debug_log(f"✓ Selected image input {idx}")
                        break
                except:
                    continue
        except Exception as e:
            debug_log(f"File input search error: {e}")
        
        # Strategy 2: Use first visible file input
        if not file_input:
            try:
                file_inputs = driver.find_elements(By.XPATH, "//input[@type='file']")
                if file_inputs:
                    file_input = file_inputs[0]
                    debug_log("Using first file input as fallback")
            except:
                pass
        
        if not file_input:
            debug_log("ERROR: Could not find file input")
            return False
        
        # Upload the file
        absolute_image_path = os.path.abspath(image_path)
        
        if not os.path.exists(absolute_image_path):
            debug_log(f"ERROR: Image file not found: {absolute_image_path}")
            return False
        
        debug_log(f"Uploading: {absolute_image_path}")
        file_input.send_keys(absolute_image_path)
        debug_log("✓ File uploaded to input")
        
        # Wait for preview to load
        time.sleep(2)
        
        preview_loaded = False
        preview_selectors = [
            "//div[@role='application']",
            "//div[contains(@class, 'media-viewer')]",
            "//div[@data-animate-media-viewer='true']"
        ]
        
        for selector in preview_selectors:
            try:
                if driver.find_element(By.XPATH, selector):
                    preview_loaded = True
                    debug_log("✓ Preview container loaded")
                    break
            except:
                continue
        
        if not preview_loaded:
            debug_log("Warning: Preview container not detected (continuing anyway)")
        
        time.sleep(1)
        
        # Add caption if provided
        if message and message.strip():
            debug_log("Adding caption...")
            caption_selectors = [
                "//div[@contenteditable='true'][@data-tab='13']",
                "//div[@contenteditable='true'][@role='textbox']",
                "//div[contains(@class, 'lexical-rich-text-input')][@contenteditable='true']",
                "//div[@aria-placeholder][@contenteditable='true']"
            ]
            
            caption_box = find_element_with_retry(driver, caption_selectors, timeout=8)
            
            if caption_box:
                try:
                    # Focus and inject text
                    driver.execute_script("""
                        arguments[0].focus();
                        arguments[0].textContent = arguments[1];
                        
                        // Trigger events
                        let inputEvent = new Event('input', { bubbles: true });
                        arguments[0].dispatchEvent(inputEvent);
                        
                        let changeEvent = new Event('change', { bubbles: true });
                        arguments[0].dispatchEvent(changeEvent);
                    """, caption_box, message)
                    
                    debug_log(f"✓ Caption added: {message[:50]}...")
                    time.sleep(0.8)
                except Exception as e:
                    debug_log(f"Caption injection error: {e}")
            else:
                debug_log("Caption box not found (continuing without caption)")
        
        # Find and click send button
        debug_log("Searching for send button...")
        send_button_selectors = [
            "//span[@data-icon='send']/..",
            "//button[@aria-label='Send']",
            "//span[@data-icon='send']/ancestor::button",
            "//div[@role='button'][@aria-label='Send']",
            "//*[name()='svg']/*[name()='path' and contains(@d, 'M1.101')]/ancestor::button"
        ]
        
        send_button = find_element_with_retry(driver, send_button_selectors, timeout=10, clickable=True)
        
        if not send_button:
            debug_log("ERROR: Could not find send button")
            try:
                screenshot_path = f"debug_no_send_{name}_{int(time.time())}.png"
                driver.save_screenshot(screenshot_path)
                debug_log(f"Screenshot saved: {screenshot_path}")
            except:
                pass
            return False
        
        # Click send button
        try:
            driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", send_button)
            time.sleep(0.3)
            driver.execute_script("arguments[0].click();", send_button)
            debug_log("✓ Send button clicked")
        except Exception as e:
            debug_log(f"Error clicking send: {e}")
            try:
                send_button.click()
                debug_log("✓ Send button clicked (fallback)")
            except:
                return False
        
        time.sleep(2)
        
        # Verify message sent
        try:
            # Look for outgoing message with image
            verification_selectors = [
                "//div[@data-id and contains(@data-id, 'true')]//img",
                "//div[contains(@class, 'message-out')]//img",
                "//span[@data-icon='msg-check']",
                "//span[@data-icon='msg-dblcheck']"
            ]
            
            for selector in verification_selectors:
                try:
                    if WebDriverWait(driver, 5).until(
                        EC.presence_of_element_located((By.XPATH, selector))
                    ):
                        debug_log(f"SUCCESS: Image successfully sent to {name}")
                        return True
                except:
                    continue
            
            debug_log(f"Send command executed (verification inconclusive)")
            return True
            
        except Exception as e:
            debug_log(f"Verification timeout: {e}")
            return True  # Assume success if send was clicked
                
    except Exception as e:
        debug_log(f"❌ FAILED to send image to {name} ({number}): {str(e)}")
        try:
            screenshot_path = f"error_{name}_{number}_{int(time.time())}.png"
            driver.save_screenshot(screenshot_path)
            debug_log(f"Error screenshot saved: {screenshot_path}")
        except:
            pass
        return False

def send_message_to_number(driver, number, message, name, image_path=None):
    """Send message with or without image"""
    
    # If image is provided, use the image sending function
    if image_path and os.path.exists(image_path):
        debug_log(f"Sending with image: {os.path.basename(image_path)}")
        return send_message_with_image(driver, number, message, name, image_path)
    
    # Text-only message
    try:
        encoded_message = quote(message)
        url = f"https://web.whatsapp.com/send?phone={number}&text={encoded_message}"
        driver.get(url)
        
        text_box_selectors = [
            "//div[@contenteditable='true'][@data-tab='10']",
            "//div[@contenteditable='true'][@role='textbox']",
            "//div[@title='Type a message']"
        ]
        
        text_box = find_element_with_retry(driver, text_box_selectors, timeout=WAIT_TIMEOUT)
        
        if not text_box:
            debug_log(f"Could not find message box for {name}")
            return False
        
        # Simplified human mimicry
        try:
            scroll_element = driver.find_element(By.TAG_NAME, 'body')
            scroll_count = random.randint(1, 2)
            
            for _ in range(scroll_count):
                scroll_element.send_keys(Keys.PAGE_DOWN)
                time.sleep(random.uniform(0.3, 0.5))
            
            time.sleep(random.uniform(0.8, 1.2))
            
            for _ in range(scroll_count):
                scroll_element.send_keys(Keys.PAGE_UP)
                time.sleep(random.uniform(0.3, 0.5))
        except Exception as e:
            debug_log(f"Scrolling simulation error: {e}")

        time.sleep(random.uniform(0.8, 1.5))

        # Send message
        actions = ActionChains(driver)
        actions.click(text_box).send_keys(Keys.ENTER).perform()
        
        time.sleep(random.uniform(1.5, 2.5))
        debug_log(f"Message sent to {name} ({number})")
        return True
        
    except Exception as e:
        debug_log(f"Failed to send message to {name} ({number}): {e}")
        return False

def process_contact(driver, lock, name, number, message_template, progress_callback, image_path=None):
    """Process single contact with thread safety"""
    with lock:
        message = message_template.format(name=name)
        success = send_message_to_number(driver, number, message, name, image_path)
        progress_callback(name, "success" if success else "failed")

def find_column(df, possible_names):
    """Find column by possible names"""
    for name in possible_names:
        if name in df.columns:
            return name
    return None

def send_messages_to_contacts(contacts_df, message_template, max_messages, 
                             progress_callback, stop_event, min_delay, 
                             max_delay, image_path=None):
    """Main function to send messages to all contacts"""
    threads = []
    message_count = 0

    # Normalize column names
    contacts_df.columns = [col.strip().lower() for col in contacts_df.columns]
    
    # Find name and number columns
    name_col = find_column(contacts_df, ['name', 'contact name', 'customer name'])
    number_col = find_column(contacts_df, ['number', 'phone', 'mobile', 'phone number', 'whatsapp number'])

    if not name_col or not number_col:
        error_msg = "Could not find required columns. Ensure your CSV has columns for name and phone number."
        debug_log(error_msg)
        progress_callback("Error", "critical_error")
        return

    # Clean data
    contacts_df = contacts_df.dropna(subset=[name_col, number_col], how='any')

    for index, row in contacts_df.iterrows():
        # Check stop event
        if stop_event.is_set():
            debug_log("Stop event detected. Halting message sending.")
            break

        # Check max messages
        if message_count >= max_messages:
            debug_log(f"Reached max messages limit of {max_messages}")
            break

        try:
            name = str(row[name_col]).strip()
            number_raw = str(row[number_col]).strip()

            # Validate data
            if not name or not number_raw or number_raw == 'nan':
                debug_log(f"Skipping row {index}: missing name or number.")
                continue

            # Clean number
            number = ''.join(c for c in number_raw if c.isdigit())
            
            if not number:
                debug_log(f"Skipping row {index}: invalid number after cleaning.")
                continue

            # Add country code if missing
            if not number.startswith("91"):
                number = "91" + number
                
        except Exception as e:
            debug_log(f"Skipping row {index}: {e}")
            progress_callback(f"Row {index}", "failed")
            continue

        # Assign driver from pool
        driver_index = message_count % len(driver_pool)
        assigned_driver = driver_pool[driver_index]
        assigned_lock = driver_locks[driver_index]
        
        # Create thread for this contact
        t = threading.Thread(
            target=process_contact, 
            args=(assigned_driver, assigned_lock, name, number, 
                  message_template, progress_callback, image_path),
            daemon=True
        )
        t.start()
        threads.append(t)

        message_count += 1
        
        # Random delay between messages
        delay = random.uniform(min_delay, max_delay)
        debug_log(f"Waiting {delay:.2f}s before next message...")
        time.sleep(delay)

    # Wait for all threads to complete
    for t in threads:
        t.join()

    debug_log("All message sending threads completed.")