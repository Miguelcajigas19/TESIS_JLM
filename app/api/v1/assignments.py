from fastapi import APIRouter, Depends, HTTPException, status, Query, BackgroundTasks
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from typing import List, Optional
from datetime import datetime, time
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
from openpyxl.utils import get_column_letter
import tempfile
import os

from app.db.session import get_db
from app.db.crud import AssignmentCRUD, SpaceCRUD, ResourceCRUD
from app.schemas.assignment import (
    AssignmentCreate, AssignmentUpdate, AssignmentResponse,
    OptimizationRequest, OptimizationResult, AssignmentExportFilters
)
from app.api.v1.auth import get_current_active_user, require_role
from app.services.optimizer import optimizer
from app.services.ai_gemini import optimize_space_allocation
from app.services.webhook_events import (
    emit_reservation_created,
    emit_reservation_approved,
    emit_reservation_rejected,
    emit_reservation_cancelled
)

router = APIRouter(prefix="/assignments", tags=["Assignments"])


# Límites de horario para reservas
SCHEDULE_LIMITS = {
    "weekday": {"start": time(6, 0), "end": time(23, 0)},  # Lun-Vie: 6AM-11PM
    "weekend": {"start": time(6, 0), "end": time(18, 0)}   # Sáb-Dom: 6AM-6PM
}


def validate_reservation_schedule(fecha_inicio: datetime, fecha_fin: datetime) -> tuple[bool, str]:
    """
    Valida que el horario de reserva esté dentro de los límites permitidos.
    
    Reglas:
    - Lunes a Viernes: 6:00 AM - 11:00 PM
    - Sábado y Domingo: 6:00 AM - 6:00 PM
    
    Returns:
        tuple[bool, str]: (es_valido, mensaje_error)
    """
    # Obtener día de la semana (0=lunes, 6=domingo)
    day_of_week = fecha_inicio.weekday()
    is_weekend = day_of_week >= 5  # Sábado=5, Domingo=6
    
    limits = SCHEDULE_LIMITS["weekend"] if is_weekend else SCHEDULE_LIMITS["weekday"]
    
    start_time = fecha_inicio.time()
    end_time = fecha_fin.time()
    
    day_type = "fin de semana" if is_weekend else "día de semana"
    limit_label = "6:00 AM - 6:00 PM" if is_weekend else "6:00 AM - 11:00 PM"
    
    if start_time < limits["start"]:
        return False, f"La hora de inicio ({start_time.strftime('%H:%M')}) es antes del horario permitido para {day_type}. Horario: {limit_label}"
    
    if end_time > limits["end"]:
        return False, f"La hora de fin ({end_time.strftime('%H:%M')}) excede el horario permitido para {day_type}. Horario: {limit_label}"
    
    if start_time >= end_time:
        return False, "La hora de inicio debe ser anterior a la hora de fin"
    
    return True, ""


# Función auxiliar para verificar conflictos de horarios
async def check_schedule_conflicts(
    db: AsyncSession, 
    room_id: int, 
    fecha_inicio: datetime, 
    fecha_fin: datetime,
    exclude_assignment_id: int = None
) -> List[dict]:
    """
    Verifica si hay conflictos de horario para un espacio específico.
    Retorna una lista de reservas conflictivas.
    """
    query = text("""
        SELECT a.id, a.usuario_id, a.fecha_inicio, a.fecha_fin, a.proposito, a.tipo,
               r.display_name as room_name
        FROM assignments a
        LEFT JOIN rooms r ON a.room_id = r.id
        WHERE a.room_id = :room_id
        AND a.estado IN ('activa', 'pendiente')
        AND (
            (a.fecha_inicio <= :fecha_fin AND a.fecha_fin >= :fecha_inicio)
        )
        AND (:exclude_id IS NULL OR a.id != :exclude_id)
        ORDER BY a.fecha_inicio
    """)
    
    result = await db.execute(query, {
        "room_id": room_id,
        "fecha_inicio": fecha_inicio,
        "fecha_fin": fecha_fin,
        "exclude_id": exclude_assignment_id
    })
    
    conflicts = []
    for row in result.fetchall():
        conflicts.append({
            "assignment_id": row[0],
            "usuario_id": row[1],
            "fecha_inicio": str(row[2]),
            "fecha_fin": str(row[3]),
            "proposito": row[4],
            "tipo": row[5],
            "room_name": row[6]
        })
    
    return conflicts


