import asyncio
from sqlalchemy import text
from app.db.session import get_db

async def check_users():
    async for db in get_db():
        try:
            # Verificar usuarios en tabla users
            result = await db.execute(text("SELECT id, username, rol FROM users LIMIT 10"))
            print("=== Usuarios en tabla 'users' ===")
            users = result.fetchall()
            if users:
                for user in users:
                    print(f"  ID: {user[0]}, Username: {user[1]}, Rol: {user[2]}")
            else:
                print("  No hay usuarios en la tabla 'users'")
            
            # Verificar si existe tabla usuarios
            result2 = await db.execute(text("SHOW TABLES LIKE 'usuarios'"))
            if result2.fetchone():
                result3 = await db.execute(text("SELECT id, username FROM usuarios LIMIT 10"))
                print("\n=== Usuarios en tabla 'usuarios' ===")
                for user in result3.fetchall():
                    print(f"  ID: {user[0]}, Username: {user[1]}")
            
            # Verificar constraints en assignments
            result4 = await db.execute(text("""
                SELECT CONSTRAINT_NAME, COLUMN_NAME, REFERENCED_TABLE_NAME, REFERENCED_COLUMN_NAME
                FROM INFORMATION_SCHEMA.KEY_COLUMN_USAGE
                WHERE TABLE_SCHEMA = 'aulas_pasto' 
                AND TABLE_NAME = 'assignments'
                AND REFERENCED_TABLE_NAME IS NOT NULL
            """))
            print("\n=== Foreign Keys en 'assignments' ===")
            for fk in result4.fetchall():
                print(f"  {fk[0]}: {fk[1]} -> {fk[2]}.{fk[3]}")
            
        except Exception as e:
            print(f"Error: {e}")
        break

if __name__ == "__main__":
    asyncio.run(check_users())
