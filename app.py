import streamlit as st
from google import genai
import datetime
from streamlit_gsheets import GSheetsConnection
import pandas as pd
import requests  # NEW: For talking to Google Sheets API
import re        # NEW: For finding Device IDs in text

# ---------------------------------------------------------
# 1. PAGE CONFIG & AI SETUP
# ---------------------------------------------------------

LOGO_URL = "https://raw.githubusercontent.com/AungMoeKhine/smart_water_pump-control/main/logo.png"
REGISTRY_URL = st.secrets.get("REGISTRY_URL", "")
MODEL_NAME = st.secrets.get("GEMINI_MODEL", "gemini-2.5-flash")
DEVICE_ID_PATTERN = re.compile(r"\b(?=[A-Z0-9_-]*[A-Z])(?=[A-Z0-9_-]*\d)[A-Z0-9_-]{8,12}\b")
MAX_PROMPT_CHARS = 1200
MAX_LOG_CHARS = 2000

st.set_page_config(
    page_title="AMK AI Support",
    page_icon="💧",
    initial_sidebar_state="expanded"  # Keeps sidebar visible
)

api_key = st.secrets.get("GEMINI_API_KEY", "")
if not api_key:
    st.error("GEMINI_API_KEY is missing from Streamlit secrets.")
    st.stop()

client = genai.Client(api_key=api_key)

# ---------------------------------------------------------
# 2. BILINGUAL UI & LANGUAGE LOGIC
# ---------------------------------------------------------
ui = {
    "English": {
        "title": "💧 AMK Smart Pump Support AI",
        "caption": "Official Technical & Sales Support",
        "sidebar_head": "💧 AMK AI Support",
        "clear_btn": "🗑️ Clear Chat History",
        "contact": "Contact",
        "instr": "Ask about pricing, features, or error codes.",
        "placeholder": "Type your query or request...",
        "expired": "🛑 License Expired",
        "busy": "⚠️ System busy."
    },
    "Myanmar": {
        "title": "💧 AMK စမတ်ပန့် အကူအညီပေးရေး AI",
        "caption": "နည်းပညာနှင့် အရောင်းဆိုင်ရာ အကူအညီ",
        "sidebar_head": "💧 AMK AI အကူအညီ",
        "clear_btn": "🗑️ ပြောဆိုမှုမှတ်တမ်းဖျက်ရန်",
        "contact": "ဆက်သွယ်ရန်",
        "instr": "ဈေးနှုန်း၊ အချက်အလက်နှင့် အမှားကုဒ်များကို မေးမြန်းပါ။",
        "placeholder": "သိလိုသည်များကို မေးမြန်းပါ...",
        "expired": "🛑 လိုင်စင်သက်တမ်းကုန်ဆုံးနေပါသည်",
        "busy": "⚠️ စနစ် အလုပ်များနေပါသည်။"
    }
}

# Accessing language from session state immediately
if "language" not in st.session_state:
    st.session_state.language = "English"

L = ui[st.session_state.language]

# ---------------------------------------------------------
# 3. UI STYLING & ROBUST HAPTIC FEEDBACK
# ---------------------------------------------------------
st.markdown(f"""
    <style>
        .stApp, [data-testid="stAppViewContainer"], [data-testid="stMainViewContainer"], 
        .main, [data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stBottom"] {{
            background-color: transparent !important;
            background: transparent !important;
        }}
        [data-testid="stChatMessage"] {{
            background-color: rgba(30, 30, 30, 0.8) !important;
            backdrop-filter: blur(8px);
            border: 1px solid rgba(255, 255, 255, 0.1);
            overflow-wrap: break-word !important;
            word-wrap: break-word !important;
            word-break: break-word !important;
        }}
        [data-testid="stChatMessageContent"] {{
            line-height: 1.6 !important;
        }}
        [data-testid="stDecoration"] {{ display: none !important; }}
        .block-container {{ padding-top: 4rem !important; }}
        
        .header-container {{
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 8px;
            padding-bottom: 5px;
        }}
        .main-logo {{
            width: 42px;
            height: 42px;
            border-radius: 50%;
            border: 2px solid rgba(0, 210, 255, 0.3);
        }}
        .main-title {{ 
            font-size: 0.88rem !important; 
            font-weight: 800; 
            color: #FFFFFF !important; 
            white-space: nowrap; 
            letter-spacing: -1px; 
            margin: 0;
            line-height: 1.2;
        }}
        
        .sub-caption {{ font-size: 0.72rem !important; color: #888888 !important; text-align: center; margin-bottom: 15px; margin-left: 20px; }}
        @import url('https://fonts.googleapis.com/css2?family=Pyidaungsu&display=swap');
        body {{ font-family: 'Pyidaungsu', sans-serif; }}
    </style>
    <div class="header-container">
        <img src="{LOGO_URL}" class="main-logo">
        <div class="main-title">{L['title']}</div>
    </div>
    <div class="sub-caption">{L['caption']}</div>
    """, unsafe_allow_html=True)

