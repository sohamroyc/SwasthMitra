import sys
import traceback
from app.agent import run_medibot

try:
    print(run_medibot('I have a headache', []))
except Exception as e:
    print(f'ERROR: {e}')
    traceback.print_exc()
