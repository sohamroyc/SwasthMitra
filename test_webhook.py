from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

response = client.post(
    "/webhook",
    data={"Body": "", "From": "+1234567890", "Latitude": "22.5726", "Longitude": "88.3639", "NumMedia": "0"},
    headers={"Content-Type": "application/x-www-form-urlencoded"}
)

print(response.status_code)
print(response.text)
