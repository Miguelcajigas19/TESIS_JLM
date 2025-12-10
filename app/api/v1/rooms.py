from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, text
from typing import List, Optional
from datetime import datetime

from app.db.session import get_db

router = APIRouter(prefix="/rooms", tags=["Rooms"])


@router.get("/test-connection", summary="Test database connection")
async def test_connection(db: AsyncSession = Depends(get_db)):
    """
    Test the database connection and return basic stats.
    """
    try:
        # Count rooms
        result = await db.execute(text("SELECT COUNT(*) FROM rooms"))
        rooms_count = result.scalar()
        
        # Count resources
        result = await db.execute(text("SELECT COUNT(*) FROM resources"))
        resources_count = result.scalar()
        
        # Count categories
        result = await db.execute(text("SELECT COUNT(*) FROM categories"))
        categories_count = result.scalar()
        
        return {
            "status": "connected",
            "database": "aulas_pasto",
            "stats": {
                "rooms": rooms_count,
                "resources": resources_count,
                "categories": categories_count
            }
        }
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database connection error: {str(e)}"
        )


@router.get("", summary="Get all rooms")
async def get_all_rooms(
    skip: int = Query(0, ge=0, description="Number of records to skip"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum records to return"),
    db: AsyncSession = Depends(get_db)
):
    """
    Retrieve all rooms from the database with complete details.
    
    - **skip**: Number of records to skip (default: 0)
    - **limit**: Maximum number of records to return (default: 100, max: 1000)
    """
    try:
        query = text("""
            SELECT 
                r.id,
                r.space_code,
                r.display_name,
                r.capacity,
                r.campus_id,
                r.block_id,
                r.floor_id,
                r.entorno_id,
                r.ambiente_id,
                r.space_type_id,
                c.name as campus_name,
                b.code as block_code,
                b.name as block_name,
                f.name as floor_name,
                e.name as entorno_name,
                a.name as ambiente_name,
                st.name as space_type_name,
                r.created_at
            FROM rooms r
            LEFT JOIN campuses c ON r.campus_id = c.id
            LEFT JOIN blocks b ON r.block_id = b.id
            LEFT JOIN floors f ON r.floor_id = f.id
            LEFT JOIN entornos e ON r.entorno_id = e.id
            LEFT JOIN ambientes a ON r.ambiente_id = a.id
            LEFT JOIN space_types st ON r.space_type_id = st.id
            ORDER BY r.id
            LIMIT :limit OFFSET :skip
        """)
        
        result = await db.execute(query, {"limit": limit, "skip": skip})
        rows = result.fetchall()
        
        # Count total
        count_query = text("SELECT COUNT(*) FROM rooms")
        total_result = await db.execute(count_query)
        total = total_result.scalar()
        
        rooms = []
        for row in rows:
            # Format data to match frontend Space interface
            rooms.append({
                "id": row[0],
                "nombre": row[2],  # display_name
                "tipo": "classroom",  # Default type
                "capacidad": row[3],
                "ubicacion": f"{row[13] or 'Piso'} - {row[10] or 'Campus'}",  # floor_name - campus_name
                "descripcion": f"Aula {row[1]}",  # space_code
                "caracteristicas": [],
                "estado": "disponible",
                "imagen_url": None,
                "created_at": str(row[17]) if row[17] else None,
                "updated_at": str(row[17]) if row[17] else None,
                # Keep original fields for reference
                "space_code": row[1],
                "display_name": row[2],
                "campus_id": row[4],
                "block_id": row[5],
                "floor_id": row[6],
                "campus_name": row[10],
                "floor_name": row[13]
            })
        
        # Return as array (frontend expects array, not object with data property)
        return rooms
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error retrieving rooms: {str(e)}"
        )


