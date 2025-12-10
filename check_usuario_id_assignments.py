"""
Verificar los usuario_id en la tabla assignments
"""
import sys
from pathlib import Path
import asyncio

# Add the parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

from app.db.session import AsyncSessionLocal
from sqlalchemy import text

async def check_usuario_ids():
    async with AsyncSessionLocal() as db:
        try:
            # Get assignments with usuario_id
            query = text("""
                SELECT 
                    a.id,
                    a.usuario_id,
                    a.proposito,
                    a.estado,
                    a.fecha_inicio,
                    u.username,
                    u.email,
                    u.rol
                FROM assignments a
                LEFT JOIN users u ON a.usuario_id = u.id
                ORDER BY a.id DESC
                LIMIT 20
            """)
            
            result = await db.execute(query)
            rows = result.fetchall()
            
            print("\n" + "="*100)
            print("ASSIGNMENTS CON USUARIO_ID")
            print("="*100)
            print(f"{'ID':<5} {'Usuario ID':<12} {'Username':<20} {'Email':<25} {'Rol':<12} {'Estado':<12} {'Propósito':<30}")
            print("-"*100)
            
            for row in rows:
                assignment_id = row[0]
                usuario_id = row[1]
                proposito = row[2] or "N/A"
                estado = row[3]
                fecha = row[4]
                username = row[5] or "N/A"
                email = row[6] or "N/A"
                rol = row[7] or "N/A"
                
                print(f"{assignment_id:<5} {usuario_id or 'NULL':<12} {username:<20} {email:<25} {rol:<12} {estado:<12} {proposito[:30]:<30}")
            
            # Count by usuario_id
            print("\n" + "="*100)
            print("CONTEO POR USUARIO")
            print("="*100)
            count_query = text("""
                SELECT 
                    u.id,
                    u.username,
                    u.email,
                    u.rol,
                    COUNT(a.id) as num_assignments
                FROM users u
                LEFT JOIN assignments a ON u.id = a.usuario_id
                GROUP BY u.id, u.username, u.email, u.rol
                ORDER BY num_assignments DESC
            """)
            
            result = await db.execute(count_query)
            rows = result.fetchall()
            
            print(f"{'User ID':<10} {'Username':<20} {'Email':<30} {'Rol':<12} {'# Reservas'}")
            print("-"*100)
            
            for row in rows:
                user_id = row[0]
                username = row[1]
                email = row[2]
                rol = row[3]
                count = row[4]
                print(f"{user_id:<10} {username:<20} {email:<30} {rol:<12} {count}")
            
        except Exception as e:
            print(f"❌ Error: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(check_usuario_ids())