@router.get("", summary="Get all assignments")
async def get_assignments(
    skip: int = Query(0, ge=0, description="Number of records to skip"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum records to return"),
    active_only: bool = Query(False, description="Return only active assignments"),
    db: AsyncSession = Depends(get_db)
):
    """
    Retrieve all assignments with pagination, including room names.
    
    - **skip**: Number of records to skip (default: 0)
    - **limit**: Maximum number of records to return (default: 100, max: 1000)
    - **active_only**: Filter only active assignments
    """
    try:
        # Use raw SQL to avoid model field mapping issues and JOIN with rooms
        # IMPORTANTE: Usar r.display_name directamente como space_name para búsquedas precisas
        # La tabla spaces tiene datos de prueba que NO corresponden a los rooms reales
        if active_only:
            query = text("""
                SELECT a.id, a.room_id, a.resource_id, a.usuario_id, a.fecha_inicio, a.fecha_fin, 
                       a.estado, a.tipo, a.proposito, a.notas, a.created_at, a.updated_at,
                       r.display_name as room_name, r.capacity as room_capacity,
                       r.display_name as space_name,
                       COALESCE(st.name, 'Aula') as space_type
                FROM assignments a
                LEFT JOIN rooms r ON a.room_id = r.id
                LEFT JOIN space_types st ON r.space_type_id = st.id
                WHERE a.estado = 'activa'
                ORDER BY a.fecha_inicio DESC
                LIMIT :limit OFFSET :skip
            """)
        else:
            query = text("""
                SELECT a.id, a.room_id, a.resource_id, a.usuario_id, a.fecha_inicio, a.fecha_fin, 
                       a.estado, a.tipo, a.proposito, a.notas, a.created_at, a.updated_at,
                       r.display_name as room_name, r.capacity as room_capacity,
                       r.display_name as space_name,
                       COALESCE(st.name, 'Aula') as space_type
                FROM assignments a
                LEFT JOIN rooms r ON a.room_id = r.id
                LEFT JOIN space_types st ON r.space_type_id = st.id
                ORDER BY a.fecha_inicio DESC
                LIMIT :limit OFFSET :skip
            """)
        
        result = await db.execute(query, {"limit": limit, "skip": skip})
        rows = result.fetchall()
        
        assignments = []
        for row in rows:
            assignments.append({
                "id": row[0],
                "room_id": row[1],
                "resource_id": row[2],
                "usuario_id": row[3],
                "fecha_inicio": str(row[4]) if row[4] else None,
                "fecha_fin": str(row[5]) if row[5] else None,
                "estado": row[6],
                "tipo": row[7],
                "proposito": row[8],
                "notas": row[9],
                "created_at": str(row[10]) if row[10] else None,
                "updated_at": str(row[11]) if row[11] else None,
                "room_name": row[12] or f"Aula {row[1]}",
                "room_capacity": row[13] or 0,
                "space_name": row[14] or row[12] or f"Espacio {row[1]}",
                "space_type": row[15] or "Aula"
            })
        
        return assignments
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error retrieving assignments: {str(e)}"
        )


@router.get("/{assignment_id}", response_model=AssignmentResponse, summary="Get assignment by ID")
async def get_assignment(
    assignment_id: int,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_active_user)
):
    """
    Retrieve a specific assignment by ID.
    
    - **assignment_id**: Unique assignment identifier
    """
    assignment = await AssignmentCRUD.get_by_id(db, assignment_id)
    if not assignment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Assignment with id {assignment_id} not found"
        )
    return assignment


@router.post("", response_model=AssignmentResponse, status_code=status.HTTP_201_CREATED, summary="Create new assignment")
async def create_assignment(
    assignment_data: AssignmentCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(require_role(["admin", "standard", "estudiante", "docente"]))
):
    """
    Create a new assignment.
    
    IMPORTANTE:
    - Usuarios normales: La reserva se crea con estado 'pendiente' (requiere aprobación de admin)
    - Administradores: La reserva se crea con estado 'activa' (aprobada automáticamente)
    
    - **room_id**: ID of the space to assign
    - **resource_id**: ID of the resource to assign
    - **fecha**: Assignment start date/time
    - **fecha_fin**: Assignment end date/time (optional)
    - **estado**: Status (será sobreescrito según el rol del usuario)
    - **notas**: Additional notes (optional)
    """
    # Usar room_id y fecha_inicio del schema
    room_id = assignment_data.room_id
    fecha_inicio = assignment_data.fecha_inicio
    fecha_fin = assignment_data.fecha_fin
    
    space = await SpaceCRUD.get_by_id(db, room_id)
    if not space:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Space with id {room_id} not found"
        )
    
    # Validar horarios de reserva
    is_valid, error_msg = validate_reservation_schedule(
        fecha_inicio,
        fecha_fin
    )
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"⏰ Horario no permitido: {error_msg}\n\nHorarios permitidos:\n• Lunes a Viernes: 7:00 AM - 10:00 PM\n• Sábado y Domingo: 7:00 AM - 6:00 PM"
        )
    
    # Obtener el nombre real del espacio desde la tabla rooms
    room_query = text("SELECT display_name FROM rooms WHERE id = :room_id")
    room_result = await db.execute(room_query, {"room_id": room_id})
    room_row = room_result.fetchone()
    real_space_name = room_row[0] if room_row else space.nombre
    
    resource = await ResourceCRUD.get_by_id(db, assignment_data.resource_id)
    if not resource:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Resource with id {assignment_data.resource_id} not found"
        )
    
    # Determinar el estado según el rol del usuario
    user_role = getattr(current_user, 'rol', 'standard')  # Usar 'rol' en español
    is_admin = user_role == "admin"
    
    if is_admin:
        estado_inicial = "activa"  # Admin: aprobada automáticamente
        # Admin debe verificar conflictos solo con reservas activas
        conflicts = await check_schedule_conflicts(
            db,
            room_id,
            fecha_inicio,
            fecha_fin
        )
        
        if conflicts:
            conflict_details = "\n".join([
                f"- Reserva #{c['assignment_id']}: {c['fecha_inicio']} a {c['fecha_fin']} ({c['proposito'] or 'Sin descripción'})"
                for c in conflicts
            ])
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"El espacio '{real_space_name}' no está disponible en el horario solicitado. Conflictos encontrados:\n{conflict_details}\n\nPor favor, elige otro horario o espacio."
            )
    else:
        estado_inicial = "pendiente"  # Usuario normal: requiere aprobación
        # Usuario normal: no verificar conflictos al crear (se verificarán al aprobar)
    
    # Crear la reserva con el estado correspondiente
    assignment_dict = assignment_data.model_dump()
    assignment_dict["estado"] = estado_inicial  # Sobreescribir el estado
    
    assignment = await AssignmentCRUD.create(db, **assignment_dict)
    await db.commit()
    await db.refresh(assignment)
    
    # Emitir evento webhook para notificaciones - ejecutar directamente
    try:
        await emit_reservation_created(
            reservation_id=assignment.id,
            space_name=real_space_name,
            user_id=assignment.usuario_id or current_user.id,
            admin_created=is_admin,
            fecha_inicio=str(fecha_inicio),
            fecha_fin=str(fecha_fin)
        )
    except Exception as e:
        import logging
        logging.error(f"Error emitiendo notificación: {e}", exc_info=True)
        # No fallar la creación de la reserva por un error en notificaciones
        pass
    
    return assignment


