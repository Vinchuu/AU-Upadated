#!/usr/bin/env python3
"""
Ollama LLM Verification and Analytics Module.
Handles secondary verification of borderline face recognition matches and smart report/email generation.
"""

import os
import cv2
import base64
import json
import logging
import requests
import numpy as np
from typing import Tuple, List, Dict, Any, Optional

try:
    from config import (
        OLLAMA_API_URL,
        OLLAMA_VISION_MODEL,
        OLLAMA_TEXT_MODEL
    )
except ImportError:
    # Fallback default constants if config cannot be imported (e.g., in unit tests)
    OLLAMA_API_URL = "http://localhost:11434"
    OLLAMA_VISION_MODEL = "llava"
    OLLAMA_TEXT_MODEL = "llama3"

logger = logging.getLogger(__name__)

def is_ollama_available(api_url: Optional[str] = None) -> bool:
    """
    Checks if local Ollama server is running and accessible.
    """
    url = (api_url or OLLAMA_API_URL).rstrip('/')
    try:
        response = requests.get(url, timeout=3)
        return response.status_code == 200
    except Exception as e:
        logger.debug(f"Ollama server check failed: {e}")
        return False

def get_available_models(api_url: Optional[str] = None) -> List[str]:
    """
    Retrieves the list of installed model names from local Ollama.
    """
    url = f"{(api_url or OLLAMA_API_URL).rstrip('/')}/api/tags"
    try:
        response = requests.get(url, timeout=3)
        if response.status_code == 200:
            data = response.json()
            return [model['name'] for model in data.get('models', [])]
    except Exception as e:
        logger.warning(f"Failed to fetch Ollama models list: {e}")
    return []

def _encode_image_to_base64(image_path_or_array) -> Optional[str]:
    """
    Helper function to encode a file path or numpy image array to base64.
    """
    try:
        if isinstance(image_path_or_array, str):
            # It's a file path
            if not os.path.exists(image_path_or_array):
                logger.error(f"Image file not found: {image_path_or_array}")
                return None
            with open(image_path_or_array, "rb") as image_file:
                return base64.b64encode(image_file.read()).decode('utf-8')
        elif isinstance(image_path_or_array, np.ndarray):
            # It's a OpenCV/Numpy array
            _, buffer = cv2.imencode('.jpg', image_path_or_array)
            return base64.b64encode(buffer).decode('utf-8')
    except Exception as e:
        logger.error(f"Failed to encode image to base64: {e}")
    return None

def verify_face_match(
    reference_image_path: str,
    query_face_crop: np.ndarray,
    student_name: str,
    api_url: Optional[str] = None,
    vision_model: Optional[str] = None
) -> Tuple[bool, float, str]:
    """
    Calls the vision-capable local Ollama LLM to verify if the two face images match.
    
    Args:
        reference_image_path: Path to the student's enrolled reference image
        query_face_crop: Cropped face from the classroom snapshot (Numpy/OpenCV array)
        student_name: Name of the student we are verifying against
        api_url: Optional override for Ollama API URL
        vision_model: Optional override for Ollama vision model name
        
    Returns:
        Tuple (is_match, confidence_score, explanation_text)
    """
    url = api_url or OLLAMA_API_URL
    model = vision_model or OLLAMA_VISION_MODEL
    
    # 1. Base64 encode both images
    ref_b64 = _encode_image_to_base64(reference_image_path)
    query_b64 = _encode_image_to_base64(query_face_crop)
    
    if not ref_b64 or not query_b64:
        return False, 0.0, "Encoding failed for one or both images."
        
    # 2. Check server availability
    if not is_ollama_available(url):
        return False, 0.0, "Ollama service is not running or unreachable."
        
    # 3. Formulate the Ollama chat request
    endpoint = f"{url.rstrip('/')}/api/chat"
    
    prompt = (
        f"You are a professional biometric verification assistant. You are given two images:\n"
        f"- Image 1 is the official enrolled reference photo of the student '{student_name}'.\n"
        f"- Image 2 is a face cropped from a classroom camera feed.\n\n"
        f"Tasks:\n"
        f"1. Compare their facial structures (eyes, nose, mouth shape, hairline, ears, eyebrows, facial symmetry, proportions) closely.\n"
        f"2. Determine if they represent the same person despite possible differences in lighting, facial expression, camera quality, or angles.\n"
        f"3. Make a final decision. You must reply in the exact format:\n"
        f"Decision: YES (or Decision: NO) followed by a paragraph justifying your answer."
    )
    
    payload = {
        "model": model,
        "messages": [
            {
                "role": "user",
                "content": prompt,
                "images": [ref_b64, query_b64]
            }
        ],
        "options": {
            "temperature": 0.1 # Low temperature for consistent reasoning
        },
        "stream": False
    }
    
    try:
        logger.info(f"Sending vision verification request to Ollama ({model}) for student {student_name}...")
        response = requests.post(endpoint, json=payload, timeout=30)
        
        if response.status_code == 200:
            result = response.json()
            message_content = result.get('message', {}).get('content', '')
            logger.info(f"Ollama response received: {message_content}")
            
            # Parse the decision from the text
            # Look for "Decision: YES" or "Decision: NO"
            content_upper = message_content.upper()
            
            is_match = False
            confidence = 0.5 # Default middle score
            
            if "DECISION: YES" in content_upper:
                is_match = True
                confidence = 0.85
            elif "DECISION: NO" in content_upper:
                is_match = False
                confidence = 0.15
            else:
                # Fallback fuzzy matching
                if "YES" in content_upper and "NO" not in content_upper:
                    is_match = True
                    confidence = 0.70
                elif "NO" in content_upper:
                    is_match = False
                    confidence = 0.30
                else:
                    logger.warning("Could not clearly parse Decision: YES/NO from Ollama output.")
                    is_match = False
                    confidence = 0.40
            
            return is_match, confidence, message_content
            
        else:
            err_msg = f"HTTP Error status code: {response.status_code}"
            logger.error(err_msg)
            return False, 0.0, err_msg
            
    except Exception as e:
        err_msg = f"Ollama connection error: {e}"
        logger.error(err_msg)
        return False, 0.0, err_msg

