import requests
import json
import time

URL = 'http://127.0.0.1:8000/chat'

def send_message(user_id, text):
    payload = {
        'user_id': user_id,
        'message': text,
        'channel': 'whatsapp'
    }
    print(f'\n[User]: {text}')
    try:
        response = requests.post(URL, json=payload)
        if response.status_code == 200:
            data = response.json()
            print(f'[AikraCore]: {data.get("response")}')
            print(f'[Meta]: Agent used: {data.get("agent")}')
        else:
            print(f'Error {response.status_code}: {response.text}')
    except Exception as e:
        print(f'Connection Error: Is the server running? {e}')

if __name__ == "__main__":
    print("--- Starting AikraCore Test Suite ---")
    # Test 1: Introduction
    send_message('sunny_001', 'Hi! My name is Sunny and I love traveling to Japan.')
    
    time.sleep(1) # Small delay
    
    # Test 2: Memory Check (Does it remember your name?)
    send_message('sunny_001', 'What is my name and where do I want to go?')