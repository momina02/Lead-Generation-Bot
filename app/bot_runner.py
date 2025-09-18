from langchain.vectorstores import Chroma
from langchain.embeddings import HuggingFaceEmbeddings
from fastapi import HTTPException
from selenium import webdriver
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.edge.service import Service as EdgeService
from selenium.webdriver.firefox.service import Service as FirefoxService
from selenium.webdriver.safari.service import Service as SafariService
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from webdriver_manager.chrome import ChromeDriverManager
from webdriver_manager.microsoft import EdgeChromiumDriverManager
from webdriver_manager.firefox import GeckoDriverManager
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import StaleElementReferenceException, TimeoutException, SessionNotCreatedException
from groq import Groq
import time
import logging
import os
import asyncio
from dotenv import load_dotenv
from datetime import datetime
import mysql.connector
from mysql.connector import Error
import logging

load_dotenv()

logging.basicConfig(
    filename='whatsapp_automator.log',
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

db_config = {
    'host': os.getenv('DB_HOST'),
    'user': os.getenv('DB_USER'),
    'password': os.getenv('DB_PASSWORD'),
    'database': os.getenv('DB_NAME')
}


# ✅ ADD THESE DEBUG PRINTS
print(f"🔧 DB_HOST: {os.getenv('DB_HOST')}")
print(f"🔧 DB_USER: {os.getenv('DB_USER')}")  
print(f"🔧 DB_NAME: {os.getenv('DB_NAME')}")
print(f"🔧 DB_PASSWORD: {'***SET***' if os.getenv('DB_PASSWORD') else '***NOT SET***'}")

drivers = {}
groq_client = None
active_chat_titles = {}
chat_last_messages = {} 
start_time = time.time()
bot_started = {}


def init_db():
    logging.debug("Entering init_db()")
    conn = None
    cursor = None
    try:
        conn = mysql.connector.connect(**db_config, charset='utf8mb4')  # ✅ ADD charset
        cursor = conn.cursor()
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INT AUTO_INCREMENT PRIMARY KEY,
                phone_number VARCHAR(255) NOT NULL,
                message_text TEXT,
                response_text TEXT,
                chat_status ENUM('Start', 'Ongoing', 'End') DEFAULT 'Start',
                decision ENUM('Hot', 'Warm', 'Cold') DEFAULT 'Cold',
                timestamp DATETIME NOT NULL
            )
        """)
        
        conn.commit()
        logging.info("Database initialized successfully")
    except Error as e:
        logging.error(f"Error initializing database: {e}")
        raise HTTPException(status_code=500, detail=f"Database initialization failed: {e}")
    finally:  # ✅ ADD THIS BLOCK
        if cursor:
            cursor.close()
        if conn:
            conn.close()
            

# def init_db():
#     logging.debug("Entering init_db()")
#     try:
#         conn = mysql.connector.connect(**db_config)
#         cursor = conn.cursor()
        
#         cursor.execute("""
#             CREATE TABLE IF NOT EXISTS messages (
#                 id INT AUTO_INCREMENT PRIMARY KEY,
#                 phone_number VARCHAR(255) NOT NULL,
#                 message_text TEXT,
#                 response_text TEXT,
#                 chat_status ENUM('Start', 'Ongoing', 'End') DEFAULT 'Start',
#                 decision ENUM('Hot', 'Warm', 'Cold') DEFAULT 'Cold',
#                 timestamp DATETIME NOT NULL
#             )
#         """)

        
#         # cursor.execute("""
#         #     CREATE TABLE IF NOT EXISTS messages (
#         #     id INT AUTO_INCREMENT PRIMARY KEY,
#         #     phone_number VARCHAR(255) NOT NULL,
#         #     message_text TEXT,
#         #     response_text TEXT,
#         #     chat_status ENUM('Start', 'Pending', 'Complete') DEFAULT 'Start',
#         #     decision ENUM('Hot', 'Warm', 'Cold') DEFAULT 'Cold',
#         #     timestamp DATETIME NOT NULL
#         # )
#         # """)
        
#         conn.commit()
#         logging.info("Database initialized successfully")
#         return conn, cursor
#     except Error as e:
#         logging.error(f"Error initializing database: {e}")
#         raise HTTPException(status_code=500, detail=f"Database initialization failed: {e}")
    
