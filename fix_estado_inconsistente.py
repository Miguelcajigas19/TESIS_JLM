"""
Script para corregir estados inconsistentes en las reservas.
Las reservas creadas por usuarios normales que aparecen como 'activa' 
deben cambiar a 'pendiente' si no han sido aprobadas por un admin.
"""
import sys
from pathlib import Path
import asyncio

# Add the parent directory to path
sys.path.insert(0, str(Path(__file__).parent))

from app.db.session import AsyncSessionLocal
from sqlalchemy import text

async def fix_estados_inconsistentes():
    async with AsyncSessionLocal() as db:
        try:
            # 1. Verificar reservas activas creadas por usuarios normales
            check_query = text("""
                SELECT 
                    a.id,
                    a.usuario_id,
                    a.estado,
                    a.proposito,
                    a.fecha_inicio,
                    u.username,
                    u.rol
                FROM assignments a
                LEFT JOIN users u ON a.usuario_id = u.id
                WHERE a.estado = 'activa' 
                AND u.rol != 'admin'
                ORDER BY a.id DESC
            """)
            
            result = await db.execute(check_query)
            rows = result.fetchall()
            
            if not rows:
                print("\n✅ No se encontraron inconsistencias. Todas las reservas tienen el estado correcto.")
                return
            
            print("\n" + "="*100)
            print("RESERVAS CON ESTADO INCONSISTENTE")
            print("="*100)
            print(f"Se encontraron {len(rows)} reservas creadas por usuarios normales con estado 'activa'")
            print("Estas reservas deberían estar en estado 'pendiente' hasta que un admin las apruebe.\n")
            print(f"{'ID':<5} {'Usuario':<20} {'Rol':<12} {'Estado':<12} {'Propósito':<40}")
            print("-"*100)
            
            ids_to_fix = []
            for row in rows:
                assignment_id = row[0]
                usuario_id = row[1]
                estado = row[2]
                proposito = row[3] or "N/A"
                fecha = row[4]
                username = row[5] or "N/A"
                rol = row[6] or "N/A"
                
                ids_to_fix.append(assignment_id)
                print(f"{assignment_id:<5} {username:<20} {rol:<12} {estado:<12} {proposito[:40]:<40}")
            
            # 2. Preguntar si desea corregir
            print("\n" + "="*100)
            respuesta = input(f"\n¿Deseas cambiar estas {len(ids_to_fix)} reservas a estado 'pendiente'? (S/N): ")
            
            if respuesta.upper() != 'S':
                print("\n❌ Operación cancelada. No se realizaron cambios.")
                return
            
            # 3. Actualizar los estados
            update_query = text("""
                UPDATE assignments 
                SET estado = 'pendiente'
                WHERE id IN :ids
            """)
            
            await db.execute(update_query, {"ids": tuple(ids_to_fix)})
            await db.commit()
            
            print(f"\n✅ Se actualizaron {len(ids_to_fix)} reservas a estado 'pendiente' exitosamente.")
            
            # 4. Verificar el cambio
            verify_query = text("""
                SELECT COUNT(*) 
                FROM assignments 
                WHERE id IN :ids AND estado = 'pendiente'
            """)
            
            result = await db.execute(verify_query, {"ids": tuple(ids_to_fix)})
            count = result.scalar()
            
            print(f"✅ Verificación: {count} reservas ahora tienen estado 'pendiente'")
            
        except Exception as e:
            print(f"\n❌ Error: {e}")
            import traceback
            traceback.print_exc()
            await db.rollback()

if __name__ == "__main__":
    asyncio.run(fix_estados_inconsistentes())
