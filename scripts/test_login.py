import requests
import json
import sys

# First get health check
health = requests.get("http://127.0.0.1:8003/health")
print(f"Health: {health.json()}")

# Try login
login_data = {"username": "Sylvan", "password": "password123"}
print(f"Login request: {login_data}")

response = requests.post(
    "http://127.0.0.1:8003/auth/login",
    json=login_data
)
print(f"Status: {response.status_code}")
print(f"Response: {response.text}")

# If 422, check what the issue is
if response.status_code == 422:
    print("Validation error - checking input format...")
    
# Try with data instead of json
response2 = requests.post(
    "http://127.0.0.1:8003/auth/login",
    data=json.dumps(login_data),
    headers={"Content-Type": "application/json"}
)
print(f"\nWith data param: {response2.status_code} - {response2.text}")