import React, { createContext, useContext, useEffect, useState } from 'react';
import authService from '../services/authService';
import { User } from '../types';

interface AuthContextType {
  currentUser: User | null;
  loading: boolean;
  register: (name: string, email: string, password: string) => Promise<void>;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
  error: string | null;
  updateUserRole: (userId: string, newRole: 'admin' | 'user') => Promise<void>;
  updateUserPhoto: (userId: string, photoUrl: string) => Promise<void>;
  getAllUsers: () => Promise<User[]>;
  deleteUser: (userId: string) => Promise<void>;
  usersLoading: boolean;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [currentUser, setCurrentUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [usersLoading, setUsersLoading] = useState(false);

  useEffect(() => {
    // Check if a user is already logged in
    const checkAuth = async () => {
      const token = authService.getAccessToken();
      if (token) {
        try {
          const profile = await authService.getProfile();
          const user: User = {
            id: profile.id.toString(),
            email: profile.email,
            password: '', // Not stored on frontend
            name: profile.nombre_completo || profile.username,
            role: profile.rol === 'admin' ? 'admin' : 'user',
            createdAt: profile.created_at,
          };
          setCurrentUser(user);
          localStorage.setItem('currentUser', JSON.stringify(user));
        } catch (err) {
          // Token invalid, clear it
          localStorage.removeItem('access_token');
          localStorage.removeItem('refresh_token');
          localStorage.removeItem('currentUser');
        }
      }
      setLoading(false);
    };
    
    checkAuth();
  }, []);

  const register = async (name: string, email: string, password: string) => {
    setError(null);
    try {
      // Extract username from email (before @)
      const username = email.split('@')[0];
      
      const response = await authService.register({
        username,
        email,
        password,
        nombre_completo: name,
        rol: 'estudiante', // Default role
      });
      
      // Store tokens
      localStorage.setItem('access_token', response.access_token);
      if (response.refresh_token) {
        localStorage.setItem('refresh_token', response.refresh_token);
      }
      
      const user: User = {
        id: response.user.id.toString(),
        email: response.user.email,
        password: '',
        name: response.user.nombre_completo,
        role: response.user.rol === 'admin' ? 'admin' : 'user',
        createdAt: response.user.created_at,
      };
      
      setCurrentUser(user);
      localStorage.setItem('currentUser', JSON.stringify(user));
    } catch (err) {
      setError((err as Error).message);
      throw err;
    }
  };

  const login = async (email: string, password: string) => {
    setError(null);
    try {
      // Extract username from email (before @)
      const username = email.split('@')[0];
      
      const response = await authService.login({ username, password });
      
      const user: User = {
        id: response.user.id.toString(),
        email: response.user.email,
        password: '',
        name: response.user.nombre_completo,
        role: response.user.rol === 'admin' ? 'admin' : 'user',
        createdAt: response.user.created_at,
      };
      
      setCurrentUser(user);
      localStorage.setItem('currentUser', JSON.stringify(user));
    } catch (err) {
      setError((err as Error).message);
      throw err;
    }
  };

  const logout = () => {
    authService.logout();
    setCurrentUser(null);
  };

  const updateUserRole = async (userId: string, newRole: 'admin' | 'user') => {
    if (!currentUser || currentUser.role !== 'admin') {
      throw new Error('Only admins can update user roles');
    }
    try {
      // Map frontend role to backend role
      const backendRole = newRole === 'admin' ? 'admin' : 'estudiante';
      await authService.updateUserRole(parseInt(userId), backendRole);
    } catch (err) {
      throw new Error((err as Error).message);
    }
  };

  const updateUserPhoto = async (userId: string, photoUrl: string) => {
    if (currentUser?.id !== userId && currentUser?.role !== 'admin') {
      throw new Error('Unauthorized to update user photo');
    }
    // TODO: Implement API call to update user photo
    const updatedUser = { ...currentUser, photoUrl } as User;
    setCurrentUser(updatedUser);
    localStorage.setItem('currentUser', JSON.stringify(updatedUser));
  };

  const deleteUser = async (userId: string) => {
    if (currentUser?.role !== 'admin') {
      throw new Error('Only admins can delete users');
    }

    if (userId === currentUser.id) {
      throw new Error('Cannot delete your own account');
    }
    
    try {
      await authService.deleteUser(parseInt(userId));
    } catch (err) {
      throw new Error((err as Error).message);
    }
  };

  const getAllUsers = async (): Promise<User[]> => {
    if (currentUser?.role !== 'admin') {
      return [];
    }
    
    try {
      setUsersLoading(true);
      const usersData = await authService.getAllUsers();
      
      // Map backend users to frontend User type
      return usersData.map(user => ({
        id: user.id.toString(),
        email: user.email,
        password: '',
        name: user.nombre_completo || user.username,
        role: user.rol === 'admin' ? 'admin' : 'user',
        createdAt: user.created_at,
        photoUrl: user.photo_url,
      }));
    } catch (err) {
      console.error('Error fetching users:', err);
      return [];
    } finally {
      setUsersLoading(false);
    }
  };

  const value = {
    currentUser,
    loading,
    register,
    login,
    logout,
    error,
    updateUserRole,
    updateUserPhoto,
    getAllUsers,
    deleteUser,
    usersLoading
  };

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
};