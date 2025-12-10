import asyncio
from sqlalchemy import select
from app.db.session import AsyncSessionLocal
from app.db.models import Notification

async def check():
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Notification).order_by(Notification.id.desc()).limit(20)
        )
        notifs = result.scalars().all()
        print(f'Total notificaciones: {len(notifs)}')
        print('-' * 80)
        for n in notifs:
            print(f'id={n.id}, user_id={n.user_id}, titulo="{n.titulo}", leida={n.leida}')

if __name__ == "__main__":
    asyncio.run(check())