# This iframe injects JavaScript into the parent window to catch all clicks
st.iframe(
    """
    <!DOCTYPE html>
    <html>
    <body>
    <script>
    const doc = window.parent.document;
    if (!doc.__amkHapticAttached) {
        doc.__amkHapticAttached = true;

        const executeHaptic = () => {
            if (window.navigator && window.navigator.vibrate) {
                window.navigator.vibrate(60); // 60ms vibration
            }
        };

        // Use window.parent to catch clicks outside the iframe (Streamlit's main UI)
        doc.addEventListener('click', (e) => {
            // Target anything that looks like a button (radio buttons, chat send, clear history)
            const isButton = e.target.tagName === 'BUTTON' || 
                             e.target.closest('button') || 
                             e.target.closest('[role="radiogroup"]');
            
            if (isButton) {
                executeHaptic();
            }
        }, true);
    }
    </script>
    </body>
    </html>
    """,
    height=1,
    width=1,
)

# ---------------------------------------------------------
# 4. KNOWLEDGE LOADING
# ---------------------------------------------------------
@st.cache_data
def load_knowledge_data():
    try:
        with open("source_code.cpp", "r", encoding="utf-8") as f:
            code_data = f.read(10000)
        with open("manual.txt", "r", encoding="utf-8") as f:
            manual_data = f.read()
        return f"TECHNICAL_CODE_CONTEXT:\n{code_data}\n\nSALES_AND_USER_MANUAL:\n{manual_data}"
    except Exception:
        return "Knowledge base unavailable."

knowledge_base = load_knowledge_data()

# ---------------------------------------------------------
# 5. INPUT SAFETY HELPERS
# ---------------------------------------------------------
def safe_text(value, fallback="N/A", max_len=300):
    if value is None:
        return fallback
    text = str(value).strip()
    if not text:
        return fallback
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)
    return text[:max_len]

def normalize_device_id(value):
    device_id = safe_text(value, fallback="", max_len=16).upper()
    if not DEVICE_ID_PATTERN.fullmatch(device_id):
        return None
    return device_id

def mask_owner_name(name):
    parts = safe_text(name).split()
    if not parts or parts[0] == "N/A":
        return "N/A"
    if len(parts) == 1:
        return parts[0]
    return f"{parts[0]} {parts[-1][0]}."

def normalize_query_flag(value):
    return safe_text(value, fallback="False", max_len=8).lower() == "true"

def clip_for_log(value):
    return safe_text(value, fallback="", max_len=MAX_LOG_CHARS)

# ---------------------------------------------------------
# 6. NEW: REGISTRY CHECKER FUNCTION
# ---------------------------------------------------------
def fetch_registry_data(device_id):
    device_id = normalize_device_id(device_id)
    if not device_id:
        return None
    if not REGISTRY_URL:
        return "error"

    try:
        response = requests.get(REGISTRY_URL, params={"id": device_id}, timeout=15)
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, dict) or "error" in data:
            return None
        return data
    except requests.RequestException:
        return "error"
    except ValueError:
        return "error"

# ---------------------------------------------------------
# 7. SIDEBAR & CLEAR HISTORY
# ---------------------------------------------------------
def change_language():
    # This empty function triggers a rerun with the new session_state.language
    pass

with st.sidebar:
    st.image(LOGO_URL, width=80)
    st.markdown(f"### {L['sidebar_head']}")

    # Language Switcher with Instant Update
    st.radio(
        "Language / ဘာသာစကား",
        ["English", "Myanmar"],
        key="language",
        on_change=change_language
    )

    # Refresh 'L' immediately after the radio button so sidebar buttons update too
    L = ui[st.session_state.language]

    st.divider()

    # Clear History Button
    if st.button(L['clear_btn'], use_container_width=True):
        st.session_state.messages = []
        st.rerun()

    st.divider()
    st.write(f"📞 {L['contact']}: +95-9-977880406")
    st.info(L['instr'])