def save_message(phone_number, message_content, response_content, chat_status, decision='Cold'):  # ✅ CHANGED FROM 'Pending' TO 'Cold'
# def save_message(phone_number, message_content, response_content, chat_status, decision='Pending'):
    print(f"💾 SAVE_MESSAGE CALLED: phone={phone_number}, status={chat_status}, decision={decision}")
    logging.info(f"💾 SAVE_MESSAGE CALLED: phone={phone_number}, status={chat_status}, decision={decision}")
    
    conn = None
    cursor = None
    try:
        print(f"💾 DB CONFIG CHECK: host={db_config.get('host')}, user={db_config.get('user')}, db={db_config.get('database')}")
        
        conn = mysql.connector.connect(**db_config)
        print("💾 DATABASE CONNECTION SUCCESS")
        logging.info("💾 DATABASE CONNECTION SUCCESS")
        
        cursor = conn.cursor()
        
        cursor.execute(
            "INSERT INTO messages (phone_number, message_text, response_text, chat_status, decision, timestamp) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (phone_number, message_content, response_content, chat_status, decision, datetime.now())
        )
        conn.commit()
        
        print(f"✅ DATABASE INSERT SUCCESS - ID: {cursor.lastrowid}")
        logging.info(f"✅ DATABASE INSERT SUCCESS - ID: {cursor.lastrowid}")
        
    except Exception as e:
        print(f"❌ DATABASE ERROR: {e}")
        logging.error(f"❌ DATABASE ERROR: {e}")
        import traceback
        print(f"❌ FULL TRACEBACK: {traceback.format_exc()}")
        
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
        print("💾 DATABASE CONNECTION CLOSED")
    
    
# def save_message(phone_number, message_content, response_content, chat_status, decision='Pending'):
#     conn = None
#     cursor = None
#     try:
#         conn, cursor = init_db()
#         cursor.execute(
#             "INSERT INTO messages (phone_number, message_text, response_text, chat_status, decision, timestamp) "
#             "VALUES (%s, %s, %s, %s, %s, %s)",
#             (phone_number, message_content, response_content, chat_status, decision, datetime.now())
#         )
#         conn.commit()
#         logging.info(f"Saved message from {phone_number}: {message_content} | Response: {response_content} | Status: {chat_status}")
#     except Error as e:
#         logging.error(f"Error saving message to database: {e}")
#     finally:
#         if cursor:
#             cursor.close()
#         if conn:
#             conn.close()
#         logging.debug("Exiting save_message()")

def get_chat_context(phone_number):
    logging.debug(f"Entering get_chat_context() for {phone_number}")
    conn = None
    cursor = None
    try:
        conn = mysql.connector.connect(**db_config, charset='utf8mb4')  # ✅ ADD charset
        cursor = conn.cursor()
        cursor.execute(
            "SELECT message_text, timestamp FROM messages WHERE phone_number = %s "
            "ORDER BY timestamp DESC LIMIT 5",
            (phone_number,)
        )
        messages = cursor.fetchall()
        context = [{"role": "user", "content": msg[0], "timestamp": msg[1]} for msg in messages[::-1]]
        logging.debug(f"Retrieved context for {phone_number}: {len(context)} messages")
        return context
    except Error as e:
        logging.error(f"Error retrieving chat context: {e}")
        return []
    finally:  # ✅ ADD THIS BLOCK
        if cursor:
            cursor.close()
        if conn:
            conn.close()


# def get_chat_context(phone_number):
#     logging.debug(f"Entering get_chat_context() for {phone_number}")
#     try:
#         conn, cursor = init_db()
#         cursor.execute(
#             "SELECT message_text, timestamp FROM messages WHERE phone_number = %s "
#             "ORDER BY timestamp DESC LIMIT 5",
#             (phone_number,)
#         )
#         messages = cursor.fetchall()
#         context = [{"role": "user", "content": msg[0], "timestamp": msg[1]} for msg in messages[::-1]]  # Reverse to chronological order
#         logging.debug(f"Retrieved context for {phone_number}: {context}")
#         logging.debug(f"Exiting get_chat_context() with context: {context}")
#         return context
#     except Error as e:
#         logging.error(f"Error retrieving chat context: {e}")
#         return []
#     finally:
#         if cursor:
#             cursor.close()
#         if conn:
#             conn.close()

