"""
Seed script — creates test data for development.

Run: PYTHONPATH=. python3 scripts/seed.py
"""

import asyncio
import sys
sys.path.insert(0, ".")

from app.core.database import async_session_factory
from app.models.tenant import Tenant
from app.models.user import User
from app.core.security import hash_password


async def seed():
    async with async_session_factory() as session:
        # Create a test gym tenant
        tenant = Tenant(
            name="FitZone Gym",
            slug="fitzone",
            email="info@fitzone.com",
            phone="+919876543210",
            address="123 MG Road, Bangalore",
            city="Bangalore",
            plan="growth",
            settings={
                "timings": "6 AM - 10 PM",
                "plans": [
                    {"name": "Basic", "price": 1500, "duration": "1 month"},
                    {"name": "Premium", "price": 3500, "duration": "3 months"},
                    {"name": "Elite", "price": 8000, "duration": "6 months"},
                ],
                "welcome_message": "Hey! Welcome to FitZone Gym 💪",
            },
        )
        session.add(tenant)
        await session.flush()
        print(f"✅ Tenant created: {tenant.name} (ID: {tenant.id})")

        # Create super admin (platform owner — you)
        admin = User(
            email="admin@gymplatform.com",
            password_hash=hash_password("admin123"),
            full_name="Platform Admin",
            role="super_admin",
            tenant_id=None,
        )
        session.add(admin)

        # Create gym owner for the test gym
        owner = User(
            email="owner@fitzone.com",
            password_hash=hash_password("owner123"),
            full_name="Sudhir (FitZone Owner)",
            phone="+919876543210",
            role="gym_owner",
            tenant_id=tenant.id,
        )
        session.add(owner)

        await session.commit()
        print(f"✅ Admin created: {admin.email} / admin123")
        print(f"✅ Gym owner created: {owner.email} / owner123")
        print(f"\n🎉 Seed data ready! Open http://localhost:8000/docs to test the API")


if __name__ == "__main__":
    asyncio.run(seed())
