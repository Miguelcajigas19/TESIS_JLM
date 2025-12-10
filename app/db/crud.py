from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, delete, func, and_, or_, text
from sqlalchemy.orm import selectinload
from typing import Optional, List, Dict, Any
from datetime import datetime

from app.db.models import (
    User, Space, Resource, Assignment, Category, 
    AIModel, UsageData, Notification, NotificationSettings
)
from app.core.security import get_password_hash


class UserCRUD:
    @staticmethod
    async def create(db: AsyncSession, user_data: dict) -> User:
        user = User(**user_data)
        db.add(user)
        await db.flush()
        await db.refresh(user)
        return user

    @staticmethod
    async def get_by_id(db: AsyncSession, user_id: int) -> Optional[User]:
        result = await db.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()

    @staticmethod
    async def get_by_username(db: AsyncSession, username: str) -> Optional[User]:
        result = await db.execute(select(User).where(User.username == username))
        return result.scalar_one_or_none()

    @staticmethod
    async def get_by_email(db: AsyncSession, email: str) -> Optional[User]:
        result = await db.execute(select(User).where(User.email == email))
        return result.scalar_one_or_none()

    @staticmethod
    async def get_all(db: AsyncSession, skip: int = 0, limit: int = 100) -> List[User]:
        result = await db.execute(select(User).offset(skip).limit(limit))
        return result.scalars().all()

    @staticmethod
    async def update(db: AsyncSession, user_id: int, **kwargs) -> Optional[User]:
        await db.execute(update(User).where(User.id == user_id).values(**kwargs))
        return await UserCRUD.get_by_id(db, user_id)

    @staticmethod
    async def delete(db: AsyncSession, user_id: int) -> bool:
        result = await db.execute(delete(User).where(User.id == user_id))
        return result.rowcount > 0


