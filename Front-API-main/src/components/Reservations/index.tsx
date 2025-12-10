import { AlertCircle, Building2, Calendar, Check, CheckCircle, ChevronLeft, ChevronRight, Clock, Download, Eye, Filter, RefreshCw, Search, Trash2, Users, X, XCircle } from 'lucide-react';
import React, { useEffect, useMemo, useState } from 'react';
import { useAuth } from '../../context/AuthContext';
import { useTheme } from '../../context/ThemeContext';
import realtimeNotificationService from '../../services/realtimeNotificationService';
import Button from '../common/Button';

interface Reservation {
  id: number;
  space_id: number;
  space_name: string;
  space_type: string;
  space_capacity: number;
  fecha_inicio: string;
  fecha_fin: string;
  estado: string;
  tipo: string;  // Tipo de reserva: manual, reserva_chatbot, clase, etc.
  notas: string;
  created_by: string;
  created_at: string;
  usuario_id: number;
}

const Reservations: React.FC = () => {
  const { currentUser } = useAuth();
  const { theme } = useTheme();
  const isDark = theme === 'dark';
  const isAdmin = currentUser?.role === 'admin';
  
  const [reservations, setReservations] = useState<Reservation[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  
  // Filters
  const [filterStatus, setFilterStatus] = useState<string>('all');
  const [filterDateFrom, setFilterDateFrom] = useState<string>('');
  const [filterDateTo, setFilterDateTo] = useState<string>('');
  const [searchQuery, setSearchQuery] = useState<string>('');
  
  // Pagination
  const [currentPage, setCurrentPage] = useState(1);
  const itemsPerPage = 10;
  
  // Modal states
  const [selectedReservation, setSelectedReservation] = useState<Reservation | null>(null);
  const [showDetailModal, setShowDetailModal] = useState(false);
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
  const [showRejectConfirm, setShowRejectConfirm] = useState(false);
  const [actionLoading, setActionLoading] = useState(false);
  const [exportLoading, setExportLoading] = useState(false);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);

  // Auto-hide success message
  useEffect(() => {
    if (successMessage) {
      const timer = setTimeout(() => setSuccessMessage(null), 3000);
      return () => clearTimeout(timer);
    }
  }, [successMessage]);

  // Fetch reservations - no cambiar loading durante refresh para evitar parpadeo
  const fetchReservations = async (showLoading: boolean = true) => {
    if (showLoading) {
      setLoading(true);
    }
    setError(null);
    
    try {
      const token = localStorage.getItem('access_token');
      // Obtener más reservas (hasta 500) para ver todas las reservas incluyendo las del chatbot
      const response = await fetch('http://localhost:8000/api/v1/assignments?limit=500', {
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        }
      });

      if (!response.ok) {
        throw new Error('Error al cargar las reservas');
      }

      const data = await response.json();
      
      // Transform data to match our interface
      let transformedReservations: Reservation[] = data.map((item: any) => ({
        id: item.id,
        space_id: item.room_id || item.space_id,
        space_name: item.space_name || item.room_name || `Espacio ${item.room_id || item.space_id}`,
        space_type: item.space_type || 'Aula',
        space_capacity: item.room_capacity || item.space_capacity || item.capacidad || 0,
        fecha_inicio: item.fecha || item.fecha_inicio,
        fecha_fin: item.fecha_fin || item.fecha,
        estado: item.estado || 'activo',
        tipo: item.tipo || 'manual',  // Tipo de reserva
        notas: item.notas || item.proposito || '',
        created_by: item.created_by || 'Usuario',
        created_at: item.created_at || new Date().toISOString(),
        usuario_id: item.usuario_id
      }));

      // Usuario normal: solo ver sus propias reservas
      // Comparar convirtiendo ambos a string para evitar type mismatch
      if (!isAdmin && currentUser?.id) {
        const userIdStr = String(currentUser.id);
        transformedReservations = transformedReservations.filter(res => {
          const resUserIdStr = String(res.usuario_id);
          return resUserIdStr === userIdStr;
        });
      }

      setReservations(transformedReservations);
    } catch (err: any) {
      console.error('Error fetching reservations:', err);
      setError(err.message || 'Error al cargar las reservas');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchReservations();
  }, []);

  // Export reservations to Excel
  const handleExportReservations = async () => {
    setExportLoading(true);
    setError(null);
    try {
      const token = localStorage.getItem('access_token');
      
      // Verificar que existe el token
      if (!token) {
        throw new Error('No hay sesión activa. Por favor, inicia sesión nuevamente.');
      }
      
      // Construir body con filtros aplicados
      const exportFilters: any = {};
      
      if (filterStatus !== 'all') {
        exportFilters.estado = filterStatus;
      }
      
      if (filterDateFrom) {
        exportFilters.fecha_inicio = new Date(filterDateFrom).toISOString();
      }
      
      if (filterDateTo) {
        exportFilters.fecha_fin = new Date(filterDateTo).toISOString();
      }
      
      console.log('Exportando con token:', token ? 'Token presente' : 'Sin token');
      console.log('Filtros:', exportFilters);
      
      const response = await fetch('http://localhost:8000/api/v1/assignments/export', {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify(exportFilters)
      });

      if (response.status === 401) {
        throw new Error('Sesión expirada. Por favor, cierra sesión e inicia sesión nuevamente.');
      }

      if (!response.ok) {
        const errorData = await response.json().catch(() => null);
        throw new Error(errorData?.detail || 'Error al exportar las reservas');
      }

      // Obtener el blob del archivo Excel
      const blob = await response.blob();
      
      // Obtener el nombre del archivo del header Content-Disposition o usar uno por defecto
      const contentDisposition = response.headers.get('Content-Disposition');
      let filename = 'reservas.xlsx';
      if (contentDisposition) {
        const filenameMatch = contentDisposition.match(/filename="?(.+)"?/);
        if (filenameMatch) {
          filename = filenameMatch[1];
        }
      }
      
      // Crear un enlace temporal para descargar el archivo
      const url = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      
      // Limpiar
      document.body.removeChild(link);
      window.URL.revokeObjectURL(url);
      
    } catch (err: any) {
      console.error('Error exporting reservations:', err);
      setError(err.message || 'Error al exportar las reservas');
    } finally {
      setExportLoading(false);
    }
  };

  // Filter reservations
  const filteredReservations = reservations.filter(res => {
    // Status filter (considerar activo y activa como equivalentes)
    if (filterStatus !== 'all') {
      // Normalizar: activo/activa se consideran iguales
      const normalizedEstado = res.estado === 'activo' ? 'activa' : res.estado;
      const normalizedFilter = filterStatus === 'activo' ? 'activa' : filterStatus;
      if (normalizedEstado !== normalizedFilter) return false;
    }
    
    // Date filters
    if (filterDateFrom && new Date(res.fecha_inicio) < new Date(filterDateFrom)) return false;
    if (filterDateTo && new Date(res.fecha_fin) > new Date(filterDateTo)) return false;
    
    // Search query - buscar en múltiples campos incluyendo ID y tipo de reserva
    if (searchQuery) {
      const query = searchQuery.toLowerCase().trim();
      const idMatch = String(res.id).includes(query);
      const spaceMatch = res.space_name.toLowerCase().includes(query);
      const notesMatch = res.notas.toLowerCase().includes(query);
      const spaceTypeMatch = res.space_type.toLowerCase().includes(query);
      const statusMatch = res.estado.toLowerCase().includes(query);
      const reservationTypeMatch = res.tipo.toLowerCase().includes(query);  // Buscar por tipo: chatbot, manual, etc.
      
      return idMatch || spaceMatch || notesMatch || spaceTypeMatch || statusMatch || reservationTypeMatch;
    }
    
    return true;
  });

  // Ordenar por fecha de creación más reciente primero
  const sortedReservations = [...filteredReservations].sort((a, b) => {
    // Primero por created_at (más reciente primero)
    const dateA = new Date(a.created_at).getTime();
    const dateB = new Date(b.created_at).getTime();
    return dateB - dateA;
  });

  // Pagination
  const totalPages = Math.ceil(sortedReservations.length / itemsPerPage);
  const paginatedReservations = sortedReservations.slice(
    (currentPage - 1) * itemsPerPage,
    currentPage * itemsPerPage
  );

  // Cancel reservation (usuarios normales)
  const handleCancelReservation = async (id: number) => {
    setActionLoading(true);
    try {
      const token = localStorage.getItem('access_token');
      const response = await fetch(`http://localhost:8000/api/v1/assignments/${id}/cancel`, {
        method: 'PATCH',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        }
      });

      if (!response.ok) {
        throw new Error('Error al cancelar la reserva');
      }

      // Actualizar estado local inmediatamente
      setReservations(prevReservations => 
        prevReservations.map(r => r.id === id ? { ...r, estado: 'cancelado' } : r)
      );

      // Close modal
      setShowDeleteConfirm(false);
      setSelectedReservation(null);
      
      // Show success message
      setSuccessMessage('✅ Reserva cancelada exitosamente');
    } catch (err: any) {
      setError(err.message);
      fetchReservations(false);
    } finally {
      setActionLoading(false);
    }
  };

  // Delete reservation (solo admin)
  const handleDeleteReservation = async (id: number) => {
    setActionLoading(true);
    try {
      const token = localStorage.getItem('access_token');
      const response = await fetch(`http://localhost:8000/api/v1/assignments/${id}`, {
        method: 'DELETE',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        }
      });

      if (!response.ok) {
        const errorData = await response.json().catch(() => null);
        throw new Error(errorData?.detail || 'Error al eliminar la reserva');
      }

      // Actualizar estado local inmediatamente - remover la reserva del array
      setReservations(prevReservations => {
        const newReservations = prevReservations.filter(r => r.id !== id);
        console.log(`Eliminando reserva ${id}. Antes: ${prevReservations.length}, Después: ${newReservations.length}`);
        return newReservations;
      });

      // Close modal
      setShowDeleteConfirm(false);
      setSelectedReservation(null);
      
      // Show success message
      setSuccessMessage('✅ Reserva eliminada exitosamente');
      
      // NO hacer fetch inmediato - la actualización local es suficiente
      // El usuario puede presionar "Actualizar" si quiere sincronizar
    } catch (err: any) {
      setError(err.message);
      // Si hay error, refrescar para obtener estado real
      fetchReservations(false);
    } finally {
      setActionLoading(false);
    }
  };

  // Aprobar reserva pendiente (solo admin)
  const handleAprobarReserva = async (id: number) => {
    setActionLoading(true);
    setError(null);
    try {
      const token = localStorage.getItem('access_token');
      const response = await fetch(`http://localhost:8000/api/v1/assignments/${id}/aprobar`, {
        method: 'PATCH',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        }
      });

      if (!response.ok) {
        const errorData = await response.json().catch(() => null);
        throw new Error(errorData?.detail || 'Error al aprobar la reserva');
      }

      const data = await response.json();

      // Actualizar estado local inmediatamente - cambiar a activa
      setReservations(prevReservations => 
        prevReservations.map(r => r.id === id ? { ...r, estado: 'activa' } : r)
      );
      
      // Emitir notificación local de éxito para el admin
      realtimeNotificationService.addNotification({
        type: 'success',
        title: '✅ Reserva Aprobada',
        message: `Has aprobado la reserva en "${data.space_name || 'espacio'}"`,
        data: {
          reservationId: id,
          spaceName: data.space_name,
          estado: 'activa'
        }
      });
      
      // Show success message
      setSuccessMessage('✅ Reserva aprobada exitosamente. La reserva ahora está activa.');
    } catch (err: any) {
      console.error('Error al aprobar:', err);
      setError(err.message);
      fetchReservations(false);
    } finally {
      setActionLoading(false);
    }
  };

  // Rechazar reserva pendiente (solo admin)
  const handleRechazarReserva = async (id: number) => {
    setActionLoading(true);
    setError(null);
    const reservationToReject = selectedReservation;
    try {
      const token = localStorage.getItem('access_token');
      const response = await fetch(`http://localhost:8000/api/v1/assignments/${id}/rechazar`, {
        method: 'PATCH',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json'
        }
      });

      if (!response.ok) {
        const errorData = await response.json().catch(() => null);
        throw new Error(errorData?.detail || 'Error al rechazar la reserva');
      }

      // Actualizar estado local inmediatamente - cambiar a rechazado
      setReservations(prevReservations => 
        prevReservations.map(r => r.id === id ? { ...r, estado: 'rechazado' } : r)
      );

      // Emitir notificación local de éxito para el admin
      realtimeNotificationService.addNotification({
        type: 'warning',
        title: '❌ Reserva Rechazada',
        message: `Has rechazado la reserva en "${reservationToReject?.space_name || 'espacio'}"`,
        data: {
          reservationId: id,
          spaceName: reservationToReject?.space_name,
          estado: 'rechazado'
        }
      });

      // Close modal
      setShowRejectConfirm(false);
      setSelectedReservation(null);
      
      // Show success message
      setSuccessMessage('✅ Reserva rechazada exitosamente.');
    } catch (err: any) {
      console.error('Error al rechazar:', err);
      setError(err.message);
      fetchReservations(false);
    } finally {
      setActionLoading(false);
    }
  };

  // Format date
  const formatDate = (dateStr: string) => {
    if (!dateStr) return 'N/A';
    try {
      return new Date(dateStr).toLocaleDateString('es-ES', {
        weekday: 'short',
        year: 'numeric',
        month: 'short',
        day: 'numeric'
      });
    } catch {
      return dateStr;
    }
  };

  const formatTime = (dateStr: string) => {
    if (!dateStr) return '';
    try {
      return new Date(dateStr).toLocaleTimeString('es-ES', {
        hour: '2-digit',
        minute: '2-digit'
      });
    } catch {
      return '';
    }
  };

  // Status badge - Colores UCC
  const getStatusBadge = (status: string) => {
    const statusConfig: Record<string, { color: string; icon: React.ReactNode; label: string }> = {
      activa: { color: 'bg-[#80ba27]/10 text-[#80ba27]', icon: <CheckCircle className="h-3 w-3" />, label: 'Activa' },
      activo: { color: 'bg-[#80ba27]/10 text-[#80ba27]', icon: <CheckCircle className="h-3 w-3" />, label: 'Activa' },
      pendiente: { color: 'bg-[#cad400]/20 text-[#5f5e5e]', icon: <AlertCircle className="h-3 w-3" />, label: 'Pendiente' },
      cancelado: { color: 'bg-red-100 text-red-700', icon: <XCircle className="h-3 w-3" />, label: 'Cancelada' },
      rechazado: { color: 'bg-red-100 text-red-700', icon: <XCircle className="h-3 w-3" />, label: 'Rechazada' },
      completado: { color: 'bg-[#00acc9]/10 text-[#00acc9]', icon: <CheckCircle className="h-3 w-3" />, label: 'Completada' },
    };

    const config = statusConfig[status] || statusConfig.pendiente;

    return (
      <span className={`inline-flex items-center gap-1 px-2 py-1 rounded-full text-xs font-medium ${config.color}`}>
        {config.icon}
        {config.label}
      </span>
    );
  };

  // Statistics - usar useMemo para asegurar que se recalculen cuando cambian las reservaciones
  const stats = useMemo(() => ({
    total: reservations.length,
    active: reservations.filter(r => r.estado === 'activo' || r.estado === 'activa').length,
    pending: reservations.filter(r => r.estado === 'pendiente').length,
    cancelled: reservations.filter(r => r.estado === 'cancelado' || r.estado === 'rechazado').length,
  }), [reservations]);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className={`rounded-xl p-6 shadow-sm border transition-colors ${
        isDark ? 'bg-slate-800 border-slate-700' : 'bg-white border-slate-200'
      }`}>
        <div className="flex items-center justify-between">
          <div>
            <h2 className={`text-2xl font-bold flex items-center gap-3 ${isDark ? 'text-slate-100' : 'text-[#132740]'}`}>
              <Calendar className="h-8 w-8 text-[#00acc9]" />
              Mis Reservas
            </h2>
            <p className={`mt-1 ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>
              Gestiona y visualiza todas tus reservas de espacios
            </p>
          </div>
          <button
            onClick={fetchReservations}
            className="inline-flex items-center px-4 py-2 rounded-lg font-medium bg-[#00acc9] hover:bg-[#00acc9]/90 text-white transition-colors"
          >
            <RefreshCw className={`h-4 w-4 mr-2 ${loading ? 'animate-spin' : ''}`} />
            Actualizar
          </button>
        </div>

        {/* Stats */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mt-6" key={`stats-${stats.total}-${stats.active}-${stats.pending}-${stats.cancelled}`}>
          <div className={`rounded-lg p-4 text-center border transition-all duration-300 ${
            isDark ? 'bg-slate-700/50 border-slate-600' : 'bg-[#132740]/5 border-[#132740]/20'
          }`}>
            <span className={`block text-3xl font-bold ${isDark ? 'text-slate-100' : 'text-[#132740]'}`}>{stats.total}</span>
            <span className={`text-sm ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>Total</span>
          </div>
          <div className="bg-[#80ba27]/10 rounded-lg p-4 text-center border border-[#80ba27]/30 transition-all duration-300">
            <span className="block text-3xl font-bold text-[#80ba27]">{stats.active}</span>
            <span className="text-sm text-[#80ba27]">Activas</span>
          </div>
          <div className="bg-[#cad400]/10 rounded-lg p-4 text-center border border-[#cad400]/30 transition-all duration-300">
            <span className={`block text-3xl font-bold ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>{stats.pending}</span>
            <span className={`text-sm ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>Pendientes</span>
          </div>
          <div className="bg-[#00acc9]/10 rounded-lg p-4 text-center border border-[#00acc9]/30 transition-all duration-300">
            <span className="block text-3xl font-bold text-[#00acc9]">{stats.cancelled}</span>
            <span className="text-sm text-[#00acc9]">Canceladas</span>
          </div>
        </div>
      </div>

      {/* Filters */}
      <div className={`rounded-xl p-4 shadow-sm border transition-colors ${
        isDark ? 'bg-slate-800 border-slate-700' : 'bg-white border-slate-200'
      }`}>
        <div className="flex items-center justify-between mb-4">
          <div className="flex items-center gap-2">
            <Filter className="h-5 w-5 text-[#00acc9]" />
            <h3 className={`font-medium ${isDark ? 'text-slate-100' : 'text-[#132740]'}`}>Filtros</h3>
          </div>
          
          <div className="flex items-center gap-2">
            {/* Refresh Button */}
            <button
              onClick={() => fetchReservations(true)}
              disabled={loading}
              className="inline-flex items-center px-4 py-2 rounded-lg font-medium bg-[#132740] hover:bg-[#132740]/90 text-white disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
              title="Actualizar lista de reservas"
            >
              <RefreshCw className={`h-4 w-4 mr-2 ${loading ? 'animate-spin' : ''}`} />
              {loading ? 'Cargando...' : 'Actualizar'}
            </button>
            
            {/* Export Button */}
            <button
              onClick={handleExportReservations}
              disabled={exportLoading || filteredReservations.length === 0}
              className="inline-flex items-center px-4 py-2 rounded-lg font-medium bg-[#80ba27] hover:bg-[#80ba27]/90 text-white disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
            >
              <Download className={`h-4 w-4 mr-2 ${exportLoading ? 'animate-bounce' : ''}`} />
              {exportLoading ? 'Exportando...' : 'Exportar a Excel'}
            </button>
          </div>
        </div>
        
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-4">
          {/* Search */}
          <div className="lg:col-span-2">
            <div className="relative">
              <Search className={`absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 ${isDark ? 'text-slate-500' : 'text-[#5f5e5e]'}`} />
              <input
                type="text"
                placeholder="Buscar por espacio o notas..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                className={`w-full pl-10 pr-4 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-[#00acc9] ${
                  isDark 
                    ? 'bg-slate-700 border-slate-600 text-slate-200 placeholder-slate-400' 
                    : 'bg-white border-slate-300 text-[#132740]'
                }`}
              />
            </div>
          </div>

          {/* Status */}
          <div>
            <select
              value={filterStatus}
              onChange={(e) => setFilterStatus(e.target.value)}
              className={`w-full px-3 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-[#00acc9] ${
                isDark 
                  ? 'bg-slate-700 border-slate-600 text-slate-200' 
                  : 'bg-white border-slate-300 text-[#132740]'
              }`}
            >
              <option value="all">Todos los estados</option>
              <option value="activo">Activas</option>
              <option value="pendiente">Pendientes</option>
              <option value="cancelado">Canceladas</option>
              <option value="rechazado">Rechazadas</option>
              <option value="completado">Completadas</option>
            </select>
          </div>

          {/* Date From */}
          <div>
            <input
              type="date"
              value={filterDateFrom}
              onChange={(e) => setFilterDateFrom(e.target.value)}
              className={`w-full px-3 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-[#00acc9] ${
                isDark 
                  ? 'bg-slate-700 border-slate-600 text-slate-200' 
                  : 'bg-white border-slate-300 text-[#132740]'
              }`}
              placeholder="Desde"
            />
          </div>

          {/* Date To */}
          <div>
            <input
              type="date"
              value={filterDateTo}
              onChange={(e) => setFilterDateTo(e.target.value)}
              className={`w-full px-3 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-[#00acc9] ${
                isDark 
                  ? 'bg-slate-700 border-slate-600 text-slate-200' 
                  : 'bg-white border-slate-300 text-[#132740]'
              }`}
              placeholder="Hasta"
            />
          </div>
        </div>
      </div>

      {/* Error */}
      {error && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-4">
          <p className="text-red-600">{error}</p>
        </div>
      )}

      {/* Success Message */}
      {successMessage && (
        <div className="bg-[#80ba27]/10 border border-[#80ba27]/30 rounded-lg p-4 flex items-center gap-2 animate-pulse">
          <CheckCircle className="h-5 w-5 text-[#80ba27]" />
          <p className="text-[#80ba27] font-medium">{successMessage}</p>
        </div>
      )}

      {/* Reservations List */}
      <div className={`rounded-lg border overflow-hidden transition-colors ${
        isDark ? 'bg-slate-800 border-slate-700' : 'bg-white border-slate-200'
      }`}>
        {loading ? (
          <div className="p-8 text-center">
            <RefreshCw className="h-8 w-8 animate-spin mx-auto text-[#00acc9] mb-4" />
            <p className={isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}>Cargando reservas...</p>
          </div>
        ) : filteredReservations.length === 0 ? (
          <div className="p-8 text-center">
            <Calendar className={`h-16 w-16 mx-auto mb-4 ${isDark ? 'text-slate-600' : 'text-slate-300'}`} />
            <h3 className={`text-lg font-medium mb-2 ${isDark ? 'text-slate-200' : 'text-[#132740]'}`}>
              No hay reservas
            </h3>
            <p className={isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}>
              {searchQuery || filterStatus !== 'all' 
                ? 'No se encontraron reservas con los filtros aplicados'
                : 'Aún no tienes reservas. ¡Usa el Asistente IA para crear una!'}
            </p>
          </div>
        ) : (
          <>
            {/* Table */}
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead className={isDark ? 'bg-slate-700' : 'bg-[#132740]'}>
                  <tr>
                    <th className="px-4 py-3 text-left text-xs font-semibold text-white uppercase">
                      Espacio
                    </th>
                    <th className="px-4 py-3 text-left text-xs font-semibold text-white uppercase">
                      Fecha y Hora
                    </th>
                    <th className="px-4 py-3 text-left text-xs font-semibold text-white uppercase">
                      Estado
                    </th>
                    <th className="px-4 py-3 text-left text-xs font-semibold text-white uppercase">
                      Notas
                    </th>
                    <th className="px-4 py-3 text-right text-xs font-semibold text-white uppercase">
                      Acciones
                    </th>
                  </tr>
                </thead>
                <tbody className={`divide-y ${isDark ? 'divide-slate-700' : 'divide-slate-200'}`}>
                  {paginatedReservations.map((reservation) => (
                    <tr key={reservation.id} className={isDark ? 'hover:bg-slate-700/50' : 'hover:bg-slate-50'}>
                      <td className="px-4 py-4">
                        <div className="flex items-center gap-3">
                          <div className="w-10 h-10 rounded-lg bg-[#00acc9]/10 flex items-center justify-center">
                            <Building2 className="h-5 w-5 text-[#00acc9]" />
                          </div>
                          <div>
                            <p className={`font-medium ${isDark ? 'text-slate-200' : 'text-[#132740]'}`}>
                              {reservation.space_name}
                            </p>
                            <p className={`text-xs flex items-center gap-1 ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>
                              <Users className="h-3 w-3" />
                              {reservation.space_capacity > 0 ? `Cap: ${reservation.space_capacity}` : 'Capacidad no especificada'} • {reservation.space_type}
                            </p>
                          </div>
                        </div>
                      </td>
                      <td className="px-4 py-4">
                        <div>
                          <p className={`text-sm flex items-center gap-1 ${isDark ? 'text-slate-200' : 'text-[#132740]'}`}>
                            <Calendar className={`h-4 w-4 ${isDark ? 'text-slate-500' : 'text-[#5f5e5e]'}`} />
                            {formatDate(reservation.fecha_inicio)}
                          </p>
                          <p className={`text-xs flex items-center gap-1 mt-1 ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>
                            <Clock className="h-3 w-3" />
                            {formatTime(reservation.fecha_inicio)} - {formatTime(reservation.fecha_fin)}
                          </p>
                        </div>
                      </td>
                      <td className="px-4 py-4">
                        {getStatusBadge(reservation.estado)}
                      </td>
                      <td className="px-4 py-4">
                        <p className={`text-sm truncate max-w-[200px] ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>
                          {reservation.notas || '-'}
                        </p>
                      </td>
                      <td className="px-4 py-4 text-right">
                        <div className="flex items-center justify-end gap-2">
                          <button
                            onClick={() => {
                              setSelectedReservation(reservation);
                              setShowDetailModal(true);
                            }}
                            className={`p-2 rounded-lg ${isDark ? 'hover:bg-slate-600 text-slate-400' : 'hover:bg-slate-100 text-[#5f5e5e]'}`}
                            title="Ver detalles"
                          >
                            <Eye className="h-4 w-4" />
                          </button>
                          
                          {/* Admin: Botones de aprobar/rechazar para reservas pendientes */}
                          {isAdmin && reservation.estado === 'pendiente' && (
                            <>
                              <button
                                onClick={() => handleAprobarReserva(reservation.id)}
                                disabled={actionLoading}
                                className="p-2 rounded-lg hover:bg-[#80ba27]/10 text-[#80ba27] disabled:opacity-50 disabled:cursor-not-allowed"
                                title="Aprobar reserva"
                              >
                                <Check className="h-4 w-4" />
                              </button>
                              <button
                                onClick={() => {
                                  setSelectedReservation(reservation);
                                  setShowRejectConfirm(true);
                                }}
                                disabled={actionLoading}
                                className="p-2 rounded-lg hover:bg-red-100 text-red-600 disabled:opacity-50 disabled:cursor-not-allowed"
                                title="Rechazar reserva"
                              >
                                <X className="h-4 w-4" />
                              </button>
                            </>
                          )}
                          
                          {/* Admin puede eliminar cualquier reserva activa/cancelada, usuarios normales solo cancelar sus propias activas */}
                          {!isAdmin && reservation.estado === 'activo' && (
                            <button
                              onClick={() => {
                                setSelectedReservation(reservation);
                                setShowDeleteConfirm(true);
                              }}
                              className="p-2 rounded-lg hover:bg-red-100 text-red-600"
                              title="Cancelar reserva"
                            >
                              <Trash2 className="h-4 w-4" />
                            </button>
                          )}
                          
                          {isAdmin && reservation.estado !== 'pendiente' && (
                            <button
                              onClick={() => {
                                setSelectedReservation(reservation);
                                setShowDeleteConfirm(true);
                              }}
                              className="p-2 rounded-lg hover:bg-red-100 text-red-600"
                              title="Eliminar reserva"
                            >
                              <Trash2 className="h-4 w-4" />
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Pagination */}
            {totalPages > 1 && (
              <div className={`px-4 py-3 border-t flex items-center justify-between ${
                isDark ? 'border-slate-700' : 'border-slate-200'
              }`}>
                <p className={`text-sm ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>
                  Mostrando {(currentPage - 1) * itemsPerPage + 1} - {Math.min(currentPage * itemsPerPage, filteredReservations.length)} de {filteredReservations.length}
                </p>
                <div className="flex items-center gap-2">
                  <button
                    onClick={() => setCurrentPage(p => Math.max(1, p - 1))}
                    disabled={currentPage === 1}
                    className={`p-2 rounded-lg disabled:opacity-50 disabled:cursor-not-allowed ${
                      isDark ? 'hover:bg-slate-700 text-slate-300' : 'hover:bg-slate-100 text-[#132740]'
                    }`}
                  >
                    <ChevronLeft className="h-5 w-5" />
                  </button>
                  <span className={`text-sm ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>
                    {currentPage} / {totalPages}
                  </span>
                  <button
                    onClick={() => setCurrentPage(p => Math.min(totalPages, p + 1))}
                    disabled={currentPage === totalPages}
                    className={`p-2 rounded-lg disabled:opacity-50 disabled:cursor-not-allowed ${
                      isDark ? 'hover:bg-slate-700 text-slate-300' : 'hover:bg-slate-100 text-[#132740]'
                    }`}
                  >
                    <ChevronRight className="h-5 w-5" />
                  </button>
                </div>
              </div>
            )}
          </>
        )}
      </div>

      {/* Detail Modal */}
      {showDetailModal && selectedReservation && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <div className={`rounded-lg max-w-lg w-full shadow-xl ${isDark ? 'bg-slate-800' : 'bg-white'}`}>
            <div className="p-6 border-b border-slate-200 bg-[#132740] rounded-t-lg">
              <h3 className="text-lg font-semibold text-white">
                Detalles de la Reserva
              </h3>
            </div>
            <div className="p-6 space-y-4">
              <div className={`flex items-center gap-4 p-4 rounded-lg ${isDark ? 'bg-slate-700' : 'bg-slate-50'}`}>
                <div className="w-14 h-14 rounded-lg bg-[#00acc9]/10 flex items-center justify-center">
                  <Building2 className="h-7 w-7 text-[#00acc9]" />
                </div>
                <div>
                  <h4 className={`font-semibold text-lg ${isDark ? 'text-slate-100' : 'text-[#132740]'}`}>
                    {selectedReservation.space_name}
                  </h4>
                  <p className={`text-sm ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>
                    {selectedReservation.space_type} • Capacidad: {selectedReservation.space_capacity}
                  </p>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className={`text-xs ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>Fecha inicio</label>
                  <p className={`font-medium ${isDark ? 'text-slate-200' : 'text-[#132740]'}`}>
                    {formatDate(selectedReservation.fecha_inicio)}
                  </p>
                  <p className={`text-sm ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>{formatTime(selectedReservation.fecha_inicio)}</p>
                </div>
                <div>
                  <label className={`text-xs ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>Fecha fin</label>
                  <p className={`font-medium ${isDark ? 'text-slate-200' : 'text-[#132740]'}`}>
                    {formatDate(selectedReservation.fecha_fin)}
                  </p>
                  <p className={`text-sm ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>{formatTime(selectedReservation.fecha_fin)}</p>
                </div>
              </div>

              <div>
                <label className={`text-xs ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>Estado</label>
                <div className="mt-1">{getStatusBadge(selectedReservation.estado)}</div>
              </div>

              {selectedReservation.notas && (
                <div>
                  <label className={`text-xs ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>Notas</label>
                  <p className={`mt-1 p-3 rounded-lg ${isDark ? 'text-slate-200 bg-slate-700' : 'text-[#132740] bg-slate-50'}`}>
                    {selectedReservation.notas}
                  </p>
                </div>
              )}

              <div className={`text-xs pt-2 border-t ${isDark ? 'text-slate-400 border-slate-700' : 'text-[#5f5e5e] border-slate-200'}`}>
                ID: #{selectedReservation.id} • Creada el {formatDate(selectedReservation.created_at)}
              </div>
            </div>
            <div className={`p-4 border-t flex justify-end gap-3 ${isDark ? 'border-slate-700' : 'border-slate-200'}`}>
              <Button variant="secondary" onClick={() => setShowDetailModal(false)}>
                Cerrar
              </Button>
              {/* Admin puede eliminar cualquier reserva, usuarios normales solo cancelar activas */}
              {(isAdmin || selectedReservation.estado === 'activo') && (
                <Button
                  variant="danger"
                  onClick={() => {
                    setShowDetailModal(false);
                    setShowDeleteConfirm(true);
                  }}
                >
                  {isAdmin ? 'Eliminar Reserva' : 'Cancelar Reserva'}
                </Button>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Delete/Cancel Confirmation Modal */}
      {showDeleteConfirm && selectedReservation && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <div className={`rounded-lg max-w-md w-full shadow-xl p-6 ${isDark ? 'bg-slate-800' : 'bg-white'}`}>
            <div className="text-center">
              <div className="w-16 h-16 rounded-full bg-red-100 flex items-center justify-center mx-auto mb-4">
                <AlertCircle className="h-8 w-8 text-red-600" />
              </div>
              <h3 className={`text-lg font-semibold mb-2 ${isDark ? 'text-slate-100' : 'text-[#132740]'}`}>
                {isAdmin ? '¿Eliminar esta reserva?' : '¿Cancelar esta reserva?'}
              </h3>
              <p className={`mb-6 ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>
                Estás a punto de {isAdmin ? 'eliminar permanentemente' : 'cancelar'} la reserva de <strong>{selectedReservation.space_name}</strong>
                {selectedReservation.estado !== 'activo' && ` (Estado: ${selectedReservation.estado})`}.
                {isAdmin ? ' Esta acción no se puede deshacer y borrará la reserva de la base de datos.' : ' El estado cambiará a "Cancelada".'}
              </p>
            </div>
            <div className="flex gap-3">
              <button
                className={`flex-1 px-4 py-2 rounded-md font-medium disabled:opacity-50 ${
                  isDark ? 'bg-slate-700 hover:bg-slate-600 text-slate-200' : 'bg-slate-200 hover:bg-slate-300 text-[#132740]'
                }`}
                onClick={() => {
                  setShowDeleteConfirm(false);
                  setSelectedReservation(null);
                }}
                disabled={actionLoading}
              >
                No, mantener
              </button>
              <button
                className="flex-1 px-4 py-2 rounded-md font-medium bg-red-600 hover:bg-red-700 text-white disabled:opacity-50"
                onClick={() => {
                  if (isAdmin) {
                    handleDeleteReservation(selectedReservation.id);
                  } else {
                    handleCancelReservation(selectedReservation.id);
                  }
                }}
                disabled={actionLoading}
              >
                {actionLoading ? (isAdmin ? 'Eliminando...' : 'Cancelando...') : (isAdmin ? 'Sí, eliminar' : 'Sí, cancelar')}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Reject Confirmation Modal */}
      {showRejectConfirm && selectedReservation && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <div className={`rounded-lg max-w-md w-full shadow-xl p-6 ${isDark ? 'bg-slate-800' : 'bg-white'}`}>
            <div className="text-center">
              <div className="w-16 h-16 rounded-full bg-orange-100 flex items-center justify-center mx-auto mb-4">
                <XCircle className="h-8 w-8 text-orange-600" />
              </div>
              <h3 className={`text-lg font-semibold mb-2 ${isDark ? 'text-slate-100' : 'text-[#132740]'}`}>
                ¿Rechazar esta reserva?
              </h3>
              <p className={`mb-6 ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>
                Estás a punto de rechazar la reserva de <strong>{selectedReservation.space_name}</strong>.
                La reserva cambiará a estado "Rechazada" y el usuario será notificado.
                Esta acción no se puede deshacer.
              </p>
            </div>
            <div className="flex gap-3">
              <button
                className={`flex-1 px-4 py-2 rounded-md font-medium disabled:opacity-50 ${
                  isDark ? 'bg-slate-700 hover:bg-slate-600 text-slate-200' : 'bg-slate-200 hover:bg-slate-300 text-[#132740]'
                }`}
                onClick={() => {
                  setShowRejectConfirm(false);
                  setSelectedReservation(null);
                }}
                disabled={actionLoading}
              >
                Cancelar
              </button>
              <button
                className="flex-1 px-4 py-2 rounded-md font-medium bg-orange-600 hover:bg-orange-700 text-white disabled:opacity-50"
                onClick={() => handleRechazarReserva(selectedReservation.id)}
                disabled={actionLoading}
              >
                {actionLoading ? 'Rechazando...' : 'Sí, rechazar'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default Reservations;
