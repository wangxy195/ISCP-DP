import asyncio
from httpx import ASGITransport, AsyncClient
from app.main import app

def test_liveness():
    async def run():
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get("/api/dp/v1/health")
            assert response.status_code == 200
            assert response.json() == {"service": "iscp-dp", "status": "ok", "environment": "demo"}
    asyncio.run(run())
