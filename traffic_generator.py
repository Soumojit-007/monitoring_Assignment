#!/usr/bin/env python3
"""
Traffic generation script for the FastAPI monitoring demo
"""

import requests
import time
import random
import threading
from concurrent.futures import ThreadPoolExecutor

BASE_URL = "http://localhost:8000"

def make_request(endpoint, method="GET"):
    """Make a request to the specified endpoint"""
    try:
        url = f"{BASE_URL}{endpoint}"
        response = requests.get(url, timeout=5)
        print(f"{method} {endpoint} - Status: {response.status_code}")
        return response.status_code
    except requests.exceptions.RequestException as e:
        print(f"Error making request to {endpoint}: {e}")
        return None

def generate_traffic():
    """Generate continuous traffic to the service"""
    endpoints = [
        "/",
        "/api/hello",
        "/api/error",
        "/health"
    ]
    
    while True:
        endpoint = random.choice(endpoints)
        make_request(endpoint)
        time.sleep(random.uniform(0.5, 2.0))

def burst_traffic():
    """Generate burst traffic"""
    with ThreadPoolExecutor(max_workers=10) as executor:
        futures = []
        for _ in range(50):
            endpoint = random.choice(["/api/hello", "/api/error"])
            futures.append(executor.submit(make_request, endpoint))
        
        # Wait for all requests to complete
        for future in futures:
            future.result()

if __name__ == "__main__":
    print("Starting traffic generation...")
    print("Press Ctrl+C to stop")
    
    try:
        # Start continuous traffic in background
        traffic_thread = threading.Thread(target=generate_traffic, daemon=True)
        traffic_thread.start()
        
        # Generate burst traffic every 30 seconds
        while True:
            time.sleep(30)
            print("Generating burst traffic...")
            burst_traffic()
            
    except KeyboardInterrupt:
        print("Traffic generation stopped.")