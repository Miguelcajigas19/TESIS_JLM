import { BehaviorSubject, interval, of, Subject, Subscription } from 'rxjs';
import { catchError, switchMap } from 'rxjs/operators';

export interface RealtimeNotification {
  id: string;
  type: 'reservation' | 'info' | 'success' | 'warning' | 'error';
  title: string;
  message: string;
  timestamp: Date;
  read: boolean;
  data?: {
    reservationId?: number;
    spaceName?: string;
    fecha?: string;
    estado?: string;
    for_admins?: boolean;
  };
}

interface WebhookNotification {
  user_id: number;
  title: string;
  message: string;
  type: string;
  data?: {
    reservation_id?: number;
    space_name?: string;
    estado?: string;
    for_admins?: boolean;
  };
  timestamp: string;
}

// Obtener la URL base de la API - detecta automáticamente si estamos en red local
const getApiBaseUrl = (): string => {
  const currentHost = window.location.hostname;
  // Si estamos accediendo desde una IP de red, usar esa misma IP para la API
  if (currentHost !== 'localhost' && currentHost !== '127.0.0.1') {
    return `http://${currentHost}:8000`;
  }
  return 'http://localhost:8000';
};

class RealtimeNotificationService {
  private notifications$ = new BehaviorSubject<RealtimeNotification[]>([]);
  private newNotification$ = new Subject<RealtimeNotification>();
  private unreadCount$ = new BehaviorSubject<number>(0);
  private pollingSubscription: Subscription | null = null;
  private webhookPollingSubscription: Subscription | null = null;
  private lastCheckedReservations: Set<number> = new Set();
  private lastWebhookTimestamp: string | null = null;
  private eventSource: EventSource | null = null;
  private sseRetryCount: number = 0;
  private maxSseRetries: number = 3;
  
  constructor() {
    // Cargar notificaciones guardadas al iniciar
    this.loadFromStorage();
    this.updateUnreadCount();
  }
  
  // Observable para suscribirse a todas las notificaciones
  getNotifications() {
    return this.notifications$.asObservable();
  }
  
  // Observable para el contador de no leídas
  getUnreadCount() {
    return this.unreadCount$.asObservable();
  }
  
  // Observable para nuevas notificaciones (útil para animaciones/sonidos)
  onNewNotification() {
    return this.newNotification$.asObservable();
  }
  
  // Obtener el valor actual del contador
  getCurrentUnreadCount(): number {
    return this.unreadCount$.getValue();
  }
  
  // Actualizar contador de no leídas
  private updateUnreadCount() {
    const count = this.notifications$.getValue().filter(n => !n.read).length;
    this.unreadCount$.next(count);
  }
  
  // Agregar una nueva notificación
  addNotification(notification: Omit<RealtimeNotification, 'id' | 'timestamp' | 'read'>) {
    const newNotification: RealtimeNotification = {
      ...notification,
      id: `notif-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`,
      timestamp: new Date(),
      read: false,
    };
    
    const currentNotifications = this.notifications$.getValue();
    
    // Evitar duplicados basados en reservationId y título
    const isDuplicate = currentNotifications.some(n => 
      n.data?.reservationId === notification.data?.reservationId &&
      n.title === notification.title &&
      (Date.now() - n.timestamp.getTime()) < 60000 // Menos de 1 minuto
    );
    
    if (isDuplicate) {
      return null;
    }
    
    // Mantener solo las últimas 100 notificaciones
    const updatedNotifications = [newNotification, ...currentNotifications].slice(0, 100);
    
    this.notifications$.next(updatedNotifications);
    this.newNotification$.next(newNotification);
    this.updateUnreadCount();
    
    // Guardar en localStorage para persistencia
    this.saveToStorage(updatedNotifications);
    
    return newNotification;
  }
  