@router.get("/{room_id}", summary="Get room by ID")
async def get_room_by_id(
    room_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Retrieve a specific room by ID with all details including assigned resources.
    
    - **room_id**: Unique room identifier
    """
    try:
        # Get room details
        query = text("""
            SELECT 
                r.id,
                r.space_code,
                r.display_name,
                r.capacity,
                r.campus_id,
                r.block_id,
                r.floor_id,
                r.entorno_id,
                r.ambiente_id,
                r.space_type_id,
                c.name as campus_name,
                b.code as block_code,
                b.name as block_name,
                f.name as floor_name,
                e.name as entorno_name,
                a.name as ambiente_name,
                st.name as space_type_name,
                r.created_at
            FROM rooms r
            LEFT JOIN campuses c ON r.campus_id = c.id
            LEFT JOIN blocks b ON r.block_id = b.id
            LEFT JOIN floors f ON r.floor_id = f.id
            LEFT JOIN entornos e ON r.entorno_id = e.id
            LEFT JOIN ambientes a ON r.ambiente_id = a.id
            LEFT JOIN space_types st ON r.space_type_id = st.id
            WHERE r.id = :room_id
        """)
        
        result = await db.execute(query, {"room_id": room_id})
        row = result.fetchone()
        
        if not row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Room with id {room_id} not found"
            )
        
        # Get assigned resources
        resources_query = text("""
            SELECT 
                res.id,
                res.nombre,
                res.tipo,
                res.estado,
                rr.cantidad,
                cat.nombre as categoria_nombre
            FROM rooms_resources rr
            INNER JOIN resources res ON rr.resource_id = res.id
            LEFT JOIN categories cat ON res.categoria_id = cat.id
            WHERE rr.room_id = :room_id
        """)
        
        resources_result = await db.execute(resources_query, {"room_id": room_id})
        resources_rows = resources_result.fetchall()
        
        resources = []
        for res_row in resources_rows:
            resources.append({
                "id": res_row[0],
                "nombre": res_row[1],
                "tipo": res_row[2],
                "estado": res_row[3],
                "cantidad": res_row[4],
                "categoria": res_row[5]
            })
        
        room_data = {
            "id": row[0],
            "space_code": row[1],
            "display_name": row[2],
            "capacity": row[3],
            "campus_id": row[4],
            "block_id": row[5],
            "floor_id": row[6],
            "entorno_id": row[7],
            "ambiente_id": row[8],
            "space_type_id": row[9],
            "campus_name": row[10],
            "block_code": row[11],
            "block_name": row[12],
            "floor_name": row[13],
            "entorno_name": row[14],
            "ambiente_name": row[15],
            "space_type_name": row[16],
            "created_at": str(row[17]) if row[17] else None,
            "resources": resources
        }
        
        return room_data
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error retrieving room: {str(e)}"
        )


@router.get("/by-capacity/{min_capacity}", summary="Get rooms by minimum capacity")
async def get_rooms_by_capacity(
    min_capacity: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Retrieve rooms with at least the specified capacity.
    
    - **min_capacity**: Minimum capacity required
    """
    try:
        query = text("""
            SELECT 
                r.id,
                r.space_code,
                r.display_name,
                r.capacity,
                c.name as campus_name,
                f.name as floor_name
            FROM rooms r
            LEFT JOIN campuses c ON r.campus_id = c.id
            LEFT JOIN floors f ON r.floor_id = f.id
            WHERE r.capacity >= :min_capacity
            ORDER BY r.capacity DESC
        """)
        
        result = await db.execute(query, {"min_capacity": min_capacity})
        rows = result.fetchall()
        
        rooms = []
        for row in rows:
            rooms.append({
                "id": row[0],
                "space_code": row[1],
                "display_name": row[2],
                "capacity": row[3],
                "campus_name": row[4],
                "floor_name": row[5]
            })
        
        return {
            "min_capacity": min_capacity,
            "count": len(rooms),
            "rooms": rooms
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error retrieving rooms: {str(e)}"
        )


@router.get("/by-floor/{floor_id}", summary="Get rooms by floor")
async def get_rooms_by_floor(
    floor_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Retrieve all rooms on a specific floor.
    
    - **floor_id**: Floor identifier
    """
    try:
        query = text("""
            SELECT 
                r.id,
                r.space_code,
                r.display_name,
                r.capacity,
                f.name as floor_name
            FROM rooms r
            INNER JOIN floors f ON r.floor_id = f.id
            WHERE r.floor_id = :floor_id
            ORDER BY r.space_code
        """)
        
        result = await db.execute(query, {"floor_id": floor_id})
        rows = result.fetchall()
        
        rooms = []
        for row in rows:
            rooms.append({
                "id": row[0],
                "space_code": row[1],
                "display_name": row[2],
                "capacity": row[3],
                "floor_name": row[4]
            })
        
        return {
            "floor_id": floor_id,
            "count": len(rooms),
            "rooms": rooms
        }
        
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error retrieving rooms: {str(e)}"
        )


@router.put("/{room_id}", summary="Update room")
async def update_room(
    room_id: int,
    room_data: dict,
    db: AsyncSession = Depends(get_db)
):
    """
    Update room information including equipment/features.
    
    - **room_id**: Room ID to update
    - **room_data**: Data to update (nombre, capacidad, caracteristicas, etc.)
    """
    try:
        # Verify room exists
        check_query = text("SELECT id FROM rooms WHERE id = :room_id")
        result = await db.execute(check_query, {"room_id": room_id})
        if not result.fetchone():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Room with id {room_id} not found"
            )
        
        # Build update query dynamically based on provided fields
        update_fields = []
        params = {"room_id": room_id}
        
        if "nombre" in room_data:
            update_fields.append("display_name = :display_name")
            params["display_name"] = room_data["nombre"]
        
        if "capacidad" in room_data:
            update_fields.append("capacity = :capacity")
            params["capacity"] = room_data["capacidad"]
        
        # Handle caracteristicas (equipment/features)
        if "caracteristicas" in room_data:
            caracteristicas = room_data["caracteristicas"]
            
            # Clear existing room-resource associations
            delete_query = text("DELETE FROM rooms_resources WHERE room_id = :room_id")
            await db.execute(delete_query, {"room_id": room_id})
            
            # Insert new resources based on caracteristicas
            if caracteristicas and len(caracteristicas) > 0:
                for feature in caracteristicas:
                    # Check if resource exists, create if not
                    resource_check = text("""
                        SELECT id FROM resources WHERE nombre = :nombre LIMIT 1
                    """)
                    res_result = await db.execute(resource_check, {"nombre": feature})
                    resource_row = res_result.fetchone()
                    
                    if resource_row:
                        resource_id = resource_row[0]
                    else:
                        # Create new resource
                        insert_resource = text("""
                            INSERT INTO resources (nombre, tipo, estado) 
                            VALUES (:nombre, 'equipo', 'disponible')
                        """)
                        await db.execute(insert_resource, {"nombre": feature})
                        # Get the new resource id
                        new_res = await db.execute(resource_check, {"nombre": feature})
                        resource_row = new_res.fetchone()
                        resource_id = resource_row[0] if resource_row else None
                    
                    if resource_id:
                        # Link resource to room
                        insert_link = text("""
                            INSERT INTO rooms_resources (room_id, resource_id, cantidad) 
                            VALUES (:room_id, :resource_id, 1)
                            ON DUPLICATE KEY UPDATE cantidad = cantidad
                        """)
                        await db.execute(insert_link, {"room_id": room_id, "resource_id": resource_id})
        
        # Update room if there are fields to update
        if update_fields:
            update_query = text(f"UPDATE rooms SET {', '.join(update_fields)} WHERE id = :room_id")
            await db.execute(update_query, params)
        
        await db.commit()
        
        # Fetch and return updated room data
        fetch_query = text("""
            SELECT 
                r.id,
                r.display_name as nombre,
                st.name as tipo,
                r.capacity as capacidad,
                CONCAT(COALESCE(f.name, 'Piso ?'), COALESCE(CONCAT(' - ', b.name), '')) as ubicacion,
                'disponible' as estado,
                GROUP_CONCAT(res.nombre SEPARATOR ', ') as recursos
            FROM rooms r
            LEFT JOIN space_types st ON r.space_type_id = st.id
            LEFT JOIN floors f ON r.floor_id = f.id
            LEFT JOIN blocks b ON r.block_id = b.id
            LEFT JOIN rooms_resources rr ON r.id = rr.room_id
            LEFT JOIN resources res ON rr.resource_id = res.id
            WHERE r.id = :room_id
            GROUP BY r.id, r.display_name, st.name, r.capacity, f.name, b.name
        """)
        
        result = await db.execute(fetch_query, {"room_id": room_id})
        row = result.fetchone()
        
        if row:
            return {
                "id": row[0],
                "nombre": row[1],
                "tipo": row[2] or "classroom",
                "capacidad": row[3],
                "ubicacion": row[4],
                "estado": row[5],
                "caracteristicas": row[6].split(', ') if row[6] else [],
                "updated_at": datetime.utcnow().isoformat()
            }
        
        return {"message": "Room updated successfully", "id": room_id}
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error updating room: {str(e)}"
        )


@router.post("", summary="Create a new room")
async def create_room(
    room_data: dict,
    db: AsyncSession = Depends(get_db)
):
    """
    Create a new room in the database.
    This ensures that newly created spaces appear in the AI assistant.
    
    - **nombre**: Display name for the room (required)
    - **capacidad**: Room capacity (required)
    - **tipo**: Type of space (e.g., 'Aula', 'Laboratorio')
    - **ubicacion**: Physical location
    - **caracteristicas**: List of features/equipment
    """
    try:
        nombre = room_data.get("nombre")
        capacidad = room_data.get("capacidad", 0)
        tipo = room_data.get("tipo", "Aula")
        ubicacion = room_data.get("ubicacion", "")
        caracteristicas = room_data.get("caracteristicas", [])
        descripcion = room_data.get("descripcion", "")
        imagen_url = room_data.get("imagen_url", "")
        
        if not nombre:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El nombre del espacio es requerido"
            )
        
        # Generate a unique space_code
        code_query = text("SELECT COALESCE(MAX(id), 0) + 1 FROM rooms")
        result = await db.execute(code_query)
        next_id = result.scalar()
        space_code = f"SPACE-{next_id:04d}"
        
        # Get or create space_type
        type_query = text("SELECT id FROM space_types WHERE name = :tipo")
        type_result = await db.execute(type_query, {"tipo": tipo})
        type_row = type_result.fetchone()
        
        if type_row:
            space_type_id = type_row[0]
        else:
            # Create new space type
            insert_type = text("INSERT INTO space_types (name) VALUES (:tipo)")
            await db.execute(insert_type, {"tipo": tipo})
            await db.commit()  # Commit to get the new ID
            type_result = await db.execute(type_query, {"tipo": tipo})
            type_row = type_result.fetchone()
            space_type_id = type_row[0] if type_row else None
        
        # Insert room with all required fields including campus_id
        insert_query = text("""
            INSERT INTO rooms (space_code, display_name, capacity, space_type_id, campus_id, block_id, floor_id, created_at)
            VALUES (:space_code, :display_name, :capacity, :space_type_id, 1, 1, 1, NOW())
        """)
        
        await db.execute(insert_query, {
            "space_code": space_code,
            "display_name": nombre,
            "capacity": capacidad,
            "space_type_id": space_type_id
        })
        
        # Get the new room ID
        id_query = text("SELECT id FROM rooms WHERE space_code = :space_code")
        id_result = await db.execute(id_query, {"space_code": space_code})
        room_row = id_result.fetchone()
        new_room_id = room_row[0] if room_row else None
        
        if not new_room_id:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Error al crear el espacio"
            )
        
        # Add resources/features
        if caracteristicas and isinstance(caracteristicas, list):
            for feature in caracteristicas:
                if not feature or not isinstance(feature, str):
                    continue
                    
                # Check if resource exists
                resource_check = text("SELECT id FROM resources WHERE nombre = :nombre")
                resource_result = await db.execute(resource_check, {"nombre": feature})
                resource_row = resource_result.fetchone()
                
                if resource_row:
                    resource_id = resource_row[0]
                else:
                    # Create new resource
                    insert_resource = text("""
                        INSERT INTO resources (nombre, tipo, estado) 
                        VALUES (:nombre, 'equipo', 'disponible')
                    """)
                    await db.execute(insert_resource, {"nombre": feature})
                    resource_result = await db.execute(resource_check, {"nombre": feature})
                    resource_row = resource_result.fetchone()
                    resource_id = resource_row[0] if resource_row else None
                
                if resource_id:
                    insert_link = text("""
                        INSERT INTO rooms_resources (room_id, resource_id, cantidad) 
                        VALUES (:room_id, :resource_id, 1)
                    """)
                    await db.execute(insert_link, {"room_id": new_room_id, "resource_id": resource_id})
        
        await db.commit()
        
        return {
            "id": new_room_id,
            "nombre": nombre,
            "tipo": tipo,
            "capacidad": capacidad,
            "ubicacion": ubicacion,
            "estado": "disponible",
            "caracteristicas": caracteristicas,
            "imagen_url": imagen_url,
            "created_at": datetime.utcnow().isoformat()
        }
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error creating room: {str(e)}"
        )


@router.delete("/{room_id}", summary="Delete a room")
async def delete_room(
    room_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    Delete a room from the database.
    
    Also removes associated resources links and any assignments.
    
    - **room_id**: Unique room identifier
    """
    try:
        # Check if room exists
        check_query = text("SELECT id FROM rooms WHERE id = :room_id")
        result = await db.execute(check_query, {"room_id": room_id})
        if not result.fetchone():
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Room with id {room_id} not found"
            )
        
        # Delete associated resources links
        delete_resources = text("DELETE FROM rooms_resources WHERE room_id = :room_id")
        await db.execute(delete_resources, {"room_id": room_id})
        
        # Delete associated assignments
        delete_assignments = text("DELETE FROM assignments WHERE room_id = :room_id")
        await db.execute(delete_assignments, {"room_id": room_id})
        
        # Delete the room
        delete_room = text("DELETE FROM rooms WHERE id = :room_id")
        await db.execute(delete_room, {"room_id": room_id})
        
        await db.commit()
        
        return {"message": f"Room {room_id} deleted successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error deleting room: {str(e)}"
        )