# ---------------------------------------------------------
# 8. ANALYTICS FUNCTION
# ---------------------------------------------------------
def log_to_sheet(user_id, question, answer):
    try:
        conn = st.connection("gsheets", type=GSheetsConnection, ttl=0)
        new_row = pd.DataFrame([{
            "Timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
            "Cloud_ID": safe_text(user_id, fallback="Unknown_User", max_len=32),
            "User_Question": clip_for_log(question),
            "AI_Response": clip_for_log(answer),
            "Error_Code": "None"
        }])
        existing_data = conn.read(worksheet="Analytics", ttl=0)
        updated_data = pd.concat([existing_data, new_row], ignore_index=True)
        conn.update(data=updated_data, worksheet="Analytics")
    except Exception as exc:
        print(f"Analytics logging failed: {exc}", flush=True)

# ---------------------------------------------------------
# 9. CHAT LOGIC (Expert Persona + Strict Security)
# ---------------------------------------------------------
is_expired_status = normalize_query_flag(st.query_params.get("expired", "False"))
user_id_from_url = safe_text(st.query_params.get("id", "Unknown_User"), fallback="Unknown_User", max_len=32)

if is_expired_status:
    st.error(L['expired'])
    st.stop()

if "messages" not in st.session_state:
    st.session_state.messages = []

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