def has_seen_intro(phone_number):
    logging.debug(f"Entering has_seen_intro() for {phone_number}")
    conn = None
    cursor = None
    try:
        conn = mysql.connector.connect(**db_config, charset='utf8mb4')  # ✅ ADD charset
        cursor = conn.cursor()
        cursor.execute(
            "SELECT response_text FROM messages WHERE phone_number = %s AND response_text LIKE %s LIMIT 1",
            (phone_number, "%[INTRO]%")
        )
        result = cursor.fetchone()
        logging.debug(f"Intro check result for {phone_number}: {result is not None}")
        return result is not None
    except Error as e:
        logging.error(f"Error checking intro status for {phone_number}: {e}")
        return False
    finally:  # ✅ ADD THIS BLOCK
        if cursor:
            cursor.close()
        if conn:
            conn.close()

# def has_seen_intro(phone_number):
#     logging.debug(f"Entering has_seen_intro() for {phone_number}")
#     try:
#         conn, cursor = init_db()
#         cursor.execute(
#             "SELECT response_text FROM messages WHERE phone_number = %s AND response_text LIKE %s LIMIT 1",
#             (phone_number, "%[INTRO]%")
#         )
#         result = cursor.fetchone()
#         logging.debug(f"Exiting has_seen_intro() with result: {result}")
#         return result is not None
#     except Error as e:
#         logging.error(f"Error checking intro status for {phone_number}: {e}")
#         return False
#     finally:
#         if cursor:
#             cursor.close()
#         if conn:
#             conn.close()

def get_chat_title(chat, retries=2):
    logging.debug("Entering get_chat_title()")
    for _ in range(retries):
        try:
            return chat.find_element(By.CSS_SELECTOR, "span[title]").get_attribute("title")
        except StaleElementReferenceException:
            time.sleep(1)
    raise Exception("Failed to get chat title")

def parse_timestamp(timestamp_str):
    try:
        time_str = timestamp_str.split(']')[0].strip('[')
        logging.debug(f"Parsing timestamp: {time_str}")
        parsed_time = datetime.strptime(time_str, "%H:%M, %d/%m/%Y")
        logging.debug(f"Parsed time: {parsed_time}")
        return parsed_time
    except Exception as e:
        logging.error(f"Error parsing timestamp {timestamp_str}: {e}")
        return None

===================================================
# def classify_decision(message):
#     HOT_KEYWORDS = [
#         # Purchase intent
#         "buy", "purchase", "order", "book", "confirm", "payment", "deal", "ready to buy",
#         # Financial readiness  
#         "financing", "loan", "cash", "downpayment", "installment", "emi", "lease",
#         # Immediate action
#         "today", "now", "asap", "immediately", "this week", "urgent",
#         # Decision words
#         "decided", "final", "yes", "take it", "go ahead", "proceed"
#     ]
    
#     WARM_KEYWORDS = [
#         # Interest indicators
#         "interested", "details", "price", "specs", "test drive", "availability",
#         # Research phase
#         "compare", "options", "features", "colors", "models", "variants",
#         # Planning words
#         "thinking", "considering", "planning", "looking for", "want to know",
#         # Questions about process
#         "how much", "cost", "monthly", "booking", "delivery", "showroom",
#         # Engagement
#         "tell me more", "more info", "brochure", "catalogue"
#     ]
    
#     COLD_KEYWORDS = [
#         # Casual browsing
#         "just checking", "exploring", "not sure", "only asking", "window shopping",
#         # No immediate intent
#         "maybe later", "future", "someday", "not now", "just curious",
#         # General inquiry
#         "general info", "basic info", "just looking", "browsing"
#     ]

#     msg = message.lower()

#     if any(word in msg for word in HOT_KEYWORDS):
#         return "Hot"
#     elif any(word in msg for word in WARM_KEYWORDS):
#         return "Warm"
#     elif any(word in msg for word in COLD_KEYWORDS):
#         return "Cold"
#     return "Cold"
===================================================================



