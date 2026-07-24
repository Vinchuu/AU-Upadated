#!/usr/bin/env python3
"""
Test script for Ollama LLM Integration.
Verifies connectivity, retrieves list of models, and tests text summary generation.
"""

import sys
import os
import numpy as np

# Adjust path to import from src
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

from core import llm_verifier
from config import OLLAMA_API_URL, OLLAMA_VISION_MODEL, OLLAMA_TEXT_MODEL

def run_tests():
    print("==================================================")
    print("OLLAMA LLM INTEGRATION TEST")
    print("==================================================")
    print(f"Ollama API URL: {OLLAMA_API_URL}")
    print(f"Configured Vision Model: {OLLAMA_VISION_MODEL}")
    print(f"Configured Text Model: {OLLAMA_TEXT_MODEL}")
    print("--------------------------------------------------")

    # Test 1: Check Server Availability
    print("Test 1: Checking Ollama Server Connectivity...")
    available = llm_verifier.is_ollama_available()
    if available:
        print("[SUCCESS] Ollama server is online and reachable!")
    else:
        print("[FAILED] Ollama server is offline or unreachable.")
        print("   Make sure Ollama is installed and running on your local machine.")
        print("   (Test will proceed in mock/offline mode where applicable)")

    # Test 2: List Installed Models
    print("\nTest 2: Retrieving Installed Models List...")
    if available:
        models = llm_verifier.get_available_models()
        if models:
            print("[SUCCESS] Found the following models installed:")
            for m in models:
                print(f"   - {m}")
        else:
            print("[WARNING] Connected to Ollama, but no models are installed.")
            print("   Please run: ollama pull llava")
    else:
        print("[SKIPPED] Server offline.")

    # Test 3: Generate a Sample Smart Summary
    print("\nTest 3: Testing Smart Summary Generation (Text model)...")
    if available:
        dummy_attendance = {
            "subject": "TEST-SUBJECT",
            "date": "2026-07-23",
            "total": 10,
            "present": 8,
            "absent": 2,
            "rate": 80.0
        }
        dummy_emotions = {
            "happy": 50.0,
            "neutral": 30.0,
            "sad": 20.0
        }
        
        print("Generating report using text model...")
        summary = llm_verifier.generate_smart_summary(
            attendance_stats=dummy_attendance,
            emotion_stats=dummy_emotions
        )
        print("\nGenerated AI Summary:")
        print("--------------------------------------------------")
        print(summary)
        print("--------------------------------------------------")
    else:
        print("[SKIPPED] Server offline.")

    print("\nTests completed.")

if __name__ == "__main__":
    run_tests()