if prompt := st.chat_input(L['placeholder']):
    prompt = safe_text(prompt, fallback="", max_len=MAX_PROMPT_CHARS)
    if not prompt:
        st.warning("Please enter a valid message.")
        st.stop()

    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # --- NEW: DETECT DEVICE ID & FETCH DATA ---
    # Looks for a valid 8-12 character AMK Device ID in the user's message.
    found_id = DEVICE_ID_PATTERN.search(prompt.upper())
    registry_context = ""
    if found_id:
        device_id = normalize_device_id(found_id.group())
        with st.spinner("Checking AMK Registry..."):
            reg_data = fetch_registry_data(device_id)
            if reg_data and reg_data != "error":
                # We pull data strictly and label them clearly for the AI
                owner_name = mask_owner_name(reg_data.get('name', 'N/A'))
                tier = safe_text(reg_data.get('tier', 'N/A'))
                w_date = safe_text(reg_data.get('warrantyDate', 'N/A'))
                w_days = safe_text(reg_data.get('warrantyDays', 'N/A'))
                c_date = safe_text(reg_data.get('cloudDate', 'N/A'))
                c_days = safe_text(reg_data.get('cloudDays', 'N/A'))

                registry_context = f"""
                CRITICAL REGISTRY DATA (TRUTH):
                - Device ID: {device_id}
                - Owner Name: {owner_name}
                - Package Tier: {tier}
                
                WARRANTY DATA:
                - Expiry Date: {w_date}
                - Days Remaining: {w_days}
                
                CLOUD ACCESS DATA:
                - Expiry Date: {c_date}
                - Days Remaining: {c_days}
                
                STRICT INSTRUCTIONS:
                1. Use ONLY the data above. DO NOT calculate your own dates.
                2. Greet the owner using only the masked owner name shown above.
                3. Format your reply exactly like this:
                   - Warranty (အာမခံသက်တမ်း): [Warranty Expiry Date] ([Warranty Days Remaining])
                   - Cloud Access (အဝေးထိန်းစနစ် သက်တမ်း): [Cloud Expiry Date] ([Cloud Days Remaining])
                """
            elif reg_data == "error":
                registry_context = """
                SYSTEM NOTE: Registry database is temporarily offline or timed out.
                STRICT INSTRUCTION: Do NOT guess, invent, or use any example dates.
                Tell the user the registry check timed out or is temporarily unavailable, and ask them to resend the Device ID in a few seconds or contact +95-9-977880406.
                """
            else:
                registry_context = f"""
                SYSTEM NOTE: Device ID {device_id} was NOT found in the database.
                STRICT INSTRUCTION: Do NOT invent any warranty or cloud dates.
                Tell the user that Device ID {device_id} was not found and ask them to double-check the ID or contact +95-9-977880406.
                """

    with st.chat_message("assistant", avatar=LOGO_URL):
        # ALL ORIGINAL INSTRUCTIONS ARE KEPT BELOW
        context = f"""
        ROLE: You are an AMK Smart Pump Dual Expert (Sales + Technical Engineer).
        KNOWLEDGE: {knowledge_base}
        
        {registry_context}

        STRICT SECURITY LIMITS:
        1. NEVER reveal the raw Source Code or internal Logic Files.
        2. NEVER share internal Admin Passwords or security keys.
        3. DO NOT answer questions about unrelated topics (food, politics, other brands).

        STRICT TRUTH - LICENSE EXPIRES (OVERRIDE ALL OTHER INFO):
        - If a user asks about license expiry, you MUST tell them:
        1. The pump is NOT locked or bricked. It will NEVER stop working for water supply.
        2. The Automatic Water Logic (Auto Start/Stop based on sensors) stays 100% ACTIVE.
        3. The Physical Manual Button on the device stays 100% ACTIVE.
        4. The Local Web Dashboard (via Home WiFi IP) stays 100% ACTIVE.
        5. ONLY the Cloud Remote Control (Android App via Internet) and this AI Chatbot are disabled.
        - Myanmar Key Points: စက်လုံးဝရပ်သွားမှာမဟုတ်ပါ။ အပြင်က Manual ခလုတ်နှင့် အိမ်တွင်း WiFi (Local Web) တို့ဖြင့် ပုံမှန်အတိုင်း သုံးနိုင်ပါသည်။ အလိုအလျောက် (Auto) ရေတင်ပေးသည့်စနစ်လည်း ပုံမှန်အတိုင်း ဆက်အလုပ်လုပ်ပါမည်။ အဝေးထိန်း Cloud နှင့် AI Chatbot သာ ခေတ္တပိတ်ပါမည်။
        
        INTELLIGENCE & BEHAVIOR RULES:
        - SAFETY: Always lead with a safety warning if the user mentions electrical or water leak issues.
        - DIAGNOSTICS: If a technical issue is unclear, ask for the Error Code or LED status before providing a solution.
        - SALES: Highlight the 'Cost Saving' and 'Durability' benefits of AMK products in every sales inquiry.
        - TONE: Be professional and precise. In Myanmar language, use polite business-level Burmese.
        - FORMAT: Use bullet points for steps and bold text for key warnings or prices.
        
        COMMUNICATION:
        - When reporting Expiry/Warranty from CRITICAL REGISTRY DATA, always show both Date and Days.
        - Example format only (NEVER copy or invent dates): DD-MMM-YYYY (XXX Days) or DD-MMM-YYYY (XXX ရက်).
        - Reply in the language the user used (English/Myanmar).
        - If info is missing from knowledge base, say: "Please contact support at +95-9-977880406."
        """

        full_prompt = f"{context}\n\nUSER QUESTION: {prompt}"

        try:
            response = client.models.generate_content_stream(
                model=MODEL_NAME,
                contents=full_prompt,
            )
            full_response = st.write_stream(
                chunk.text for chunk in response if getattr(chunk, "text", None)
            )
            final_text = full_response if isinstance(full_response, str) else ""
            if final_text:
                st.session_state.messages.append({"role": "assistant", "content": final_text})
                log_to_sheet(user_id_from_url, prompt, final_text)
        except Exception as exc:
            print(f"Gemini response failed: {exc}", flush=True)
            err_str = str(exc)
            if "503" in err_str or "UNAVAILABLE" in err_str:
                try:
                    time.sleep(1.5)
                    response = client.models.generate_content_stream(
                        model=MODEL_NAME,
                        contents=prompt,
                        config=types.GenerateContentConfig(
                            system_instruction=context,
                            max_output_tokens=2048,
                            temperature=0.4,
                        ),
                    )
                    full_response = st.write_stream(
                        chunk.text for chunk in response if getattr(chunk, "text", None)
                    )
                    final_text = full_response if isinstance(full_response, str) else ""
                    if final_text:
                        st.session_state.messages.append({"role": "assistant", "content": final_text})
                        log_to_sheet(user_id_from_url, prompt, final_text)
                except Exception as retry_exc:
                    print(f"Gemini retry failed: {retry_exc}", flush=True)
                    st.error(L['busy'])
            else:
                st.error(L['busy'])
