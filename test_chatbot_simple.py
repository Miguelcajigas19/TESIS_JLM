"""
Prueba simple: Verificar que el chatbot detecta espacios actuales
"""
import requests

BASE_URL = "http://localhost:8000/api/v1"

# Login como admin
login_response = requests.post(
    f"{BASE_URL}/auth/login",
    data={"username": "admin", "password": "admin123"}
)
token = login_response.json()["access_token"]
headers = {"Authorization": f"Bearer {token}"}

# Consultar espacios disponibles
print("=" * 60)
print("ESPACIOS DISPONIBLES EN EL SISTEMA:")
print("=" * 60)
spaces_response = requests.get(f"{BASE_URL}/spaces?limit=200", headers=headers)
spaces = spaces_response.json()

for space in spaces[:10]:  # Mostrar primeros 10
    print(f"  - ID={space.get('id')}: {space.get('nombre')} (Cap: {space.get('capacidad', '?')})")

print(f"\nTotal espacios: {len(spaces)}")

# Consultar al chatbot
print("\n" + "=" * 60)
print("CONSULTANDO AL CHATBOT:")
print("=" * 60)
chat_response = requests.post(
    f"{BASE_URL}/chatbot/chat",
    headers=headers,
    json={
        "message": "¿Cuántas aulas hay disponibles en total?",
        "conversation_history": []
    }
)

print(f"\nRespuesta del chatbot:")
print(f"{chat_response.json()['response']}")
print("\n" + "=" * 60)