@router.put("/{assignment_id}", response_model=AssignmentResponse, summary="Update assignment")
async def update_assignment(
    assignment_id: int,
    assignment_data: AssignmentUpdate,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(require_role(["admin", "standard"]))
):
    """
    Update an existing assignment.
    
    - **assignment_id**: Assignment ID to update
    """
    existing = await AssignmentCRUD.get_by_id(db, assignment_id)
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Assignment with id {assignment_id} not found"
        )
    
    update_data = assignment_data.model_dump(exclude_unset=True)
    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No data provided for update"
        )
    
    # Determinar el room_id, fecha_inicio y fecha_fin para validar
    room_id = update_data.get("space_id") or existing.room_id
    fecha_inicio = update_data.get("fecha_inicio") or existing.fecha_inicio
    fecha_fin = update_data.get("fecha_fin") or existing.fecha_fin
    
    if "space_id" in update_data:
        space = await SpaceCRUD.get_by_id(db, update_data["space_id"])
        if not space:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Space with id {update_data['space_id']} not found"
            )
    
    if "resource_id" in update_data:
        resource = await ResourceCRUD.get_by_id(db, update_data["resource_id"])
        if not resource:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Resource with id {update_data['resource_id']} not found"
            )
    
    # Verificar conflictos de horario (excluyendo la propia reserva)
    if "space_id" in update_data or "fecha_inicio" in update_data or "fecha_fin" in update_data:
        conflicts = await check_schedule_conflicts(
            db,
            room_id,
            fecha_inicio,
            fecha_fin,
            exclude_assignment_id=assignment_id
        )
        
        if conflicts:
            conflict_details = "\n".join([
                f"- Reserva #{c['assignment_id']}: {c['fecha_inicio']} a {c['fecha_fin']} ({c['proposito'] or 'Sin descripción'})"
                for c in conflicts
            ])
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"El espacio no está disponible en el horario solicitado. Conflictos encontrados:\n{conflict_details}\n\nPor favor, elige otro horario."
            )
    
    updated = await AssignmentCRUD.update(db, assignment_id, **update_data)
    await db.commit()
    await db.refresh(updated)
    return updated


@router.patch("/{assignment_id}/cancel", summary="Cancel assignment (usuarios normales)")
async def cancel_assignment(
    assignment_id: int,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_active_user)
):
    """
    Cancel an assignment by changing its status to 'cancelado'.
    Any authenticated user can cancel their own reservations.
    
    - **assignment_id**: Assignment ID to cancel
    """
    try:
        # Obtener información de la reserva antes de cancelar
        info_query = text("""
            SELECT a.usuario_id, COALESCE(r.display_name, s.nombre, 'Espacio') as space_name
            FROM assignments a
            LEFT JOIN rooms r ON a.room_id = r.id
            LEFT JOIN spaces s ON a.room_id = s.id
            WHERE a.id = :assignment_id
        """)
        info_result = await db.execute(info_query, {"assignment_id": assignment_id})
        info = info_result.fetchone()
        
        if not info:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Assignment with id {assignment_id} not found"
            )
        
        usuario_id, space_name = info
        
        # Actualizar estado a cancelado
        query = text("""
            UPDATE assignments 
            SET estado = 'cancelado', updated_at = NOW()
            WHERE id = :assignment_id
        """)
        
        await db.execute(query, {"assignment_id": assignment_id})
        await db.commit()
        
        # Emitir evento webhook
        is_admin = getattr(current_user, 'rol', 'standard') == 'admin'
        background_tasks.add_task(
            emit_reservation_cancelled,
            reservation_id=assignment_id,
            space_name=space_name,
            user_id=usuario_id or 0,
            cancelled_by_admin=is_admin
        )
        
        return {"message": "Reserva cancelada exitosamente", "id": assignment_id, "estado": "cancelado"}
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al cancelar la reserva: {str(e)}"
        )