  // Notificación específica para reservas
  addReservationNotification(
    type: 'created' | 'approved' | 'rejected' | 'cancelled' | 'pending',
    spaceName: string,
    reservationId: number,
    fecha?: string,
    estado?: string
  ) {
    const messages = {
      created: {
        title: '📅 Nueva Reserva Creada',
        message: `Se ha creado una reserva para "${spaceName}"`,
      },
      approved: {
        title: '✅ Reserva Aprobada',
        message: `Tu reserva en "${spaceName}" ha sido aprobada`,
      },
      rejected: {
        title: '❌ Reserva Rechazada',
        message: `Tu reserva en "${spaceName}" ha sido rechazada`,
      },
      cancelled: {
        title: '🚫 Reserva Cancelada',
        message: `La reserva en "${spaceName}" ha sido cancelada`,
      },
      pending: {
        title: '⏳ Reserva Pendiente',
        message: `Tu reserva en "${spaceName}" está pendiente de aprobación`,
      },
    };
    
    const notifType = type === 'rejected' || type === 'cancelled' ? 'warning' 
                    : type === 'approved' ? 'success' 
                    : 'reservation';
    
    return this.addNotification({
      type: notifType,
      title: messages[type].title,
      message: messages[type].message,
      data: {
        reservationId,
        spaceName,
        fecha,
        estado,
      },
    });
  }
  
  // Marcar notificación como leída
  markAsRead(notificationId: string) {
    const currentNotifications = this.notifications$.getValue();
    const updatedNotifications = currentNotifications.map(n =>
      n.id === notificationId ? { ...n, read: true } : n
    );
    this.notifications$.next(updatedNotifications);
    this.updateUnreadCount();
    this.saveToStorage(updatedNotifications);
  }
  
  // Marcar todas como leídas
  markAllAsRead() {
    const currentNotifications = this.notifications$.getValue();
    const updatedNotifications = currentNotifications.map(n => ({ ...n, read: true }));
    this.notifications$.next(updatedNotifications);
    this.updateUnreadCount();
    this.saveToStorage(updatedNotifications);
  }
  
  // Eliminar una notificación
  removeNotification(notificationId: string) {
    const currentNotifications = this.notifications$.getValue();
    const updatedNotifications = currentNotifications.filter(n => n.id !== notificationId);
    this.notifications$.next(updatedNotifications);
    this.updateUnreadCount();
    this.saveToStorage(updatedNotifications);
  }
  
  // Limpiar todas las notificaciones
  clearAll() {
    this.notifications$.next([]);
    this.updateUnreadCount();
    localStorage.removeItem('realtime_notifications');
  }
  
  // Cargar notificaciones desde localStorage
  private loadFromStorage() {
    try {
      const stored = localStorage.getItem('realtime_notifications');
      if (stored) {
        const notifications = JSON.parse(stored).map((n: any) => ({
          ...n,
          timestamp: new Date(n.timestamp),
        }));
        this.notifications$.next(notifications);
      }
      
      // Cargar IDs de reservas ya verificadas
      const checkedIds = localStorage.getItem('checked_reservation_ids');
      if (checkedIds) {
        this.lastCheckedReservations = new Set(JSON.parse(checkedIds));
      }
      
      // Cargar último timestamp de webhook
      this.lastWebhookTimestamp = localStorage.getItem('last_webhook_timestamp');
    } catch (error) {
      console.error('Error loading notifications from storage:', error);
    }
  }
  
  // Guardar en localStorage
  private saveToStorage(notifications: RealtimeNotification[]) {
    try {
      localStorage.setItem('realtime_notifications', JSON.stringify(notifications));
      localStorage.setItem('checked_reservation_ids', JSON.stringify([...this.lastCheckedReservations]));
      if (this.lastWebhookTimestamp) {
        localStorage.setItem('last_webhook_timestamp', this.lastWebhookTimestamp);
      }
    } catch (error) {
      console.error('Error saving notifications to storage:', error);
    }
  }
  