def classify_decision(message):
    HOT_KEYWORDS = ["buy", "purchase", "order", "book", "confirm", "payment", "deal", "ready to buy"]
    WARM_KEYWORDS = ["interested", "details", "price", "specs", "test drive", "availability"]
    COLD_KEYWORDS = ["just checking", "exploring", "not sure", "only asking", "window shopping"]

    msg = message.lower()

    if any(word in msg for word in HOT_KEYWORDS):
        return "Hot"
    elif any(word in msg for word in WARM_KEYWORDS):
        return "Warm"
    elif any(word in msg for word in COLD_KEYWORDS):
        return "Cold"
    return "Cold"  # ✅ CHANGED FROM 'Pending' TO 'Cold'

from langchain.vectorstores import Chroma
from langchain.embeddings import HuggingFaceEmbeddings

def get_chroma_qa_chain():
    embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")
    vectordb = Chroma(persist_directory="chroma_db", embedding_function=embeddings)
    retriever = vectordb.as_retriever(search_kwargs={"k": 3})
    return retriever

def get_groq_response(message, phone_number, system_prompt):
    logging.debug(f"Entering get_groq_response() for {phone_number}")
    try:
        context = get_chat_context(phone_number)
        is_new_chat = len(context) == 0
        already_seen_intro = has_seen_intro(phone_number)

        intro = ""
        if is_new_chat and not already_seen_intro:
            intro = (
                "\n\nWelcome to BYD World’s no.1 PHEV brand ! How can I help you ?"
            )

        retriever = get_chroma_qa_chain()
        docs = retriever.get_relevant_documents(message)
        kb_context = "\n\n".join([doc.page_content for doc in docs])

        # messages = [
        #     {"role": "system", "content": system_prompt + intro + "\nUse the retrieved knowledge base to answer."},
        #     {"role": "user", "content": f"Knowledge Base:\n{kb_context}\n\nUser Query:\n{message}"}
        # ]
        
        messages = [
            {
                "role": "system",
                "content": f"{system_prompt}{intro}\n\nContext to help answer:\n{kb_context}\n\nIf the user query is unclear, ask for clarification."
            },
            {"role": "user", "content": message}
        ]

        

        response = groq_client.chat.completions.create(
            model="llama3-8b-8192",
            messages=messages,
            max_tokens=250,
            temperature=0.7
        )

        reply = response.choices[0].message.content.strip()

        logging.debug(f"Groq reply: {reply}")
        
        # decision = 'Pending'
        # if "interested" in reply.lower() and "support@company.com" in reply:
        #     decision = 'Interested'
        # elif "not interested" in reply.lower():
        #     decision = 'Not Interested'

        if is_new_chat:
            decision = "Cold"
        else:
            decision = classify_decision(reply)


        # chat_status = 'Start' if is_new_chat else 'Pending'
        # if decision != 'Pending':
        #     chat_status = 'Complete'
        
        if is_new_chat:
            chat_status = 'Start'
        elif decision == 'Hot':
            chat_status = 'Complete'
        else:
            chat_status = 'Ongoing'

        logging.info(f"Decision for {phone_number}: {decision}, Status: {chat_status}")
        
        print("📦 I am about to save to DB")
        
        save_message(phone_number, message, reply, chat_status, decision)
        print("✅ I tried saving to DB")

        logging.debug("Exiting get_groq_response()")
        return reply, decision

    except Exception as e:
        import traceback
        logging.error(f"Groq API error: {e}")
        logging.error("Traceback:\n" + traceback.format_exc())
        return "Sorry, I'm having trouble responding right now. Can you repeat that?", 'Cold'

def send_reply(chat_title, reply, browser):
    logging.debug(f"Entering send_reply() for {chat_title} on {browser}")

    try:
        driver = drivers.get(browser)
        if not driver:
            raise HTTPException(status_code=500, detail=f"Driver for {browser} not initialized")
        input_box = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "div._ak1r div[contenteditable='true']"))
        )
        logging.debug(f"Found input box for {chat_title} in {browser}")
        input_box.clear()
        input_box.send_keys(reply)
        input_box.send_keys(Keys.ENTER)
        logging.info(f"Sent message to {chat_title} in {browser}: {reply}")
        return True
    except Exception as e:
        logging.error(f"Error sending reply in chat {chat_title} for {browser}: {e}")
        raise HTTPException(status_code=500, detail=f"Error sending reply: {e}")