@router.patch("/{assignment_id}/aprobar", summary="Aprobar reserva pendiente (solo admin)")
async def aprobar_reserva(
    assignment_id: int,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(require_role(["admin"]))
):
    """
    Aprobar una reserva pendiente cambiándola a estado 'activa'.
    
    IMPORTANTE: Antes de aprobar, se verifican conflictos con reservas activas existentes.
    Si hay conflictos, la reserva NO se aprueba y se retorna un error detallado.
    
    Solo administradores pueden aprobar reservas.
    
    - **assignment_id**: ID de la reserva a aprobar
    """
    try:
        # 1. Obtener la reserva pendiente
        query = text("""
            SELECT id, room_id, usuario_id, fecha_inicio, fecha_fin, estado, proposito, tipo, notas
            FROM assignments 
            WHERE id = :assignment_id
        """)
        result = await db.execute(query, {"assignment_id": assignment_id})
        assignment_data = result.fetchone()
        
        if not assignment_data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Reserva con ID {assignment_id} no encontrada"
            )
        
        assignment_id, room_id, usuario_id, fecha_inicio, fecha_fin, estado, proposito, tipo, notas = assignment_data
        
        # 2. Verificar que esté en estado 'pendiente'
        if estado != "pendiente":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Solo se pueden aprobar reservas con estado 'pendiente'. Esta reserva tiene estado '{estado}'."
            )
        
        # 3. Verificar conflictos SOLO con reservas ACTIVAS
        conflict_query = text("""
            SELECT a.id, a.usuario_id, a.fecha_inicio, a.fecha_fin, a.proposito,
                   COALESCE(r.display_name, s.nombre, 'Espacio') as space_name
            FROM assignments a
            LEFT JOIN rooms r ON a.room_id = r.id
            LEFT JOIN spaces s ON a.room_id = s.id
            WHERE a.room_id = :room_id
            AND a.estado = 'activa'
            AND a.id != :assignment_id
            AND a.fecha_inicio < :fecha_fin
            AND a.fecha_fin > :fecha_inicio
            ORDER BY a.fecha_inicio
        """)
        
        conflict_result = await db.execute(conflict_query, {
            "room_id": room_id,
            "assignment_id": assignment_id,
            "fecha_inicio": fecha_inicio,
            "fecha_fin": fecha_fin
        })
        
        conflicts = conflict_result.fetchall()
        
        if conflicts:
            conflict_details = "\n".join([
                f"- Reserva #{c[0]}: {c[2]} a {c[3]} - {c[4] or 'Sin descripción'} (Espacio: {c[5]})"
                for c in conflicts
            ])
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"❌ No se puede aprobar la reserva. Hay {len(conflicts)} conflicto(s) con reservas activas:\n{conflict_details}\n\nDebes rechazar esta reserva o modificar el horario."
            )
        
        # 4. No hay conflictos: aprobar la reserva (cambiar estado a 'activa')
        update_query = text("""
            UPDATE assignments 
            SET estado = 'activa', updated_at = NOW()
            WHERE id = :assignment_id
        """)
        await db.execute(update_query, {"assignment_id": assignment_id})
        await db.commit()
        
        # 5. Obtener y retornar la reserva actualizada con SQL directo
        select_query = text("""
            SELECT a.id, a.room_id, a.resource_id, a.usuario_id, a.fecha_inicio, a.fecha_fin, 
                   a.estado, a.tipo, a.proposito, a.notas, a.created_at, a.updated_at,
                   COALESCE(r.display_name, s.nombre, 'Espacio') as space_name,
                   COALESCE(r.capacity, s.capacidad, 0) as space_capacity
            FROM assignments a
            LEFT JOIN rooms r ON a.room_id = r.id
            LEFT JOIN spaces s ON a.room_id = s.id
            WHERE a.id = :assignment_id
        """)
        result = await db.execute(select_query, {"assignment_id": assignment_id})
        row = result.fetchone()
        
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No se pudo recuperar la reserva actualizada"
            )
        
        # Emitir evento webhook para notificar al usuario
        background_tasks.add_task(
            emit_reservation_approved,
            reservation_id=row[0],
            space_name=row[12],
            user_id=row[3] or 0,
            fecha_inicio=str(row[4]) if row[4] else "",
            fecha_fin=str(row[5]) if row[5] else ""
        )
        
        return {
            "id": row[0],
            "room_id": row[1],
            "resource_id": row[2],
            "usuario_id": row[3],
            "fecha_inicio": str(row[4]) if row[4] else None,
            "fecha_fin": str(row[5]) if row[5] else None,
            "estado": row[6],
            "tipo": row[7],
            "proposito": row[8],
            "notas": row[9],
            "created_at": str(row[10]) if row[10] else None,
            "updated_at": str(row[11]) if row[11] else None,
            "space_name": row[12],
            "space_capacity": row[13]
        }
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al aprobar la reserva: {str(e)}"
        )


@router.patch("/{assignment_id}/rechazar", summary="Rechazar reserva pendiente (solo admin)")
async def rechazar_reserva(
    assignment_id: int,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(require_role(["admin"]))
):
    """
    Rechazar una reserva pendiente cambiándola a estado 'rechazado'.
    
    Solo administradores pueden rechazar reservas.
    Una reserva rechazada no se puede volver a aprobar.
    
    - **assignment_id**: ID de la reserva a rechazar
    """
    try:
        # 1. Obtener información de la reserva
        check_query = text("""
            SELECT a.estado, a.usuario_id, COALESCE(r.display_name, s.nombre, 'Espacio') as space_name
            FROM assignments a
            LEFT JOIN rooms r ON a.room_id = r.id
            LEFT JOIN spaces s ON a.room_id = s.id
            WHERE a.id = :assignment_id
        """)
        result = await db.execute(check_query, {"assignment_id": assignment_id})
        row = result.fetchone()
        
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Reserva con ID {assignment_id} no encontrada"
            )
        
        estado_actual, usuario_id, space_name = row
        
        # 2. Verificar que esté en estado 'pendiente'
        if estado_actual != "pendiente":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Solo se pueden rechazar reservas con estado 'pendiente'. Esta reserva tiene estado '{estado_actual}'."
            )
        
        # 3. Rechazar la reserva (cambiar estado a 'rechazado')
        update_query = text("""
            UPDATE assignments 
            SET estado = 'rechazado', updated_at = NOW()
            WHERE id = :assignment_id
        """)
        await db.execute(update_query, {"assignment_id": assignment_id})
        await db.commit()
        
        # Emitir evento webhook para notificar al usuario
        background_tasks.add_task(
            emit_reservation_rejected,
            reservation_id=assignment_id,
            space_name=space_name,
            user_id=usuario_id or 0,
            reason=None
        )
        
        return {
            "message": "Reserva rechazada exitosamente",
            "id": assignment_id,
            "estado": "rechazado"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al rechazar la reserva: {str(e)}"
        )