class SpaceCRUD:
    @staticmethod
    async def create(db: AsyncSession, **kwargs) -> Space:
        """Crear un nuevo espacio en la tabla rooms (tabla principal del sistema)"""
        # Extraer datos del kwargs
        nombre = kwargs.get('nombre')
        tipo = kwargs.get('tipo', 'Aula')
        capacidad = kwargs.get('capacidad', 30)
        caracteristicas = kwargs.get('caracteristicas', [])
        
        # Obtener space_type_id basado en el tipo
        space_type_query = text("SELECT id FROM space_types WHERE name = :tipo LIMIT 1")
        result = await db.execute(space_type_query, {"tipo": tipo})
        space_type_row = result.fetchone()
        space_type_id = space_type_row[0] if space_type_row else 1  # Default a 1 si no existe
        
        # Generar space_code único
        count_query = text("SELECT COUNT(*) FROM rooms")
        count_result = await db.execute(count_query)
        count = count_result.scalar()
        space_code = f"SPACE-{str(count + 1).zfill(4)}"
        
        # Insertar en la tabla rooms con todos los campos requeridos
        insert_query = text("""
            INSERT INTO rooms (space_code, display_name, capacity, space_type_id, floor_id, block_id, campus_id, created_at)
            VALUES (:space_code, :nombre, :capacidad, :space_type_id, 1, 1, 1, NOW())
        """)
        result = await db.execute(insert_query, {
            "space_code": space_code,
            "nombre": nombre,
            "capacidad": capacidad,
            "space_type_id": space_type_id
        })
        await db.commit()
        new_room_id = result.lastrowid
        
        # Si hay características (recursos), insertarlos en rooms_resources
        if caracteristicas and isinstance(caracteristicas, list):
            for recurso_nombre in caracteristicas:
                # Buscar o crear el recurso
                recurso_query = text("SELECT id FROM resources WHERE nombre = :nombre LIMIT 1")
                recurso_result = await db.execute(recurso_query, {"nombre": recurso_nombre})
                recurso_row = recurso_result.fetchone()
                
                if recurso_row:
                    recurso_id = recurso_row[0]
                    # Asociar recurso con la room
                    insert_rr = text("""
                        INSERT INTO rooms_resources (room_id, resource_id)
                        VALUES (:room_id, :resource_id)
                    """)
                    await db.execute(insert_rr, {"room_id": new_room_id, "resource_id": recurso_id})
        
        await db.commit()
        
        # Crear objeto Space para retornar (compatible con el response model)
        space = Space(
            id=new_room_id,
            nombre=nombre,
            tipo=tipo,
            capacidad=capacidad,
            ubicacion=kwargs.get('ubicacion', 'Edificio Principal'),
            estado='disponible',
            caracteristicas=caracteristicas
        )
        return space

    @staticmethod
    async def get_by_id(db: AsyncSession, space_id: int) -> Optional[Space]:
        """Obtener espacio por ID desde la tabla rooms"""
        query = text("""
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
            WHERE r.id = :space_id
            GROUP BY r.id, r.display_name, st.name, r.capacity, f.name, b.name
        """)
        
        result = await db.execute(query, {"space_id": space_id})
        row = result.fetchone()
        
        if not row:
            return None
        
        space = Space(
            id=row[0],
            nombre=row[1],
            tipo=row[2] or "Aula",
            capacidad=row[3],
            ubicacion=row[4],
            estado=row[5],
            caracteristicas=row[6].split(', ') if row[6] else []
        )
        return space

    @staticmethod
    async def get_all(db: AsyncSession, skip: int = 0, limit: int = 100) -> List[Space]:
        """Obtener todos los espacios desde la tabla rooms"""
        query = text("""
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
            GROUP BY r.id, r.display_name, st.name, r.capacity, f.name, b.name
            ORDER BY r.id
            LIMIT :limit OFFSET :skip
        """)
        
        result = await db.execute(query, {"skip": skip, "limit": limit})
        rows = result.fetchall()
        
        spaces = []
        for row in rows:
            spaces.append(Space(
                id=row[0],
                nombre=row[1],
                tipo=row[2] or "Aula",
                capacidad=row[3],
                ubicacion=row[4],
                estado=row[5],
                caracteristicas=row[6].split(', ') if row[6] else []
            ))
        
        return spaces

    @staticmethod
    async def get_available(db: AsyncSession) -> List[Space]:
        """Obtener espacios disponibles desde la tabla rooms"""
        query = text("""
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
            GROUP BY r.id, r.display_name, st.name, r.capacity, f.name, b.name
            ORDER BY r.id
        """)
        
        result = await db.execute(query)
        rows = result.fetchall()
        
        spaces = []
        for row in rows:
            spaces.append(Space(
                id=row[0],
                nombre=row[1],
                tipo=row[2] or "Aula",
                capacidad=row[3],
                ubicacion=row[4],
                estado=row[5],
                caracteristicas=row[6].split(', ') if row[6] else []
            ))
        
        return spaces

    @staticmethod
    async def update(db: AsyncSession, space_id: int, **kwargs) -> Optional[Space]:
        kwargs['updated_at'] = datetime.utcnow()
        await db.execute(update(Space).where(Space.id == space_id).values(**kwargs))
        return await SpaceCRUD.get_by_id(db, space_id)

    @staticmethod
    async def delete(db: AsyncSession, space_id: int) -> bool:
        result = await db.execute(delete(Space).where(Space.id == space_id))
        return result.rowcount > 0
    
    @staticmethod
    async def get_all_rooms(db: AsyncSession, skip: int = 0, limit: int = 100) -> List[Dict[str, Any]]:
        """Obtener espacios de la tabla rooms con información completa"""
        query = text("""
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
            GROUP BY r.id, r.display_name, st.name, r.capacity, f.name, b.name
            ORDER BY r.id
            LIMIT :limit OFFSET :skip
        """)
        
        result = await db.execute(query, {"skip": skip, "limit": limit})
        rows = result.fetchall()
        
        rooms = []
        for row in rows:
            rooms.append({
                "id": row[0],
                "nombre": row[1],
                "tipo": row[2] or "Aula",
                "capacidad": row[3],
                "ubicacion": row[4],
                "estado": row[5],
                "disponible": True,
                "caracteristicas": row[6].split(', ') if row[6] else []
            })
        
        return rooms


