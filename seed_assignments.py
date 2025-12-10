"""
Script para agregar datos de ejemplo a la tabla assignments
"""
import asyncio
from datetime import datetime, timedelta
from app.db.session import AsyncSessionLocal
from app.db.models import Assignment

async def seed_assignments():
    """Agregar asignaciones de ejemplo"""
    async with AsyncSessionLocal() as db:
        try:
            # Verificar si ya hay asignaciones
            from sqlalchemy import select
            result = await db.execute(select(Assignment))
            existing = result.scalars().all()
            
            if len(existing) > 0:
                print(f"Ya existen {len(existing)} asignaciones. No se agregaron más.")
                return
            
            # Crear asignaciones de ejemplo
            now = datetime.now()
            
            assignments_data = [
                {
                    "room_id": 1,
                    "resource_id": 1,
                    "usuario_id": None,
                    "fecha_inicio": now + timedelta(days=1, hours=9),
                    "fecha_fin": now + timedelta(days=1, hours=11),
                    "estado": "activo",
                    "tipo": "reserva",
                    "proposito": "Presentación de proyecto",
                    "notas": "Presentación de proyecto final"
                },
                {
                    "room_id": 2,
                    "resource_id": 2,
                    "usuario_id": None,
                    "fecha_inicio": now + timedelta(days=2, hours=14),
                    "fecha_fin": now + timedelta(days=2, hours=16),
                    "estado": "activo",
                    "tipo": "reserva",
                    "proposito": "Reunión",
                    "notas": "Reunión de equipo"
                },
                {
                    "room_id": 3,
                    "resource_id": 3,
                    "usuario_id": None,
                    "fecha_inicio": now + timedelta(days=3, hours=10),
                    "fecha_fin": now + timedelta(days=3, hours=12),
                    "estado": "pendiente",
                    "tipo": "clase",
                    "proposito": "Clase",
                    "notas": "Clase de programación"
                },
                {
                    "room_id": 15,
                    "resource_id": 4,
                    "usuario_id": None,
                    "fecha_inicio": now + timedelta(days=4, hours=8),
                    "fecha_fin": now + timedelta(days=4, hours=10),
                    "estado": "activo",
                    "tipo": "laboratorio",
                    "proposito": "Laboratorio",
                    "notas": "Laboratorio de física"
                },
                {
                    "room_id": 1,
                    "resource_id": 6,
                    "usuario_id": None,
                    "fecha_inicio": now + timedelta(days=5, hours=15),
                    "fecha_fin": now + timedelta(days=5, hours=17),
                    "estado": "pendiente",
                    "tipo": "conferencia",
                    "proposito": "Conferencia",
                    "notas": "Conferencia magistral"
                }
            ]
            
            for data in assignments_data:
                assignment = Assignment(**data)
                db.add(assignment)
            
            await db.commit()
            print(f"✓ Se agregaron {len(assignments_data)} asignaciones de ejemplo")
            
        except Exception as e:
            await db.rollback()
            print(f"✗ Error al agregar asignaciones: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    print("Agregando asignaciones de ejemplo...")
    asyncio.run(seed_assignments())
    print("Proceso completado.")