def get_latest_message(chat_title, browser):
    logging.debug(f"Entering get_latest_message() for {chat_title} on {browser}")
    # sender = chat_title
    try:
        driver = drivers.get(browser)
        if not driver:
            raise HTTPException(status_code=500, detail=f"Driver for {browser} not initialized")
        driver.execute_script("document.querySelector('div._ak1r').scrollTop = document.querySelector('div._ak1r').scrollHeight")
        time.sleep(0.5)
        messages = WebDriverWait(driver, 10).until(
            EC.presence_of_all_elements_located((By.CSS_SELECTOR, "div.message-in"))
        )
        if not messages:
            logging.info(f"No messages found in chat {chat_title} for {browser}")
            return None, None, None, None, sender

        latest_message_elem = messages[-1]
        try:
            text_span = latest_message_elem.find_element(By.CSS_SELECTOR, "span.selectable-text.copyable-text")
            message_text = text_span.text.strip()
            if message_text:
                print(f"🔍 DETECTED MESSAGE: '{message_text}'")  # ✅ ADD THIS
                logging.info(f"🔍 DETECTED MESSAGE: '{message_text}'")  # ✅ ADD THIS
                timestamp = latest_message_elem.find_element(By.CSS_SELECTOR, "div[data-pre-plain-text]").get_attribute("data-pre-plain-text")
                logging.debug(f"Full timestamp string: {timestamp}")
                try:
                    data_id = latest_message_elem.find_element(By.XPATH, "./ancestor::div[@data-id]").get_attribute("data-id")
                    logging.debug(f"Data ID: {data_id}")
                    import re
                    match = re.search(r'(\d+)@c\.us', data_id)
                    sender = match.group(1) if match else chat_title
                    logging.debug(f"Extracted phone number: {sender}")
                except Exception as e:
                    logging.error(f"Error extracting phone number: {e}")
                    # sender = chat_title
                
                
                logging.info(f"Detected text message: {message_text} in chat {chat_title} for {browser}")
                
                print(f"🔍 EXTRACTED SENDER: '{sender}'")  # ✅ ADD THIS
                logging.info(f"🔍 EXTRACTED SENDER: '{sender}'")  # ✅ ADD THIS
    
                return message_text, timestamp, "text", message_text, sender
                
            else:
                timestamp = latest_message_elem.find_element(By.CSS_SELECTOR, "div[data-pre-plain-text]").get_attribute("data-pre-plain-text")
                if latest_message_elem.find_elements(By.CSS_SELECTOR, "img, video, audio"):
                    logging.info(f"Media message detected in chat {chat_title} for {browser}")
                    return None, timestamp, "media", f"Media message at {timestamp}", sender
                logging.info(f"Non-text message detected in chat {chat_title} for {browser}")
                return None, timestamp, "non_text", f"Non-text message at {timestamp}", sender

        except Exception as e:
            logging.error(f"Error parsing message in chat {chat_title} for {browser}: {e}")
            return None, None, None, None, sender
            # return None, None, None, None
    except Exception as e:
        logging.error(f"Error fetching messages in chat {chat_title} for {browser}: {e}")
        return None, None, None, None, sender