class ResourceCRUD:
    @staticmethod
    async def create(db: AsyncSession, **kwargs) -> Resource:
        resource = Resource(**kwargs)
        db.add(resource)
        await db.flush()
        await db.refresh(resource)
        return resource

    @staticmethod
    async def get_by_id(db: AsyncSession, resource_id: int) -> Optional[Resource]:
        result = await db.execute(select(Resource).where(Resource.id == resource_id))
        return result.scalar_one_or_none()

    @staticmethod
    async def get_all(db: AsyncSession, skip: int = 0, limit: int = 100) -> List[Resource]:
        result = await db.execute(select(Resource).offset(skip).limit(limit))
        return result.scalars().all()

    @staticmethod
    async def get_by_category(db: AsyncSession, categoria_id: int) -> List[Resource]:
        result = await db.execute(select(Resource).where(Resource.categoria_id == categoria_id))
        return result.scalars().all()

    @staticmethod
    async def update(db: AsyncSession, resource_id: int, **kwargs) -> Optional[Resource]:
        kwargs['updated_at'] = datetime.utcnow()
        await db.execute(update(Resource).where(Resource.id == resource_id).values(**kwargs))
        return await ResourceCRUD.get_by_id(db, resource_id)

    @staticmethod
    async def delete(db: AsyncSession, resource_id: int) -> bool:
        result = await db.execute(delete(Resource).where(Resource.id == resource_id))
        return result.rowcount > 0


