"""
FINPULSE Backend Verification Script
Kiểm tra tính sẵn sàng và các luồng liên dịch vụ (E2E Integration Flow)
"""

import asyncio
import httpx

GATEWAY_URL = "http://localhost:8000"

SERVICES = {
    "API Gateway": "http://localhost:8000/health",
    "auth-service": "http://localhost:8001/health",
    "finance-core-service": "http://localhost:8002/health",
    "category-service": "http://localhost:8003/health",
    "analytics-service": "http://localhost:8004/health",
    "attachment-service": "http://localhost:8005/health",
    "notification-service": "http://localhost:8007/health",
    "integration-service": "http://localhost:8008/health",
}

async def check_health():
    print("\n🔍 1. KIỂM TRA TRẠNG THÁI SỨC KHỎE (HEALTH CHECKS):")
    async with httpx.AsyncClient(timeout=4.0) as client:
        for name, url in SERVICES.items():
            try:
                resp = await client.get(url)
                if resp.status_code == 200:
                    print(f"  ✅ {name:<22}: OK (200)")
                else:
                    print(f"  ❌ {name:<22}: Failed ({resp.status_code})")
            except Exception as e:
                print(f"  ⚠️ {name:<22}: Không kết nối được ({e})")

async def test_gateway_guards():
    print("\n🚀 2. KIỂM TRA BẢO VỆ CỔNG API GATEWAY:")
    async with httpx.AsyncClient(timeout=10.0) as client:
        r_unauth = await client.get(f"{GATEWAY_URL}/api/finance/wallets")
        print(f"  • Chặn truy cập không có Bearer Token: {r_unauth.status_code} (Kỳ vọng: 401)")
        r_internal = await client.get(f"{GATEWAY_URL}/api/finance/internal/stats")
        print(f"  • Chặn truy cập trực tiếp /internal/*: {r_internal.status_code} (Kỳ vọng: 403)")

if __name__ == "__main__":
    asyncio.run(check_health())
    asyncio.run(test_gateway_guards())