  // Iniciar polling con RxJS para verificar nuevas notificaciones del webhook
  startPolling(intervalMs: number = 10000) {
    // Detener polling anterior si existe
    this.stopPolling();
    
    // Intentar conectar SSE primero para tiempo real
    this.startSSE();
    
    // Polling como fallback y para sincronización
    this.webhookPollingSubscription = interval(intervalMs).pipe(
      switchMap(() => this.checkWebhookNotifications()),
      catchError(error => {
        console.error('[Notifications] Error in webhook polling:', error);
        return of(null);
      })
    ).subscribe();
    
    // Verificar inmediatamente al iniciar
    this.checkWebhookNotifications();
    
    return this.webhookPollingSubscription;
  }
  
  // Iniciar conexión SSE para notificaciones en tiempo real
  private startSSE() {
    const token = localStorage.getItem('access_token');
    if (!token) {
      console.log('[SSE] No token available, skipping SSE connection');
      return;
    }
    
    // Cerrar conexión anterior si existe
    this.stopSSE();
    
    try {
      const apiUrl = getApiBaseUrl();
      // SSE no puede enviar headers, así que pasamos el token como query param
      const sseUrl = `${apiUrl}/api/v1/notifications/stream?token=${encodeURIComponent(token)}`;
      
      console.log('[SSE] Attempting to connect to real-time notifications...');
      this.eventSource = new EventSource(sseUrl);
      
      this.eventSource.onopen = () => {
        console.log('[SSE] Connected to real-time notifications');
        this.sseRetryCount = 0;
      };
      
      this.eventSource.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data);
          console.log('[SSE] Received notification:', data);
          
          // Procesar notificación recibida via SSE
          if (data.type !== 'ping' && data.type !== 'connected') {
            this.processSSENotification(data);
          }
        } catch (error) {
          console.warn('[SSE] Error parsing message:', error);
        }
      };
      
      this.eventSource.onerror = (error) => {
        console.warn('[SSE] Connection error, falling back to polling:', error);
        this.stopSSE();
        
        // Reintentar conexión después de un tiempo
        if (this.sseRetryCount < this.maxSseRetries) {
          this.sseRetryCount++;
          setTimeout(() => this.startSSE(), 5000 * this.sseRetryCount);
        }
      };
      
    } catch (error) {
      console.warn('[SSE] Failed to create EventSource:', error);
    }
  }
  
  // Detener conexión SSE
  private stopSSE() {
    if (this.eventSource) {
      this.eventSource.close();
      this.eventSource = null;
    }
  }
  
  // Procesar notificación recibida por SSE
  private processSSENotification(data: any) {
    const reservationId = data.data?.reservation_id;
    
    // Evitar duplicados
    if (reservationId && this.lastCheckedReservations.has(reservationId)) {
      const existingNotifs = this.notifications$.getValue();
      const hasSameTitle = existingNotifs.some(n => 
        n.data?.reservationId === reservationId && 
        n.title === data.title
      );
      if (hasSameTitle) return;
    }
    
    // Mapear tipo
    const notifType = data.type === 'warning' ? 'warning'
                    : data.type === 'success' ? 'success'
                    : data.type === 'error' ? 'error'
                    : 'info';
    
    this.addNotification({
      type: notifType,
      title: data.title || 'Notificación',
      message: data.message || '',
      data: {
        reservationId: data.data?.reservation_id,
        spaceName: data.data?.space_name,
        estado: data.data?.estado,
        for_admins: data.data?.for_admins,
      },
    });
    
    if (reservationId) {
      this.lastCheckedReservations.add(reservationId);
    }
  }
  
  // Detener polling y SSE
  stopPolling() {
    if (this.pollingSubscription) {
      this.pollingSubscription.unsubscribe();
      this.pollingSubscription = null;
    }
    if (this.webhookPollingSubscription) {
      this.webhookPollingSubscription.unsubscribe();
      this.webhookPollingSubscription = null;
    }
    // También detener SSE
    this.stopSSE();
  }
  
  // Verificar notificaciones desde el endpoint de webhook
  private async checkWebhookNotifications() {
    try {
      const token = localStorage.getItem('access_token');
      if (!token) return null;
      
      const apiUrl = getApiBaseUrl();
      const response = await fetch(`${apiUrl}/api/v1/notifications/realtime?limit=20`, {
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json',
        },
      });
      
      if (response.ok) {
        const data = await response.json();
        const notifications: WebhookNotification[] = data.notifications || [];
        const isAdmin: boolean = data.is_admin || false;
        
        console.log(`[Notifications] Received ${notifications.length} notifications (isAdmin: ${isAdmin})`);
        
        // Procesar notificaciones del webhook
        notifications.forEach((n: WebhookNotification) => {
          // Solo procesar notificaciones más nuevas que la última verificada
          if (!this.lastWebhookTimestamp || n.timestamp > this.lastWebhookTimestamp) {
            // Para usuarios normales: solo mostrar notificaciones no-admin
            // Para admins: mostrar todas las notificaciones
            const isAdminNotification = n.data?.for_admins === true;
            
            if (isAdmin || !isAdminNotification) {
              this.processWebhookNotification(n);
            }
          }
        });
        
        // Actualizar el último timestamp
        if (notifications.length > 0) {
          this.lastWebhookTimestamp = notifications[0].timestamp;
          this.saveToStorage(this.notifications$.getValue());
        }
        
        return notifications;
      } else {
        console.warn(`[Notifications] API returned status ${response.status}`);
      }
      
      return null;
    } catch (error) {
      console.error('[Notifications] Error checking webhook notifications:', error);
      return null;
    }
  }
  
  // Procesar una notificación del webhook
  private processWebhookNotification(webhookNotif: WebhookNotification) {
    const reservationId = webhookNotif.data?.reservation_id;
    
    // Evitar duplicados
    if (reservationId && this.lastCheckedReservations.has(reservationId)) {
      const existingNotifs = this.notifications$.getValue();
      const hasSameTitle = existingNotifs.some(n => 
        n.data?.reservationId === reservationId && 
        n.title === webhookNotif.title
      );
      if (hasSameTitle) return;
    }
    
    // Mapear tipo de webhook a tipo de notificación local
    const notifType = webhookNotif.type === 'warning' ? 'warning'
                    : webhookNotif.type === 'success' ? 'success'
                    : webhookNotif.type === 'error' ? 'error'
                    : 'info';
    
    this.addNotification({
      type: notifType,
      title: webhookNotif.title,
      message: webhookNotif.message,
      data: {
        reservationId: webhookNotif.data?.reservation_id,
        spaceName: webhookNotif.data?.space_name,
        estado: webhookNotif.data?.estado,
        for_admins: webhookNotif.data?.for_admins,
      },
    });
    
    // Marcar reserva como verificada
    if (reservationId) {
      this.lastCheckedReservations.add(reservationId);
    }
  }
  
  // Notificación manual desde otros componentes
  notifyReservationCreated(spaceName: string, reservationId: number, fecha?: string) {
    this.lastCheckedReservations.add(reservationId);
    return this.addReservationNotification('created', spaceName, reservationId, fecha);
  }
  
  // Notificación para admin cuando se crea una reserva pendiente
  notifyAdminNewPendingReservation(spaceName: string, reservationId: number, fecha?: string) {
    this.lastCheckedReservations.add(reservationId);
    return this.addNotification({
      type: 'info',
      title: '📋 Nueva Solicitud de Reserva',
      message: `Nueva solicitud de reserva para "${spaceName}" pendiente de aprobación.`,
      data: {
        reservationId,
        spaceName,
        fecha,
        estado: 'pendiente',
        for_admins: true,
      },
    });
  }
  
  // Notificación para usuario cuando su reserva es aprobada/rechazada
  notifyUserReservationUpdated(
    type: 'approved' | 'rejected',
    spaceName: string,
    reservationId: number
  ) {
    this.lastCheckedReservations.add(reservationId);
    return this.addReservationNotification(type, spaceName, reservationId);
  }
}

// Singleton instance
const realtimeNotificationService = new RealtimeNotificationService();
export default realtimeNotificationService;
