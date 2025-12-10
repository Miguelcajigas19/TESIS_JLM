from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime


class AssignmentBase(BaseModel):
    room_id: int
    resource_id: int
    fecha_inicio: datetime
    fecha_fin: datetime
    estado: str = "activa"
    notas: Optional[str] = None


class AssignmentCreate(AssignmentBase):
    pass


class AssignmentUpdate(BaseModel):
    room_id: Optional[int] = None
    resource_id: Optional[int] = None
    fecha_inicio: Optional[datetime] = None
    fecha_fin: Optional[datetime] = None
    estado: Optional[str] = None
    notas: Optional[str] = None


class AssignmentResponse(AssignmentBase):
    id: int
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class OptimizationRequest(BaseModel):
    space_ids: Optional[List[int]] = None
    resource_ids: Optional[List[int]] = None
    fecha_inicio: Optional[datetime] = None
    fecha_fin: Optional[datetime] = None
    criterios: Optional[Dict[str, Any]] = None


class OptimizationResult(BaseModel):
    # Spanish format (legacy)
    recomendaciones: List[Dict[str, Any]] = []
    score_optimizacion: float = 0.0
    mensaje: str = ""
    asignaciones_sugeridas: Optional[List[Dict[str, Any]]] = None
    
    # English format (frontend expected)
    recommendations: List[Dict[str, Any]] = []
    estimated_improvement: float = 0.0
    optimization_score: Optional[float] = None
    model_used: str = "local-optimizer"
    generated_at: Optional[str] = None


class AssignmentExportFilters(BaseModel):
    """Filtros para la exportación de reservas a Excel"""
    fecha_inicio: Optional[datetime] = None
    fecha_fin: Optional[datetime] = None
    usuario_id: Optional[int] = None
    room_id: Optional[int] = None
    estado: Optional[str] = None
    tipo: Optional[str] = None