def generate_smart_summary(
    attendance_stats: Dict[str, Any],
    emotion_stats: Dict[str, Any],
    api_url: Optional[str] = None,
    text_model: Optional[str] = None
) -> str:
    """
    Generates a natural language summary of the class attendance session and emotional profile using local LLM.
    """
    url = api_url or OLLAMA_API_URL
    model = text_model or OLLAMA_TEXT_MODEL
    
    if not is_ollama_available(url):
        return "Ollama is offline. Smart summary cannot be generated."
        
    endpoint = f"{url.rstrip('/')}/api/generate"
    
    stats_summary = (
        f"Subject: {attendance_stats.get('subject', 'N/A')}\n"
        f"Date: {attendance_stats.get('date', 'N/A')}\n"
        f"Total Registered Students: {attendance_stats.get('total', 0)}\n"
        f"Present: {attendance_stats.get('present', 0)}\n"
        f"Absent: {attendance_stats.get('absent', 0)}\n"
        f"Attendance Rate: {attendance_stats.get('rate', 0)}%\n"
        f"Class Emotional Profile:\n"
    )
    
    for emotion, percentage in emotion_stats.items():
        stats_summary += f"- {emotion.capitalize()}: {percentage:.1f}%\n"
        
    prompt = (
        f"You are a helpful, professional teacher assistant. Write a short, encouraging, and informative classroom report summary "
        f"for a professor, based on the following attendance and engagement statistics:\n\n"
        f"{stats_summary}\n"
        f"Ensure your summary is concise (2-3 paragraphs max) and provides helpful insight into the class engagement and list any concerns (e.g. high absence rate or high distracted/neutral mood)."
    )
    
    payload = {
        "model": model,
        "prompt": prompt,
        "options": {
            "temperature": 0.7
        },
        "stream": False
    }
    
    try:
        logger.info(f"Generating smart summary using Ollama ({model})...")
        response = requests.post(endpoint, json=payload, timeout=20)
        
        if response.status_code == 200:
            result = response.json()
            return result.get('response', '')
        else:
            return f"Failed to generate summary (HTTP {response.status_code})"
    except Exception as e:
        logger.error(f"Error during smart summary generation: {e}")
        return f"Error connecting to Ollama: {e}"

def query_assistant_with_context(
    prompt: str,
    system_context: str,
    api_url: Optional[str] = None,
    text_model: Optional[str] = None
) -> str:
    """
    Queries local Ollama text model with a user prompt and custom context injected as system guidelines.
    """
    url = api_url or OLLAMA_API_URL
    model = text_model or OLLAMA_TEXT_MODEL
    
    if not is_ollama_available(url):
        return "Ollama server is currently offline or unreachable. Please verify that Ollama is running and your API URL setting is correct."
        
    endpoint = f"{url.rstrip('/')}/api/chat"
    
    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a helpful, smart AI Teacher Assistant integrated directly within the classroom Smart Attendance System.\n"
                    "Use the following database and application context to answer the teacher's query accurately.\n\n"
                    f"=== CLASSROOM/DATABASE SYSTEM CONTEXT ===\n{system_context}\n=========================================\n\n"
                    "If the query asks you to draft an email, do not include placeholder brackets or tags (like [Your Name]); write a direct, copy-pasteable email template "
                    "with clear subject and body. Keep your responses brief, organized, and helpful."
                )
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        "options": {
            "temperature": 0.7
        },
        "stream": False
    }
    
    try:
        logger.info(f"Sending chatbot query to Ollama ({model})...")
        response = requests.post(endpoint, json=payload, timeout=30)
        
        if response.status_code == 200:
            result = response.json()
            return result.get('message', {}).get('content', '')
        else:
            return f"Ollama returned error status code: {response.status_code}"
    except Exception as e:
        logger.error(f"Error calling Ollama chat endpoint: {e}")
        return f"Failed to connect to local Ollama server: {e}"

