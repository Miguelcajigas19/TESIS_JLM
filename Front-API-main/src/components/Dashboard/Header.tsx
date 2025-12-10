import { LogOut, Menu, Settings, User } from 'lucide-react';
import React, { useEffect, useRef, useState } from 'react';
import { useAuth } from '../../context/AuthContext';
import { useTheme } from '../../context/ThemeContext';
import NotificationPanel from '../common/NotificationPanel';
import type { DashboardView } from './index';

interface HeaderProps {
  currentView: DashboardView;
  openMobileSidebar: () => void;
  onNavigateToProfile: () => void;
  onNavigateToSettings?: () => void;
}

const Header: React.FC<HeaderProps> = ({ currentView, openMobileSidebar, onNavigateToProfile, onNavigateToSettings }) => {
  const { currentUser, logout } = useAuth();
  const { theme, t } = useTheme();
  const [showProfileMenu, setShowProfileMenu] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);
  const isDark = theme === 'dark';
  
  const titles: Record<DashboardView, string> = {
    'spaces': t('sidebar.spaces'),
    'add-space': t('sidebar.addSpace'),
    'ai': t('sidebar.aiAssistant'),
    'profile': t('header.profile'),
    'reservations': t('sidebar.reservations'),
    'settings': t('header.settings')
  };

  // Cerrar el menú al hacer clic fuera
  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(event.target as Node)) {
        setShowProfileMenu(false);
      }
    };

    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const handleProfileClick = () => {
    onNavigateToProfile();
    setShowProfileMenu(false);
  };

  const handleSettingsClick = () => {
    if (onNavigateToSettings) {
      onNavigateToSettings();
    }
    setShowProfileMenu(false);
  };

  const handleLogout = () => {
    logout();
    setShowProfileMenu(false);
  };

  return (
    <header className={`px-4 py-3 flex items-center justify-between shadow-sm transition-colors ${
      isDark 
        ? 'bg-slate-800 border-b border-slate-700' 
        : 'bg-white border-b border-slate-200'
    }`}>
      <div className="flex items-center">
        <button
          onClick={openMobileSidebar}
          className={`mr-3 md:hidden p-2 rounded-lg transition-colors ${
            isDark 
              ? 'text-slate-400 hover:text-slate-200 hover:bg-slate-700' 
              : 'text-slate-500 hover:text-slate-700 hover:bg-slate-100'
          }`}
        >
          <Menu className="h-5 w-5" />
        </button>
        <h1 className={`text-xl font-semibold ${isDark ? 'text-slate-100' : 'text-slate-800'}`}>
          {titles[currentView]}
        </h1>
      </div>
      
      <div className="flex items-center gap-2">
        {/* Notificaciones */}
        <NotificationPanel />
        
        {/* Separador */}
        <div className={`hidden md:block w-px h-8 mx-2 ${isDark ? 'bg-slate-600' : 'bg-slate-200'}`}></div>
        
        {/* Perfil de usuario con dropdown */}
        <div className="relative" ref={menuRef}>
          <button 
            onClick={() => setShowProfileMenu(!showProfileMenu)}
            className={`flex items-center rounded-lg p-1 transition-colors ${
              isDark ? 'hover:bg-slate-700' : 'hover:bg-slate-50'
            }`}
          >
            <div className="hidden md:block mr-3 text-right">
              <div className={`text-sm font-medium ${isDark ? 'text-slate-200' : 'text-slate-700'}`}>
                {currentUser?.name}
              </div>
              <div className={`text-xs capitalize ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>
                {currentUser?.role === 'admin' ? t('settings.roleAdmin') : t('settings.roleUser')}
              </div>
            </div>
            <div className={`h-10 w-10 rounded-full overflow-hidden flex items-center justify-center ring-2 ring-offset-2 ${
              isDark ? 'ring-slate-600 ring-offset-slate-800' : 'ring-slate-200 ring-offset-white'
            }`}>
              {currentUser?.photoUrl ? (
                <img 
                  src={currentUser.photoUrl} 
                  alt={currentUser.name}
                  className="h-full w-full object-cover"
                />
              ) : (
                <div className={`h-full w-full flex items-center justify-center text-white font-semibold text-sm ${
                  isDark ? 'bg-slate-600' : 'bg-slate-700'
                }`}>
                  {currentUser?.name.charAt(0).toUpperCase()}
                </div>
              )}
            </div>
          </button>

          {/* Dropdown Menu */}
          {showProfileMenu && (
            <div className={`absolute right-0 mt-2 w-56 rounded-lg shadow-lg border py-2 z-50 ${
              isDark 
                ? 'bg-slate-800 border-slate-700' 
                : 'bg-white border-slate-200'
            }`}>
              {/* Info del usuario */}
              <div className={`px-4 py-3 border-b ${isDark ? 'border-slate-700' : 'border-slate-100'}`}>
                <p className={`text-sm font-medium ${isDark ? 'text-slate-200' : 'text-slate-800'}`}>{currentUser?.name}</p>
                <p className={`text-xs ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>{currentUser?.email}</p>
                <span className={`inline-block mt-1 px-2 py-0.5 text-xs rounded-full ${
                  isDark ? 'bg-slate-700 text-slate-300' : 'bg-slate-100 text-slate-600'
                }`}>
                  {currentUser?.role === 'admin' ? t('settings.roleAdmin') : t('settings.roleUser')}
                </span>
              </div>

              {/* Opciones */}
              <div className="py-1">
                <button
                  onClick={handleProfileClick}
                  className={`w-full flex items-center px-4 py-2 text-sm transition-colors ${
                    isDark 
                      ? 'text-slate-200 hover:bg-slate-700' 
                      : 'text-slate-700 hover:bg-slate-50'
                  }`}
                >
                  <User className={`h-4 w-4 mr-3 ${isDark ? 'text-slate-400' : 'text-slate-500'}`} />
                  {t('header.profile')}
                </button>
                <button
                  onClick={handleSettingsClick}
                  className={`w-full flex items-center px-4 py-2 text-sm transition-colors ${
                    isDark 
                      ? 'text-slate-200 hover:bg-slate-700' 
                      : 'text-slate-700 hover:bg-slate-50'
                  }`}
                >
                  <Settings className={`h-4 w-4 mr-3 ${isDark ? 'text-slate-400' : 'text-slate-500'}`} />
                  {t('header.settings')}
                </button>
              </div>

              {/* Cerrar sesión */}
              <div className={`border-t pt-1 ${isDark ? 'border-slate-700' : 'border-slate-100'}`}>
                <button
                  onClick={handleLogout}
                  className={`w-full flex items-center px-4 py-2 text-sm transition-colors ${
                    isDark 
                      ? 'text-red-400 hover:bg-red-900/30' 
                      : 'text-red-600 hover:bg-red-50'
                  }`}
                >
                  <LogOut className="h-4 w-4 mr-3" />
                  {t('header.logout')}
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </header>
  );
};

export default Header;