import asyncio
from sqlalchemy import text
from app.db.session import AsyncSessionLocal

async def check_structure():
    """Verificar estructura de las tablas"""
    async with AsyncSessionLocal() as db:
        # Verificar estructura de floors
        print("="*80)
        print("ESTRUCTURA DE LA TABLA floors")
        print("="*80)
        query = text("DESCRIBE floors")
        result = await db.execute(query)
        floors_cols = result.fetchall()
        for col in floors_cols:
            print(f"  {col[0]} - {col[1]}")
        
        # Verificar estructura de blocks
        print("\n" + "="*80)
        print("ESTRUCTURA DE LA TABLA blocks")
        print("="*80)
        query = text("DESCRIBE blocks")
        result = await db.execute(query)
        blocks_cols = result.fetchall()
        for col in blocks_cols:
            print(f"  {col[0]} - {col[1]}")
        
        # Ver datos de ejemplo
        print("\n" + "="*80)
        print("DATOS DE floors")
        print("="*80)
        query = text("SELECT * FROM floors LIMIT 3")
        result = await db.execute(query)
        floors_data = result.fetchall()
        for row in floors_data:
            print(f"  {row}")
        
        print("\n" + "="*80)
        print("DATOS DE blocks")
        print("="*80)
        query = text("SELECT * FROM blocks LIMIT 3")
        result = await db.execute(query)
        blocks_data = result.fetchall()
        for row in blocks_data:
            print(f"  {row}")

if __name__ == "__main__":
    asyncio.run(check_structure())
