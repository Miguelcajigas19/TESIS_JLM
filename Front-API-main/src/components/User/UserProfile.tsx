import { RefreshCw, Shield, ShieldAlert, Trash2, Upload, UserCircle, Users } from 'lucide-react';
import React, { useEffect, useState } from 'react';
import { useAuth } from '../../context/AuthContext';
import { useTheme } from '../../context/ThemeContext';
import { User } from '../../types';
import Button from '../common/Button';
import Input from '../common/Input';

const UserProfile: React.FC = () => {
  const { currentUser, logout, updateUserPhoto, getAllUsers, updateUserRole, deleteUser, usersLoading } = useAuth();
  const { theme } = useTheme();
  const isDark = theme === 'dark';
  
  const [name, setName] = useState(currentUser?.name || '');
  const [email, setEmail] = useState(currentUser?.email || '');
  const [currentPassword, setCurrentPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [isEditing, setIsEditing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [photoUrl, setPhotoUrl] = useState(currentUser?.photoUrl || '');
  const [showUserManagement, setShowUserManagement] = useState(false);
  const [users, setUsers] = useState<User[]>([]);
  const [loadingUsers, setLoadingUsers] = useState(false);

  // Cargar usuarios cuando se muestra la sección
  useEffect(() => {
    if (showUserManagement && currentUser?.role === 'admin') {
      loadUsers();
    }
  }, [showUserManagement]);

  const loadUsers = async () => {
    setLoadingUsers(true);
    setError(null);
    try {
      const fetchedUsers = await getAllUsers();
      setUsers(fetchedUsers);
    } catch (err) {
      setError('Error al cargar los usuarios');
      console.error(err);
    } finally {
      setLoadingUsers(false);
    }
  };
  
  const handleUpdateProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    
    try {
      if (currentUser) {
        if (photoUrl !== currentUser.photoUrl) {
          await updateUserPhoto(currentUser.id, photoUrl);
        }
        
        setSuccess('Perfil actualizado exitosamente');
        setIsEditing(false);
        
        // Clear password fields
        setCurrentPassword('');
        setNewPassword('');
        setConfirmPassword('');
      }
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleRoleUpdate = async (userId: string, newRole: 'admin' | 'user') => {
    try {
      setError(null);
      await updateUserRole(userId, newRole);
      setSuccess(`Rol de usuario actualizado exitosamente`);
      // Recargar lista de usuarios
      await loadUsers();
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const handleDeleteUser = async (userId: string, userName: string) => {
    if (window.confirm(`¿Estás seguro de que deseas eliminar la cuenta de ${userName}? Esta acción no se puede deshacer.`)) {
      try {
        setError(null);
        await deleteUser(userId);
        setSuccess('Usuario eliminado exitosamente');
        // Recargar lista de usuarios
        await loadUsers();
      } catch (err) {
        setError((err as Error).message);
      }
    }
  };

  const formatDate = (dateString: string) => {
    return new Date(dateString).toLocaleDateString('es-CO', {
      year: 'numeric',
      month: 'long',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    });
  };
  
  return (
    <div className="max-w-4xl mx-auto space-y-6">
      <div className={`rounded-lg shadow-sm border p-6 ${isDark ? 'bg-slate-800 border-slate-700' : 'bg-white border-slate-200'}`}>
        <div className="flex flex-col items-center pb-6">
          <div className="h-24 w-24 rounded-full overflow-hidden mb-4 relative group">
            {photoUrl ? (
              <img 
                src={photoUrl} 
                alt={currentUser?.name} 
                className="h-full w-full object-cover"
              />
            ) : (
              <div className={`h-full w-full flex items-center justify-center ${isDark ? 'bg-slate-700' : 'bg-slate-100'}`}>
                <UserCircle className={`h-14 w-14 ${isDark ? 'text-slate-400' : 'text-slate-600'}`} />
              </div>
            )}
            {isEditing && (
              <div className="absolute inset-0 bg-black bg-opacity-50 flex items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity">
                <Upload className="h-6 w-6 text-white" />
              </div>
            )}
          </div>
          <h2 className={`text-xl font-semibold ${isDark ? 'text-slate-100' : 'text-slate-800'}`}>
            {currentUser?.name}
          </h2>
          <p className={isDark ? 'text-slate-400' : 'text-slate-500'}>
            {currentUser?.email}
          </p>
          <div className={`mt-2 px-3 py-1 text-sm font-medium rounded-full ${isDark ? 'bg-slate-700 text-slate-200' : 'bg-slate-100 text-slate-700'}`}>
            {currentUser?.role.charAt(0).toUpperCase() + currentUser?.role.slice(1)}
          </div>
          <p className={`mt-2 text-sm ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>
            Miembro desde {formatDate(currentUser?.createdAt || '')}
          </p>
        </div>
        
        {success && (
          <div className="mb-6 bg-emerald-50 text-emerald-700 p-4 rounded-lg">
            {success}
          </div>
        )}
        
        {error && (
          <div className="mb-6 bg-red-50 text-red-700 p-4 rounded-lg">
            {error}
          </div>
        )}
        
        <div className={`border-t pt-6 ${isDark ? 'border-slate-700' : 'border-slate-200'}`}>
          <h3 className={`text-lg font-medium mb-4 ${isDark ? 'text-slate-100' : 'text-slate-800'}`}>
            Información de la Cuenta
          </h3>
          
          {isEditing ? (
            <form onSubmit={handleUpdateProfile} className="space-y-4">
              <Input
                label="Nombre Completo"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
              />
              
              <Input
                label="Correo Electrónico"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />

              <Input
                label="URL de Foto de Perfil"
                value={photoUrl}
                onChange={(e) => setPhotoUrl(e.target.value)}
                placeholder="https://ejemplo.com/foto.jpg"
              />
              
              <div className={`border-t pt-4 mt-6 ${isDark ? 'border-slate-700' : 'border-slate-200'}`}>
                <h4 className={`text-md font-medium mb-4 ${isDark ? 'text-slate-200' : 'text-slate-800'}`}>
                  Cambiar Contraseña (Opcional)
                </h4>
                
                <Input
                  label="Contraseña Actual"
                  type="password"
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                />
                
                <Input
                  label="Nueva Contraseña"
                  type="password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                />
                
                <Input
                  label="Confirmar Nueva Contraseña"
                  type="password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                />
              </div>
              
              <div className="flex justify-end space-x-3 pt-4">
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => setIsEditing(false)}
                >
                  Cancelar
                </Button>
                <Button type="submit">
                  Guardar Cambios
                </Button>
              </div>
            </form>
          ) : (
            <div className="space-y-4">
              <div>
                <p className={`text-sm ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>Nombre Completo</p>
                <p className={isDark ? 'text-slate-200' : 'text-slate-800'}>{currentUser?.name}</p>
              </div>
              
              <div>
                <p className={`text-sm ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>Correo Electrónico</p>
                <p className={isDark ? 'text-slate-200' : 'text-slate-800'}>{currentUser?.email}</p>
              </div>
              
              <div>
                <p className={`text-sm ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>Cuenta Creada</p>
                <p className={isDark ? 'text-slate-200' : 'text-slate-800'}>
                  {formatDate(currentUser?.createdAt || '')}
                </p>
              </div>
              
              <div className="pt-4 flex space-x-3">
                <Button onClick={() => setIsEditing(true)}>
                  Editar Perfil
                </Button>
                <Button variant="outline" onClick={logout}>
                  Cerrar Sesión
                </Button>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Admin Section - User Management */}
      {currentUser?.role === 'admin' && (
        <div className={`rounded-lg shadow-sm border p-6 ${isDark ? 'bg-slate-800 border-slate-700' : 'bg-white border-slate-200'}`}>
          <div className="flex items-center justify-between mb-6">
            <div className="flex items-center space-x-2">
              <Users className={`h-5 w-5 ${isDark ? 'text-slate-400' : 'text-slate-600'}`} />
              <h3 className={`text-lg font-medium ${isDark ? 'text-slate-100' : 'text-slate-800'}`}>
                Gestión de Usuarios
              </h3>
              {users.length > 0 && (
                <span className={`px-2 py-1 text-xs font-medium rounded-full ${isDark ? 'bg-slate-700 text-slate-200' : 'bg-slate-100 text-slate-700'}`}>
                  {users.length} usuarios
                </span>
              )}
            </div>
            <div className="flex space-x-2">
              {showUserManagement && (
                <Button
                  variant="outline"
                  size="sm"
                  onClick={loadUsers}
                  disabled={loadingUsers}
                  icon={<RefreshCw className={`h-4 w-4 ${loadingUsers ? 'animate-spin' : ''}`} />}
                >
                  Actualizar
                </Button>
              )}
              <Button
                variant="outline"
                onClick={() => setShowUserManagement(!showUserManagement)}
              >
                {showUserManagement ? 'Ocultar Usuarios' : 'Mostrar Usuarios'}
              </Button>
            </div>
          </div>

          {showUserManagement && (
            <div className="space-y-4">
              {loadingUsers || usersLoading ? (
                <div className="flex items-center justify-center py-8">
                  <RefreshCw className={`h-8 w-8 animate-spin ${isDark ? 'text-slate-400' : 'text-slate-600'}`} />
                  <span className={`ml-2 ${isDark ? 'text-slate-400' : 'text-slate-600'}`}>Cargando usuarios...</span>
                </div>
              ) : users.length === 0 ? (
                <div className={`text-center py-8 ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>
                  <Users className="h-12 w-12 mx-auto mb-2 opacity-50" />
                  <p>No se encontraron usuarios</p>
                  <Button
                    variant="outline"
                    size="sm"
                    onClick={loadUsers}
                    className="mt-2"
                  >
                    Intentar de nuevo
                  </Button>
                </div>
              ) : (
                users.map(user => (
                <div 
                  key={user.id}
                  className={`flex items-center justify-between p-4 border rounded-lg ${isDark ? 'border-slate-700' : 'border-slate-200'}`}
                >
                  <div className="flex items-center space-x-4">
                    <div className="h-10 w-10 rounded-full overflow-hidden">
                      {user.photoUrl ? (
                        <img 
                          src={user.photoUrl} 
                          alt={user.name} 
                          className="h-full w-full object-cover"
                        />
                      ) : (
                        <div className={`h-full w-full flex items-center justify-center ${isDark ? 'bg-slate-700' : 'bg-slate-100'}`}>
                          <UserCircle className={`h-6 w-6 ${isDark ? 'text-slate-400' : 'text-slate-600'}`} />
                        </div>
                      )}
                    </div>
                    <div>
                      <p className={`font-medium ${isDark ? 'text-slate-200' : 'text-slate-800'}`}>{user.name}</p>
                      <p className={`text-sm ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>{user.email}</p>
                      <p className={`text-xs ${isDark ? 'text-slate-500' : 'text-slate-400'}`}>
                        Registrado {formatDate(user.createdAt)}
                      </p>
                    </div>
                  </div>
                  
                  <div className="flex items-center space-x-2">
                    <div className={`px-3 py-1 rounded-full text-sm ${
                      user.role === 'admin' 
                        ? 'bg-slate-700 text-white'
                        : isDark ? 'bg-slate-600 text-slate-200' : 'bg-slate-100 text-slate-700'
                    }`}>
                      {user.role === 'admin' ? 'Administrador' : 'Usuario'}
                    </div>
                    {user.id !== currentUser.id && (
                      <>
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => handleRoleUpdate(
                            user.id,
                            user.role === 'admin' ? 'user' : 'admin'
                          )}
                          icon={user.role === 'admin' ? <ShieldAlert className="h-4 w-4" /> : <Shield className="h-4 w-4" />}
                        >
                          Hacer {user.role === 'admin' ? 'Usuario' : 'Admin'}
                        </Button>
                        {user.role === 'user' && (
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() => handleDeleteUser(user.id, user.name)}
                            icon={<Trash2 className="h-4 w-4 text-red-500" />}
                          >
                            Eliminar
                          </Button>
                      )}
                    </>
                  )}
                </div>
              </div>
            ))
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
};

export default UserProfile;