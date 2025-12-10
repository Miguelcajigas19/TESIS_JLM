import asyncio
from sqlalchemy import text
from app.db.session import get_db

async def fix_foreign_key():
    async for db in get_db():
        try:
            print("=== Corrigiendo Foreign Key en assignments ===\n")
            
            # 1. Eliminar la constraint antigua
            print("1. Eliminando constraint 'fk_assign_usuario'...")
            await db.execute(text("""
                ALTER TABLE assignments 
                DROP FOREIGN KEY fk_assign_usuario
            """))
            await db.commit()
            print("   ✅ Constraint eliminada\n")
            
            # 2. Crear nueva constraint apuntando a 'users'
            print("2. Creando nueva constraint apuntando a tabla 'users'...")
            await db.execute(text("""
                ALTER TABLE assignments 
                ADD CONSTRAINT fk_assign_usuario 
                FOREIGN KEY (usuario_id) 
                REFERENCES users(id) 
                ON DELETE SET NULL
            """))
            await db.commit()
            print("   ✅ Nueva constraint creada\n")
            
            # 3. Verificar
            print("3. Verificando constraints actuales:")
            result = await db.execute(text("""
                SELECT CONSTRAINT_NAME, COLUMN_NAME, REFERENCED_TABLE_NAME, REFERENCED_COLUMN_NAME
                FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE
                WHERE TABLE_SCHEMA = 'aulas_pasto' 
                AND TABLE_NAME = 'assignments'
                AND REFERENCED_TABLE_NAME IS NOT NULL
            """))
            
            for fk in result.fetchall():
                print(f"   {fk[0]}: {fk[1]} -> {fk[2]}.{fk[3]}")
            
            print("\n✅ Foreign key corregida exitosamente!")
            
        except Exception as e:
            print(f"❌ Error: {e}")
            await db.rollback()
        break

if __name__ == "__main__":
    asyncio.run(fix_foreign_key())
