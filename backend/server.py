from flask import Flask, request, jsonify
from flask_cors import CORS
import requests
import threading
from concurrent.futures import ThreadPoolExecutor
import time

app = Flask(__name__)
CORS(app)

OLLAMA_URL = "http://127.0.0.1:11434/api/generate"
MODEL = "qwen2.5-coder:7b"
executor = ThreadPoolExecutor(max_workers=4)

def build_context_prompt(message, history=None):
    """Build context-aware prompt with conversation history"""
    if not history:
        return message
    
    context_parts = []
    for msg in history[-5:]:  # Use last 5 messages for context
        role = "User" if msg["role"] == "user" else "Assistant"
        context_parts.append(f"{role}: {msg['content']}")
    
    context_parts.append(f"User: {message}")
    return "\n".join(context_parts)

def call_ollama(prompt):
    """Make Ollama API call with optimized parameters"""
    try:
        start_time = time.time()
        
        payload = {
            "model": MODEL,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": 0.7,
                "top_p": 0.9,
                "max_tokens": 1000,
                "num_predict": 500,
                "repeat_penalty": 1.1,
                "seed": 42,
                "num_ctx": 2048
            }
        }
        
        response = requests.post(
            OLLAMA_URL, 
            json=payload,
            timeout=30,
            headers={'Content-Type': 'application/json'}
        )
        
        response_time = time.time() - start_time
        print(f"Ollama response time: {response_time:.2f}s")
        
        if response.status_code == 200:
            result = response.json()
            return result.get("response", "No response")
        else:
            return f"API Error: {response.status_code}"
            
    except requests.exceptions.Timeout:
        return "Request timeout. Please try again."
    except Exception as e:
        return f"Error: {str(e)}"

@app.route("/chat", methods=["POST"])
def chat():
    data = request.json
    message = data.get("message", "")
    history = data.get("history", [])
    
    if not message:
        return jsonify({"reply": "Please provide a message"})
    
    # Build context-aware prompt
    prompt = build_context_prompt(message, history)
    
    # Submit to thread pool for faster response
    future = executor.submit(call_ollama, prompt)
    
    try:
        reply = future.result(timeout=35)
        return jsonify({"reply": reply})
    except Exception as e:
        return jsonify({"reply": f"Processing error: {str(e)}"})

@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "healthy", "model": MODEL})

if __name__ == "__main__":
    print(f"Starting server with model: {MODEL}")
    print("Optimized for faster responses with thread pool and context awareness")
    app.run(port=5000, debug=False, threaded=True)