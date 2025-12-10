import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { Subscription } from 'rxjs';
import realtimeNotificationService, { RealtimeNotification } from '../services/realtimeNotificationService';

interface NotificationContextType {
  notifications: RealtimeNotification[];
  unreadCount: number;
  addNotification: (notification: Omit<RealtimeNotification, 'id' | 'timestamp' | 'read'>) => void;
  markAsRead: (id: string) => void;
  markAllAsRead: () => void;
  removeNotification: (id: string) => void;
  clearAll: () => void;
  notifyReservation: (type: 'created' | 'approved' | 'rejected' | 'cancelled' | 'pending', spaceName: string, reservationId: number, fecha?: string) => void;
}

const NotificationContext = createContext<NotificationContextType | undefined>(undefined);

export const useNotifications = () => {
  const context = useContext(NotificationContext);
  if (context === undefined) {
    throw new Error('useNotifications must be used within a NotificationProvider');
  }
  return context;
};

export const NotificationProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [notifications, setNotifications] = useState<RealtimeNotification[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);

  useEffect(() => {
    // Suscribirse a las notificaciones usando RxJS
    const notificationsSub: Subscription = realtimeNotificationService
      .getNotifications()
      .subscribe(setNotifications);
    
    const unreadSub: Subscription = realtimeNotificationService
      .getUnreadCount()
      .subscribe(setUnreadCount);
    
    // Iniciar polling para verificar nuevas reservas (cada 10 segundos para mejor tiempo real)
    realtimeNotificationService.startPolling(10000); // Cada 10 segundos
    
    // Cleanup
    return () => {
      notificationsSub.unsubscribe();
      unreadSub.unsubscribe();
      realtimeNotificationService.stopPolling();
    };
  }, []);

  const addNotification = useCallback((notification: Omit<RealtimeNotification, 'id' | 'timestamp' | 'read'>) => {
    realtimeNotificationService.addNotification(notification);
  }, []);

  const markAsRead = useCallback((id: string) => {
    realtimeNotificationService.markAsRead(id);
  }, []);

  const markAllAsRead = useCallback(() => {
    realtimeNotificationService.markAllAsRead();
  }, []);

  const removeNotification = useCallback((id: string) => {
    realtimeNotificationService.removeNotification(id);
  }, []);

  const clearAll = useCallback(() => {
    realtimeNotificationService.clearAll();
  }, []);

  const notifyReservation = useCallback((
    type: 'created' | 'approved' | 'rejected' | 'cancelled' | 'pending',
    spaceName: string,
    reservationId: number,
    fecha?: string
  ) => {
    realtimeNotificationService.addReservationNotification(type, spaceName, reservationId, fecha);
  }, []);

  const value = {
    notifications,
    unreadCount,
    addNotification,
    markAsRead,
    markAllAsRead,
    removeNotification,
    clearAll,
    notifyReservation,
  };

  return (
    <NotificationContext.Provider value={value}>
      {children}
    </NotificationContext.Provider>
  );
};
