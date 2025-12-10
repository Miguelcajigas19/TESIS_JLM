import asyncio
import httpx

async def test_create_assignment():
    async with httpx.AsyncClient() as client:
        # Login
        login_resp = await client.post(
            "http://localhost:8000/api/v1/auth/login",
            data={"username": "usuario", "password": "usuario123"}
        )
        print(f"Login response: {login_resp.status_code}")
        if login_resp.status_code != 200:
            print(f"Login error: {login_resp.text}")
            return
        
        token = login_resp.json()["access_token"]
        
        # Create assignment
        create_resp = await client.post(
            "http://localhost:8000/api/v1/assignments",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "room_id": 1,
                "resource_id": 1,
                "fecha": "2025-12-10T10:00:00",
                "fecha_fin": "2025-12-10T11:00:00",
                "notas": "Reunion de prueba"
            }
        )
        print(f"Create assignment response: {create_resp.status_code}")
        print(f"Response body: {create_resp.text}")

if __name__ == "__main__":
    asyncio.run(test_create_assignment())