class AssignmentCRUD:
    @staticmethod
    async def create(db: AsyncSession, **kwargs) -> Assignment:
        assignment = Assignment(**kwargs)
        db.add(assignment)
        await db.flush()
        await db.refresh(assignment)
        return assignment

    @staticmethod
    async def get_by_id(db: AsyncSession, assignment_id: int) -> Optional[Assignment]:
        result = await db.execute(select(Assignment).where(Assignment.id == assignment_id))
        return result.scalar_one_or_none()

    @staticmethod
    async def get_all(db: AsyncSession, skip: int = 0, limit: int = 100) -> List[Assignment]:
        result = await db.execute(select(Assignment).offset(skip).limit(limit))
        return result.scalars().all()

    @staticmethod
    async def get_active(db: AsyncSession) -> List[Assignment]:
        result = await db.execute(select(Assignment).where(Assignment.estado == "activa"))
        return result.scalars().all()

    @staticmethod
    async def update(db: AsyncSession, assignment_id: int, **kwargs) -> Optional[Assignment]:
        # Remove updated_at since it doesn't exist in the table
        await db.execute(update(Assignment).where(Assignment.id == assignment_id).values(**kwargs))
        return await AssignmentCRUD.get_by_id(db, assignment_id)

    @staticmethod
    async def delete(db: AsyncSession, assignment_id: int) -> bool:
        result = await db.execute(delete(Assignment).where(Assignment.id == assignment_id))
        return result.rowcount > 0

    @staticmethod
    async def get_assignments_for_export(
        db: AsyncSession,
        fecha_inicio: Optional[datetime] = None,
        fecha_fin: Optional[datetime] = None,
        usuario_id: Optional[int] = None,
        room_id: Optional[int] = None,
        estado: Optional[str] = None,
        tipo: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Obtiene todas las reservas con información detallada para exportación.
        Incluye información de usuario, sala, y recursos.
        """
        # Construir consulta con filtros dinámicos
        query = """
            SELECT 
                a.id,
                a.fecha_inicio,
                a.fecha_fin,
                a.estado,
                a.tipo,
                a.proposito,
                a.notas,
                a.created_at,
                u.username as usuario_nombre,
                u.email as usuario_email,
                r.display_name as sala_nombre,
                r.capacity as sala_capacidad,
                st.name as tipo_sala,
                f.name as piso,
                b.name as bloque,
                GROUP_CONCAT(DISTINCT res.nombre SEPARATOR ', ') as recursos
            FROM assignments a
            LEFT JOIN users u ON a.usuario_id = u.id
            LEFT JOIN rooms r ON a.room_id = r.id
            LEFT JOIN space_types st ON r.space_type_id = st.id
            LEFT JOIN floors f ON r.floor_id = f.id
            LEFT JOIN blocks b ON r.block_id = b.id
            LEFT JOIN rooms_resources rr ON r.id = rr.room_id
            LEFT JOIN resources res ON rr.resource_id = res.id
            WHERE 1=1
        """
        
        params = {}
        
        if fecha_inicio:
            query += " AND a.fecha_inicio >= :fecha_inicio"
            params["fecha_inicio"] = fecha_inicio
        
        if fecha_fin:
            query += " AND a.fecha_fin <= :fecha_fin"
            params["fecha_fin"] = fecha_fin
        
        if usuario_id:
            query += " AND a.usuario_id = :usuario_id"
            params["usuario_id"] = usuario_id
        
        if room_id:
            query += " AND a.room_id = :room_id"
            params["room_id"] = room_id
        
        if estado:
            query += " AND a.estado = :estado"
            params["estado"] = estado
        
        if tipo:
            query += " AND a.tipo = :tipo"
            params["tipo"] = tipo
        
        query += """
            GROUP BY a.id, a.fecha_inicio, a.fecha_fin, a.estado, a.tipo, 
                     a.proposito, a.notas, a.created_at, u.username, u.email, 
                     r.display_name, r.capacity, st.name, f.name, b.name
            ORDER BY a.fecha_inicio DESC
        """
        
        result = await db.execute(text(query), params)
        rows = result.fetchall()
        
        assignments = []
        for row in rows:
            assignments.append({
                "id": row[0],
                "fecha_inicio": row[1],
                "fecha_fin": row[2],
                "estado": row[3],
                "tipo": row[4],
                "proposito": row[5],
                "notas": row[6],
                "created_at": row[7],
                "usuario_nombre": row[8],
                "usuario_email": row[9],
                "sala_nombre": row[10],
                "sala_capacidad": row[11],
                "tipo_sala": row[12],
                "piso": row[13],
                "bloque": row[14],
                "recursos": row[15]
            })
        
        return assignments

    @staticmethod
    async def check_conflicts(
        db: AsyncSession,
        room_id: int,
        fecha_inicio: datetime,
        fecha_fin: datetime,
        exclude_assignment_id: Optional[int] = None
    ) -> List[Assignment]:
        """
        Verifica si hay conflictos de horario para un espacio específico.
        
        Args:
            db: Sesión de base de datos
            room_id: ID del espacio
            fecha_inicio: Fecha y hora de inicio de la reserva
            fecha_fin: Fecha y hora de fin de la reserva
            exclude_assignment_id: ID de una asignación a excluir (útil para actualizaciones)
            
        Returns:
            Lista de asignaciones que se solapan con el horario especificado
        """
        query = select(Assignment).where(
            Assignment.room_id == room_id,
            Assignment.estado.in_(["activa", "pendiente"]),
            # Condición de solapamiento: las reservas se solapan si:
            # (inicio1 < fin2) AND (fin1 > inicio2)
            Assignment.fecha_inicio < fecha_fin,
            Assignment.fecha_fin > fecha_inicio
        )
        
        if exclude_assignment_id:
            query = query.where(Assignment.id != exclude_assignment_id)
        
        result = await db.execute(query)
        return result.scalars().all()

    @staticmethod
    async def create_assignment(
        db: AsyncSession,
        room_id: int,
        user_id: int,
        fecha_inicio: datetime,
        fecha_fin: datetime,
        estado: str = "activa",
        tipo: str = "clase",
        descripcion: str = ""
    ) -> Assignment:
        """
        Crea una nueva asignación/reserva en la base de datos.
        
        Args:
            db: Sesión de base de datos
            room_id: ID del espacio a reservar
            user_id: ID del usuario que realiza la reserva
            fecha_inicio: Fecha y hora de inicio
            fecha_fin: Fecha y hora de fin
            estado: Estado de la reserva (activa, pendiente, cancelada)
            tipo: Tipo de reserva (clase, reunion, evento, etc.)
            descripcion: Descripción o propósito de la reserva
            
        Returns:
            La asignación creada
        """
        nueva_reserva = Assignment(
            room_id=room_id,
            usuario_id=user_id,
            fecha_inicio=fecha_inicio,
            fecha_fin=fecha_fin,
            estado=estado,
            tipo=tipo,
            proposito=descripcion
        )
        db.add(nueva_reserva)
        await db.flush()
        await db.refresh(nueva_reserva)
        return nueva_reserva


class CategoryCRUD:
    @staticmethod
    async def create(db: AsyncSession, **kwargs) -> Category:
        category = Category(**kwargs)
        db.add(category)
        await db.flush()
        await db.refresh(category)
        return category

    @staticmethod
    async def get_by_id(db: AsyncSession, category_id: int) -> Optional[Category]:
        result = await db.execute(select(Category).where(Category.id == category_id))
        return result.scalar_one_or_none()

    @staticmethod
    async def get_all(db: AsyncSession) -> List[Category]:
        result = await db.execute(select(Category))
        return result.scalars().all()

    @staticmethod
    async def update(db: AsyncSession, category_id: int, **kwargs) -> Optional[Category]:
        await db.execute(update(Category).where(Category.id == category_id).values(**kwargs))
        return await CategoryCRUD.get_by_id(db, category_id)

    @staticmethod
    async def delete(db: AsyncSession, category_id: int) -> bool:
        result = await db.execute(delete(Category).where(Category.id == category_id))
        return result.rowcount > 0


class AIModelCRUD:
    @staticmethod
    async def create(db: AsyncSession, **kwargs) -> AIModel:
        ai_model = AIModel(**kwargs)
        db.add(ai_model)
        await db.flush()
        await db.refresh(ai_model)
        return ai_model

    @staticmethod
    async def get_by_id(db: AsyncSession, model_id: int) -> Optional[AIModel]:
        result = await db.execute(select(AIModel).where(AIModel.id == model_id))
        return result.scalar_one_or_none()

    @staticmethod
    async def get_active(db: AsyncSession) -> List[AIModel]:
        result = await db.execute(select(AIModel).where(AIModel.is_active == True))
        return result.scalars().all()


class UsageDataCRUD:
    @staticmethod
    async def create(db: AsyncSession, **kwargs) -> UsageData:
        usage = UsageData(**kwargs)
        db.add(usage)
        await db.flush()
        await db.refresh(usage)
        return usage

    @staticmethod
    async def get_by_space(db: AsyncSession, space_id: int, limit: int = 100) -> List[UsageData]:
        result = await db.execute(
            select(UsageData)
            .where(UsageData.space_id == space_id)
            .order_by(UsageData.fecha.desc())
            .limit(limit)
        )
        return result.scalars().all()

    @staticmethod
    async def get_by_resource(db: AsyncSession, resource_id: int, limit: int = 100) -> List[UsageData]:
        result = await db.execute(
            select(UsageData)
            .where(UsageData.resource_id == resource_id)
            .order_by(UsageData.fecha.desc())
            .limit(limit)
        )
        return result.scalars().all()

    @staticmethod
    async def get_by_date_range(db: AsyncSession, start_date: datetime, end_date: datetime) -> List[UsageData]:
        result = await db.execute(
            select(UsageData)
            .where(and_(UsageData.fecha >= start_date, UsageData.fecha <= end_date))
            .order_by(UsageData.fecha.desc())
        )
        return result.scalars().all()


class NotificationCRUD:
    @staticmethod
    async def create(db: AsyncSession, **kwargs) -> Notification:
        notification = Notification(**kwargs)
        db.add(notification)
        await db.flush()
        await db.refresh(notification)
        return notification

    @staticmethod
    async def get_by_user(db: AsyncSession, user_id: int, skip: int = 0, limit: int = 50) -> List[Notification]:
        result = await db.execute(
            select(Notification)
            .where(Notification.user_id == user_id)
            .order_by(Notification.created_at.desc())
            .offset(skip)
            .limit(limit)
        )
        return result.scalars().all()

    @staticmethod
    async def mark_as_read(db: AsyncSession, notification_id: int) -> bool:
        result = await db.execute(
            update(Notification)
            .where(Notification.id == notification_id)
            .values(leida=True)
        )
        return result.rowcount > 0


class NotificationSettingsCRUD:
    @staticmethod
    async def get_by_user(db: AsyncSession, user_id: int) -> Optional[NotificationSettings]:
        result = await db.execute(
            select(NotificationSettings).where(NotificationSettings.user_id == user_id)
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def create_or_update(db: AsyncSession, user_id: int, **kwargs) -> NotificationSettings:
        existing = await NotificationSettingsCRUD.get_by_user(db, user_id)
        if existing:
            kwargs['updated_at'] = datetime.utcnow()
            await db.execute(
                update(NotificationSettings)
                .where(NotificationSettings.user_id == user_id)
                .values(**kwargs)
            )
            return await NotificationSettingsCRUD.get_by_user(db, user_id)
        else:
            settings = NotificationSettings(user_id=user_id, **kwargs)
            db.add(settings)
            await db.flush()
            await db.refresh(settings)
            return settings
