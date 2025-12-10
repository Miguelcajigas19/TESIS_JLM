"""Script para limpiar la tabla de asignaciones"""
import asyncio
from app.db.session import engine
from sqlalchemy import text

async def clean_assignments():
    async with engine.begin() as conn:
        # Contar antes de eliminar
        result = await conn.execute(text("SELECT COUNT(*) FROM assignments"))
        count_before = result.scalar()
        print(f"Registros antes de limpiar: {count_before}")
        
        # Eliminar todos los registros
        await conn.execute(text("DELETE FROM assignments"))
        print("✅ Todas las asignaciones han sido eliminadas")
        
        # Verificar
        result = await conn.execute(text("SELECT COUNT(*) FROM assignments"))
        count_after = result.scalar()
        print(f"Registros después de limpiar: {count_after}")

if __name__ == "__main__":
    asyncio.run(clean_assignments())