async def monitor_chats(system_prompt: str, browser: str):
    global active_chat_titles, chat_last_messages, drivers, groq_client
    driver = drivers.get(browser)
    if not driver:
        raise HTTPException(status_code=500, detail=f"Driver for {browser} not initialized")

    while True:
        try:
            try:
                driver.title
            except Exception as e:
                logging.error(f"WebDriver session invalid for {browser}: {e}, reinitializing")
                try:
                    if driver:
                        driver.quit()
                except:
                    pass
                if browser == "edge":
                    options = webdriver.EdgeOptions()
                    options.add_argument('--log-level=3')
                    driver = webdriver.Edge(service=EdgeService(EdgeChromiumDriverManager().install()), options=options)
                elif browser == "firefox":
                    options = webdriver.FirefoxOptions()
                    options.add_argument('--log-level=3')
                    driver = webdriver.Firefox(service=FirefoxService(GeckoDriverManager().install()), options=options)
                elif browser == "safari":
                    driver = webdriver.Safari(service=SafariService())
                else:
                    options = webdriver.ChromeOptions()
                    options.add_argument('--log-level=3')
                    driver = webdriver.Chrome(service=ChromeService(ChromeDriverManager().install()), options=options)
                driver.get("https://web.whatsapp.com")
                logging.info(f"Please scan WebDriver QR code for {browser}")
                WebDriverWait(driver, 120).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "div[role='listitem']"))
                )
                logging.info(f"Reinitialized WebDriver and logged in for {browser}")
                drivers[browser] = driver

            if not driver.current_url.startswith("https://web.whatsapp.com"):
                logging.error(f"WebDriver not on WhatsApp for {browser}, reinitializing")
                driver.get("https://web.whatsapp.com")
                logging.info(f"Please scan QR code to log in for {browser}")
                WebDriverWait(driver, 120).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "div[role='listitem']"))
                )

            chats = WebDriverWait(driver, 10).until(
                EC.presence_of_all_elements_located((By.CSS_SELECTOR, "div[role='listitem']"))
            )
            logging.debug(f"Found {len(chats)} chats for {browser}")
            chat_with_unread = None
            chat_title_with_unread = None
            unread_selector = 'span[aria-label*="unread message"], span.x1g9atge'

            for chat in chats:
                try:
                    chat_title = get_chat_title(chat)
                    if chat.find_elements(By.CSS_SELECTOR, unread_selector):
                        chat_with_unread = chat
                        chat_title_with_unread = chat_title
                        logging.info(f"Found unread messages in {chat_title} for {browser}")
                        break
                except Exception as e:
                    logging.error(f"Error checking chat for {browser}: {e}")
                    continue

            if chat_with_unread and chat_title_with_unread != active_chat_titles.get(browser):
                chat_with_unread.find_element(By.CSS_SELECTOR, "div[role='button']").click()
                WebDriverWait(driver, 10).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "div._ak1r div[contenteditable='true']"))
                )
                active_chat_titles[browser] = chat_title_with_unread
                logging.info(f"Switched to chat {chat_title_with_unread} for {browser}")

                latest_message, timestamp, message_type, message_id, sender = get_latest_message(chat_title_with_unread, browser)
                
                logging.debug(f"Latest message: {latest_message}, Type: {message_type}, ID: {message_id}")
                if latest_message:
                    
                    print(f"🤖 CALLING GROQ for message: '{latest_message}' from sender: '{sender}'")  # ✅ ADD THIS
                    logging.info(f"🤖 CALLING GROQ for message: '{latest_message}' from sender: '{sender}'")  # ✅ ADD THIS
                    
                    reply, decision = get_groq_response(latest_message, sender, system_prompt)
                    
                    print(f"🤖 GROQ REPLIED: '{reply}' with decision: '{decision}'")  # ✅ ADD THIS
                    logging.info(f"🤖 GROQ REPLIED: '{reply}' with decision: '{decision}'")  # ✅ ADD THIS
                    
                    # reply, decision = get_groq_response(latest_message, chat_title_with_unread, system_prompt)
                    logging.debug(f"Generated reply: {reply}")
                    send_reply(chat_title_with_unread, reply, browser)
                    chat_last_messages[chat_title_with_unread] = {
                        "message": latest_message,
                        "message_id": message_id,
                        "timestamp": timestamp or str(time.time())
                    }
                elif message_type in ["non_text", "media"]:
                    reply = "Sorry, I’m a text-based assistant. Please send your query in text"
                    logging.debug(f"Sending non-text reply: {reply}")
                    
                    save_message(sender, "Non-text message", reply, 'Ongoing', 'Cold')
                    
                    send_reply(chat_title_with_unread, reply, browser)
                    chat_last_messages[chat_title_with_unread] = {
                        "message": "Non-text message",
                        "message_id": message_id,
                        "timestamp": timestamp or str(time.time())
                    }
                else:
                    logging.debug(f"No valid message to process in {chat_title_with_unread} for {browser}")

            elif active_chat_titles.get(browser):
                chat_title = active_chat_titles[browser]
                latest_message, timestamp, message_type, message_id, sender = get_latest_message(chat_title, browser)
                logging.debug(f"Active chat latest message: {latest_message}, Type: {message_type}, ID: {message_id}")
                if latest_message and (
                    chat_title not in chat_last_messages or
                    message_id != chat_last_messages[chat_title]["message_id"]
                ):
                    reply, decision = get_groq_response(latest_message, sender, system_prompt)
                    # reply, decision = get_groq_response(latest_message, chat_title, system_prompt)
                    logging.debug(f"Generated reply for active chat: {reply}")
                    send_reply(chat_title, reply, browser)
                    chat_last_messages[chat_title] = {
                        "message": latest_message,
                        "message_id": message_id,
                        "timestamp": timestamp or str(time.time())
                    }
                elif message_type in ["non_text", "media"] and (
                    chat_title not in chat_last_messages or
                    message_id != chat_last_messages[chat_title]["message_id"]
                ):
                    reply = "Sorry, I’m a text-based assistant. Please send your query in text"
                    logging.debug(f"Sending non-text reply for active chat: {reply}")
                    save_message(sender, "Non-text message", reply, 'Pending', 'Pending')
                    # save_message(chat_title, "Non-text message", 'Pending', 'Pending')
                    send_reply(chat_title, reply, browser)
                    chat_last_messages[chat_title] = {
                        "message": "Non-text message",
                        "message_id": message_id,
                        "timestamp": timestamp or str(time.time())
                    }
                else:
                    logging.debug(f"No new messages in active chat {chat_title} for {browser}")

            else:
                logging.debug(f"No unread messages or active chat for {browser}")

            await asyncio.sleep(5)
        except Exception as e:
            logging.error(f"Background task error for {browser}: {e}")
            await asyncio.sleep(10)

