import os
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()
genai.configure(api_key=os.environ['GEMINI_API_KEY'])

candidates = ['gemini-2.5-pro', 'gemini-2.5-flash-lite', 'gemini-pro-latest', 'gemini-flash-latest', 'gemini-3-flash-preview']

for m_name in candidates:
    print(f"Testing {m_name}...")
    try:
        model = genai.GenerativeModel(m_name)
        res = model.generate_content('Hi', request_options={'timeout': 10})
        print(f"SUCCESS: {m_name} -> {res.text.strip()}")
    except Exception as e:
        print(f"FAILED {m_name}: {e}")