@router.delete("/{assignment_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete assignment")
async def delete_assignment(
    assignment_id: int,
    db: AsyncSession = Depends(get_db),
    current_user = Depends(get_current_active_user)
):
    """
    Delete an assignment from the database.
    
    - Usuarios normales: Solo pueden eliminar sus propias reservas con estado 'pendiente'
    - Administradores: Pueden eliminar cualquier reserva
    
    - **assignment_id**: Assignment ID to delete
    """
    try:
        # Primero verificar que la reserva existe y obtener sus detalles
        check_query = text("SELECT usuario_id, estado FROM assignments WHERE id = :assignment_id")
        check_result = await db.execute(check_query, {"assignment_id": assignment_id})
        assignment_data = check_result.fetchone()
        
        if not assignment_data:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Assignment with id {assignment_id} not found"
            )
        
        usuario_id, estado = assignment_data
        
        # Validar permisos según el rol
        if getattr(current_user, 'rol', 'standard') != "admin":
            # Usuario normal: solo puede eliminar sus propias reservas pendientes
            if usuario_id != current_user.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="No tienes permiso para eliminar esta reserva. Solo puedes eliminar tus propias reservas."
                )
            if estado != "pendiente":
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Solo puedes eliminar reservas con estado 'pendiente'. Esta reserva tiene estado '{estado}'."
                )
        
        # Admin o usuario con permisos válidos: proceder a eliminar
        query = text("DELETE FROM assignments WHERE id = :assignment_id")
        result = await db.execute(query, {"assignment_id": assignment_id})
        await db.commit()
        
        return None
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al eliminar la reserva: {str(e)}"
        )


@router.post("/optimize", response_model=OptimizationResult, summary="Optimize space-resource assignments")
async def optimize_assignments(
    request: OptimizationRequest,
    use_ai: bool = Query(False, description="Use AI (Gemini) for optimization"),
    db: AsyncSession = Depends(get_db),
    current_user = Depends(require_role(["admin", "estudiante"]))
):
    """
    Run optimization algorithm to suggest optimal space-resource assignments.
    
    Requires admin or estudiante role.
    
    - **space_ids**: List of space IDs to consider (optional, all if not provided)
    - **resource_ids**: List of resource IDs to consider (optional, all if not provided)
    - **fecha_inicio**: Start date for optimization period (optional)
    - **fecha_fin**: End date for optimization period (optional)
    - **criterios**: Custom optimization criteria weights (optional)
    - **use_ai**: Use AI (Gemini) for enhanced optimization (default: false)
    """
    if request.space_ids:
        spaces = []
        for sid in request.space_ids:
            space = await SpaceCRUD.get_by_id(db, sid)
            if space:
                spaces.append({
                    "id": space.id,
                    "nombre": space.nombre,
                    "tipo": space.tipo,
                    "capacidad": space.capacidad,
                    "ubicacion": space.ubicacion,
                    "caracteristicas": space.caracteristicas or {},
                    "estado": space.estado
                })
    else:
        all_spaces = await SpaceCRUD.get_all(db)
        spaces = [
            {
                "id": s.id,
                "nombre": s.nombre,
                "tipo": s.tipo,
                "capacidad": s.capacidad,
                "ubicacion": s.ubicacion,
                "caracteristicas": s.caracteristicas if s.caracteristicas else [],
                "estado": s.estado
            } for s in all_spaces
        ]
    
    if request.resource_ids:
        resources = []
        for rid in request.resource_ids:
            resource = await ResourceCRUD.get_by_id(db, rid)
            if resource:
                resources.append({
                    "id": resource.id,
                    "nombre": resource.nombre,
                    "tipo": resource.tipo,
                    "estado": resource.estado,
                    "categoria_id": resource.categoria_id,
                    "caracteristicas": resource.caracteristicas if resource.caracteristicas else {}
                })
    else:
        all_resources = await ResourceCRUD.get_all(db)
        resources = [
            {
                "id": r.id,
                "nombre": r.nombre,
                "tipo": r.tipo,
                "estado": r.estado,
                "categoria_id": r.categoria_id,
                "caracteristicas": r.caracteristicas or {}
            } for r in all_resources
        ]
    
    all_assignments = await AssignmentCRUD.get_all(db)
    existing_assignments = [
        {
            "id": a.id,
            "room_id": a.room_id,
            "resource_id": a.resource_id,
            "estado": a.estado
        } for a in all_assignments
    ]
    
    if use_ai:
        data = {
            "spaces": spaces,
            "resources": resources,
            "existing_assignments": existing_assignments,
            "criteria": request.criterios
        }
        result = await optimize_space_allocation(data)
    else:
        result = optimizer.optimize_assignments(
            spaces=spaces,
            resources=resources,
            existing_assignments=existing_assignments,
            criteria=request.criterios
        )
    
    return OptimizationResult(**result)