async def start_bot(system_prompt: str, browser: str):
    global drivers, groq_client, bot_started
    
    if bot_started.get(browser):
        logging.info(f"{browser} bot already started. Skipping duplicate launch.")
        return
    bot_started[browser] = True
    
    max_retries = 3
    for attempt in range(max_retries):
        try:
            groq_api_key = os.getenv("GROQ_API_KEY")
            logging.debug(f"Loaded GROQ_API_KEY: {groq_api_key}")
            if not groq_api_key:
                logging.error("GROQ_API_KEY not set")
                raise HTTPException(status_code=500, detail="GROQ_API_KEY not set")
            if not groq_client:
                groq_client = Groq(api_key=groq_api_key)
                logging.info("Groq client initialized")

            init_db()

            if browser == "edge":
                options = webdriver.EdgeOptions()
                options.add_argument('--log-level=3')
                driver = webdriver.Edge(service=EdgeService(EdgeChromiumDriverManager().install()), options=options)
            elif browser == "firefox":
                options = webdriver.FirefoxOptions()
                options.add_argument('--log-level=3')
                driver = webdriver.Firefox(service=FirefoxService(GeckoDriverManager().install()), options=options)
            elif browser == "safari":
                driver = webdriver.Safari(service=SafariService())
            else:
                options = webdriver.ChromeOptions()
                options.add_argument('--log-level=3')
                driver = webdriver.Chrome(service=ChromeService(ChromeDriverManager().install()), options=options)
            driver.get("https://web.whatsapp.com")
            logging.info(f"Opened WhatsApp Web for {browser}. Scan QR code within 120 seconds")
            WebDriverWait(driver, 120).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "div[role='listitem']"))
            )
            WebDriverWait(driver, 15).until(
                EC.invisibility_of_element_located((By.CSS_SELECTOR, "canvas[aria-label='Scan this QR code to link a device!']"))
            )
            drivers[browser] = driver
            logging.info(f"Logged in successfully for {browser}")

            task = asyncio.create_task(monitor_chats(system_prompt, browser))
            logging.info(f"Started chat monitoring task for {browser}")
            return
        except TimeoutException as e:
            logging.error(f"Login attempt {attempt + 1} failed for {browser}: {e}")
            if attempt < max_retries - 1:
                logging.info(f"Retrying WebDriver initialization for {browser}")
                if drivers.get(browser):
                    drivers[browser].quit()
                time.sleep(5)
            else:
                raise HTTPException(status_code=500, detail=f"Failed to log in to WhatsApp for {browser}")
        except SessionNotCreatedException as e:
            logging.error(f"Driver version mismatch for {browser}: {e}")
            if attempt < max_retries - 1:
                logging.info(f"Retrying WebDriver initialization for {browser}")
                if drivers.get(browser):
                    drivers[browser].quit()
                time.sleep(5)
            else:
                raise HTTPException(status_code=500, detail=f"Driver version mismatch for {browser}: {e}")
        except Exception as e:
            logging.error(f"Startup error for {browser}: {e}")
            raise HTTPException(status_code=500, detail=f"Startup failed for {browser}: {e}")