@router.post("/export", summary="Export assignments to Excel")
async def export_assignments(
    filters: AssignmentExportFilters,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: dict = Depends(get_current_active_user)
):
    """
    Exporta las reservas a un archivo Excel con los filtros especificados.
    
    Filtros disponibles:
    - **fecha_inicio**: Fecha de inicio del rango (opcional)
    - **fecha_fin**: Fecha de fin del rango (opcional)
    - **usuario_id**: ID del usuario (opcional)
    - **room_id**: ID de la sala (opcional)
    - **estado**: Estado de la reserva (activa, pendiente, cancelado, rechazado) (opcional)
    - **tipo**: Tipo de reserva (clase, reunion, evento, otro) (opcional)
    
    Retorna un archivo Excel (.xlsx) con todas las reservas y un resumen de estadísticas.
    """
    try:
        # Obtener datos de las reservas con filtros
        assignments = await AssignmentCRUD.get_assignments_for_export(
            db,
            fecha_inicio=filters.fecha_inicio,
            fecha_fin=filters.fecha_fin,
            usuario_id=filters.usuario_id,
            room_id=filters.room_id,
            estado=filters.estado,
            tipo=filters.tipo
        )
        
        if not assignments:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No se encontraron reservas con los filtros especificados"
            )
        
        # Crear workbook de Excel
        wb = Workbook()
        
        # ==================== HOJA 1: RESUMEN ====================
        ws_resumen = wb.active
        ws_resumen.title = "Resumen"
        
        # Estilos para el resumen
        title_font = Font(bold=True, color="FFFFFF", size=14)
        title_fill = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
        subtitle_font = Font(bold=True, size=12)
        value_font = Font(size=11)
        
        # Título del resumen
        ws_resumen.merge_cells('A1:D1')
        title_cell = ws_resumen['A1']
        title_cell.value = "📊 RESUMEN DE RESERVAS"
        title_cell.font = title_font
        title_cell.fill = title_fill
        title_cell.alignment = Alignment(horizontal="center", vertical="center")
        ws_resumen.row_dimensions[1].height = 30
        
        # Fecha de generación
        ws_resumen['A3'] = "Fecha de generación:"
        ws_resumen['B3'] = datetime.now().strftime("%d/%m/%Y %H:%M")
        ws_resumen['A3'].font = subtitle_font
        
        # Estadísticas por estado
        ws_resumen['A5'] = "📈 ESTADÍSTICAS POR ESTADO"
        ws_resumen['A5'].font = Font(bold=True, size=12, color="1F4E79")
        ws_resumen.merge_cells('A5:D5')
        
        # Contar por estado - UNIFICAR activa/activo como "Activa"
        estados_count = {}
        for a in assignments:
            estado = (a["estado"] or "sin_estado").lower()
            # Unificar activa y activo
            if estado in ["activa", "activo"]:
                estado = "activa"
            estados_count[estado] = estados_count.get(estado, 0) + 1
        
        # Definir colores y orden de estados
        estado_config = {
            "activa": {"color": "C6EFCE", "font_color": "006100", "label": "Activa"},
            "pendiente": {"color": "FFEB9C", "font_color": "9C5700", "label": "Pendiente"},
            "rechazado": {"color": "FFC7CE", "font_color": "9C0006", "label": "Rechazada"},
            "cancelado": {"color": "FFC7CE", "font_color": "9C0006", "label": "Cancelada"},
            "completado": {"color": "BDD7EE", "font_color": "1F4E79", "label": "Completada"},
        }
        
        row = 6
        border_thin = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        
        # Mostrar estados en orden específico
        orden_estados = ["activa", "pendiente", "rechazado", "cancelado", "completado"]
        for estado in orden_estados:
            if estado in estados_count:
                config = estado_config.get(estado, {"color": "FFFFFF", "font_color": "000000", "label": estado.capitalize()})
                cell_a = ws_resumen[f'A{row}']
                cell_b = ws_resumen[f'B{row}']
                
                cell_a.value = config["label"]
                cell_b.value = estados_count[estado]
                
                fill = PatternFill(start_color=config["color"], end_color=config["color"], fill_type="solid")
                font = Font(bold=True, color=config["font_color"])
                
                cell_a.fill = fill
                cell_b.fill = fill
                cell_a.font = font
                cell_b.font = font
                cell_a.border = border_thin
                cell_b.border = border_thin
                cell_a.alignment = Alignment(horizontal="left", vertical="center")
                cell_b.alignment = Alignment(horizontal="center", vertical="center")
                row += 1
        
        # Agregar estados que no estén en el orden definido
        for estado, count in estados_count.items():
            if estado not in orden_estados:
                cell_a = ws_resumen[f'A{row}']
                cell_b = ws_resumen[f'B{row}']
                cell_a.value = estado.capitalize()
                cell_b.value = count
                cell_a.border = border_thin
                cell_b.border = border_thin
                row += 1
        
        # Fila de TOTAL
        cell_a = ws_resumen[f'A{row}']
        cell_b = ws_resumen[f'B{row}']
        cell_a.value = "TOTAL"
        cell_b.value = len(assignments)
        cell_a.font = Font(bold=True, size=12)
        cell_b.font = Font(bold=True, size=12)
        total_fill = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
        cell_a.fill = total_fill
        cell_b.fill = total_fill
        cell_a.font = Font(bold=True, size=12, color="FFFFFF")
        cell_b.font = Font(bold=True, size=12, color="FFFFFF")
        cell_a.border = border_thin
        cell_b.border = border_thin
        cell_a.alignment = Alignment(horizontal="left", vertical="center")
        cell_b.alignment = Alignment(horizontal="center", vertical="center")
        
        # Estadísticas por tipo
        row += 2
        ws_resumen[f'A{row}'] = "📋 ESTADÍSTICAS POR TIPO"
        ws_resumen[f'A{row}'].font = Font(bold=True, size=12, color="1F4E79")
        ws_resumen.merge_cells(f'A{row}:D{row}')
        row += 1
        
        # Contar por tipo - unificar y capitalizar
        tipos_count = {}
        for a in assignments:
            tipo = (a["tipo"] or "sin_tipo").lower()
            tipos_count[tipo] = tipos_count.get(tipo, 0) + 1
        
        # Colores para tipos
        tipo_colors = {
            "clase": "DDEBF7",      # Azul claro
            "reunion": "E2EFDA",    # Verde claro
            "evento": "FCE4D6",     # Naranja claro
            "conferencia": "FFF2CC", # Amarillo claro
            "laboratorio": "D9E1F2", # Azul grisáceo
            "reserva": "EDEDED",     # Gris claro
            "reserva_chatbot": "E4DFEC", # Púrpura claro
        }
        
        for tipo, count in sorted(tipos_count.items(), key=lambda x: x[1], reverse=True):
            cell_a = ws_resumen[f'A{row}']
            cell_b = ws_resumen[f'B{row}']
            cell_a.value = tipo.replace("_", " ").capitalize()
            cell_b.value = count
            
            color = tipo_colors.get(tipo, "F2F2F2")
            fill = PatternFill(start_color=color, end_color=color, fill_type="solid")
            cell_a.fill = fill
            cell_b.fill = fill
            cell_a.border = border_thin
            cell_b.border = border_thin
            cell_a.alignment = Alignment(horizontal="left", vertical="center")
            cell_b.alignment = Alignment(horizontal="center", vertical="center")
            row += 1
        
        # ==================== ESTADÍSTICAS POR ESPACIO ====================
        row += 2
        ws_resumen[f'A{row}'] = "🏢 ESPACIOS MÁS RESERVADOS"
        ws_resumen[f'A{row}'].font = Font(bold=True, size=12, color="1F4E79")
        ws_resumen.merge_cells(f'A{row}:D{row}')
        row += 1
        
        # Contar por espacio/sala
        espacios_count = {}
        for a in assignments:
            espacio = a["sala_nombre"] or f"Espacio {a['id']}"
            espacios_count[espacio] = espacios_count.get(espacio, 0) + 1
        
        # Mostrar top 10 espacios más usados
        for espacio, count in sorted(espacios_count.items(), key=lambda x: x[1], reverse=True)[:10]:
            cell_a = ws_resumen[f'A{row}']
            cell_b = ws_resumen[f'B{row}']
            cell_a.value = espacio
            cell_b.value = count
            
            fill = PatternFill(start_color="E2EFDA", end_color="E2EFDA", fill_type="solid")
            cell_a.fill = fill
            cell_b.fill = fill
            cell_a.border = border_thin
            cell_b.border = border_thin
            cell_a.alignment = Alignment(horizontal="left", vertical="center")
            cell_b.alignment = Alignment(horizontal="center", vertical="center")
            row += 1
        
        # ==================== ESTADÍSTICAS POR USUARIO ====================
        row += 2
        ws_resumen[f'A{row}'] = "👤 USUARIOS CON MÁS RESERVAS"
        ws_resumen[f'A{row}'].font = Font(bold=True, size=12, color="1F4E79")
        ws_resumen.merge_cells(f'A{row}:D{row}')
        row += 1
        
        # Contar por usuario
        usuarios_count = {}
        for a in assignments:
            usuario = a["usuario_nombre"] or "Sin usuario"
            usuarios_count[usuario] = usuarios_count.get(usuario, 0) + 1
        
        # Mostrar top 10 usuarios con más reservas
        for usuario, count in sorted(usuarios_count.items(), key=lambda x: x[1], reverse=True)[:10]:
            cell_a = ws_resumen[f'A{row}']
            cell_b = ws_resumen[f'B{row}']
            cell_a.value = usuario
            cell_b.value = count
            
            fill = PatternFill(start_color="BDD7EE", end_color="BDD7EE", fill_type="solid")
            cell_a.fill = fill
            cell_b.fill = fill
            cell_a.border = border_thin
            cell_b.border = border_thin
            cell_a.alignment = Alignment(horizontal="left", vertical="center")
            cell_b.alignment = Alignment(horizontal="center", vertical="center")
            row += 1
        
        # ==================== ESTADÍSTICAS POR PISO/BLOQUE ====================
        row += 2
        ws_resumen[f'A{row}'] = "📍 RESERVAS POR UBICACIÓN"
        ws_resumen[f'A{row}'].font = Font(bold=True, size=12, color="1F4E79")
        ws_resumen.merge_cells(f'A{row}:D{row}')
        row += 1
        
        # Contar por ubicación (bloque + piso)
        ubicaciones_count = {}
        for a in assignments:
            bloque = a["bloque"] or "Sin bloque"
            piso = a["piso"] or "Sin piso"
            ubicacion = f"{bloque} - {piso}"
            ubicaciones_count[ubicacion] = ubicaciones_count.get(ubicacion, 0) + 1
        
        for ubicacion, count in sorted(ubicaciones_count.items(), key=lambda x: x[1], reverse=True):
            cell_a = ws_resumen[f'A{row}']
            cell_b = ws_resumen[f'B{row}']
            cell_a.value = ubicacion
            cell_b.value = count
            
            fill = PatternFill(start_color="FCE4D6", end_color="FCE4D6", fill_type="solid")
            cell_a.fill = fill
            cell_b.fill = fill
            cell_a.border = border_thin
            cell_b.border = border_thin
            cell_a.alignment = Alignment(horizontal="left", vertical="center")
            cell_b.alignment = Alignment(horizontal="center", vertical="center")
            row += 1
        
        # ==================== RANGO DE FECHAS ====================
        row += 2
        ws_resumen[f'A{row}'] = "📅 RANGO DE FECHAS"
        ws_resumen[f'A{row}'].font = Font(bold=True, size=12, color="1F4E79")
        ws_resumen.merge_cells(f'A{row}:D{row}')
        row += 1
        
        # Encontrar fecha más antigua y más reciente
        fechas_inicio = [a["fecha_inicio"] for a in assignments if a["fecha_inicio"]]
        if fechas_inicio:
            fecha_min = min(fechas_inicio)
            fecha_max = max(fechas_inicio)
            
            cell_a = ws_resumen[f'A{row}']
            cell_b = ws_resumen[f'B{row}']
            cell_a.value = "Primera reserva:"
            cell_b.value = fecha_min.strftime("%d/%m/%Y")
            cell_a.font = Font(bold=True)
            cell_a.border = border_thin
            cell_b.border = border_thin
            row += 1
            
            cell_a = ws_resumen[f'A{row}']
            cell_b = ws_resumen[f'B{row}']
            cell_a.value = "Última reserva:"
            cell_b.value = fecha_max.strftime("%d/%m/%Y")
            cell_a.font = Font(bold=True)
            cell_a.border = border_thin
            cell_b.border = border_thin
            row += 1
        
        # Ajustar ancho de columnas del resumen
        ws_resumen.column_dimensions['A'].width = 30
        ws_resumen.column_dimensions['B'].width = 15
        ws_resumen.column_dimensions['C'].width = 20
        ws_resumen.column_dimensions['D'].width = 15
        
        # ==================== HOJA 2: DETALLE DE RESERVAS ====================
        ws = wb.create_sheet(title="Detalle Reservas")
        
        # Estilos
        header_font = Font(bold=True, color="FFFFFF", size=11)
        header_fill = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
        header_alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )
        
        # Título de la hoja de detalles
        ws.merge_cells('A1:Q1')
        title_detail = ws['A1']
        title_detail.value = f"📋 LISTADO COMPLETO DE RESERVAS - Total: {len(assignments)} registros"
        title_detail.font = Font(bold=True, color="FFFFFF", size=14)
        title_detail.fill = PatternFill(start_color="2E75B6", end_color="2E75B6", fill_type="solid")
        title_detail.alignment = Alignment(horizontal="center", vertical="center")
        ws.row_dimensions[1].height = 30
        
        # Encabezados mejorados
        headers = [
            "ID", "Espacio/Sala", "Capacidad", "Tipo Espacio", "Piso", "Bloque",
            "Fecha Inicio", "Fecha Fin", "Duración (h)", "Estado", "Tipo Reserva",
            "Propósito", "Usuario", "Email", "Recursos", "Notas", "Fecha Creación"
        ]
        
        ws.row_dimensions[2].height = 25
        for col_num, header in enumerate(headers, 1):
            cell = ws.cell(row=2, column=col_num)
            cell.value = header
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_alignment
            cell.border = border
        
        # Colores alternos para filas y colores por estado
        light_gray = PatternFill(start_color="F2F2F2", end_color="F2F2F2", fill_type="solid")
        white_fill = PatternFill(start_color="FFFFFF", end_color="FFFFFF", fill_type="solid")
        
        # Agregar datos con formato condicional por estado
        for row_num, assignment in enumerate(assignments, 3):  # Empezar en fila 3 (después del título y encabezados)
            # Calcular duración en horas
            duracion_horas = ""
            if assignment["fecha_inicio"] and assignment["fecha_fin"]:
                delta = assignment["fecha_fin"] - assignment["fecha_inicio"]
                duracion_horas = round(delta.total_seconds() / 3600, 2)
            
            # Formato de fecha más legible
            fecha_inicio_str = ""
            fecha_fin_str = ""
            if assignment["fecha_inicio"]:
                fecha_inicio_str = assignment["fecha_inicio"].strftime("%d/%m/%Y %H:%M")
            if assignment["fecha_fin"]:
                fecha_fin_str = assignment["fecha_fin"].strftime("%d/%m/%Y %H:%M")
            
            estado = assignment["estado"] or ""
            
            # Unificar estado activa/activo
            estado_display = estado.lower()
            if estado_display in ["activa", "activo"]:
                estado_display = "Activa"
            else:
                estado_display = estado.capitalize()
            
            row_data = [
                assignment["id"],
                assignment["sala_nombre"] or f"Espacio {assignment['id']}",
                assignment["sala_capacidad"] or "",
                assignment["tipo_sala"] or "Aula",
                assignment["piso"] or "",
                assignment["bloque"] or "",
                fecha_inicio_str,
                fecha_fin_str,
                duracion_horas,
                estado_display,
                (assignment["tipo"] or "").replace("_", " ").capitalize(),
                assignment["proposito"] or "",
                assignment["usuario_nombre"] or "",
                assignment["usuario_email"] or "",
                assignment["recursos"] or "",
                assignment["notas"] or "",
                assignment["created_at"].strftime("%d/%m/%Y %H:%M") if assignment["created_at"] else ""
            ]
            
            # Determinar color de fila según estado
            estado_lower = estado.lower()
            if estado_lower in ["activa", "activo"]:
                row_fill = PatternFill(start_color="E2EFDA", end_color="E2EFDA", fill_type="solid")  # Verde claro
            elif estado_lower == "pendiente":
                row_fill = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")  # Amarillo claro
            elif estado_lower in ["cancelado", "rechazado"]:
                row_fill = PatternFill(start_color="FCE4D6", end_color="FCE4D6", fill_type="solid")  # Naranja/rojo claro
            elif estado_lower == "completado":
                row_fill = PatternFill(start_color="DDEBF7", end_color="DDEBF7", fill_type="solid")  # Azul claro
            else:
                row_fill = light_gray if row_num % 2 == 0 else white_fill
            
            for col_num, value in enumerate(row_data, 1):
                cell = ws.cell(row=row_num, column=col_num)
                cell.value = value
                cell.border = border
                cell.alignment = Alignment(vertical="center", wrap_text=True)
                cell.fill = row_fill
        
        # Ajustar ancho de columnas
        column_widths = [6, 30, 10, 15, 10, 10, 18, 18, 12, 12, 16, 35, 18, 28, 35, 30, 18]
        for col_num, width in enumerate(column_widths, 1):
            ws.column_dimensions[get_column_letter(col_num)].width = width
        
        # Congelar las dos primeras filas (título + encabezados)
        ws.freeze_panes = 'A3'
        
        # Añadir autofiltro a los encabezados para facilitar búsqueda
        ws.auto_filter.ref = f"A2:Q{len(assignments) + 2}"
        
        # Crear archivo temporal
        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix=".xlsx")
        temp_filename = temp_file.name
        temp_file.close()
        
        # Guardar workbook
        wb.save(temp_filename)
        
        # Generar nombre del archivo
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"reservas_{timestamp}.xlsx"
        
        # Agregar tarea en background para eliminar el archivo temporal
        background_tasks.add_task(os.unlink, temp_filename)
        
        # Retornar archivo
        return FileResponse(
            path=temp_filename,
            filename=filename,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={
                "Content-Disposition": f"attachment; filename={filename}"
            }
        )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error al exportar reservas: {str(e)}"
        )
