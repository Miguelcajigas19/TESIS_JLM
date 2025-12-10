import { Bot, BrainCircuit, Building2, CalendarCheck, ChevronLeft, ChevronRight, Plus, X } from 'lucide-react';
import React from 'react';
import { useAuth } from '../../context/AuthContext';
import { useTheme } from '../../context/ThemeContext';
import type { DashboardView } from './index';

interface SidebarProps {
  currentView: DashboardView;
  setCurrentView: (view: DashboardView) => void;
  isMobileOpen: boolean;
  setIsMobileOpen: (isOpen: boolean) => void;
  isCollapsed: boolean;
  setIsCollapsed: (collapsed: boolean) => void;
  onChatbotOpen: () => void;
}

const Sidebar: React.FC<SidebarProps> = ({
  currentView,
  setCurrentView,
  isMobileOpen,
  setIsMobileOpen,
  isCollapsed,
  setIsCollapsed,
  onChatbotOpen
}) => {
  const { theme, t } = useTheme();
  const { currentUser } = useAuth();
  const isDark = theme === 'dark';
  const isAdmin = currentUser?.role === 'admin';

  // Items de navegación base
  const baseNavItems = [
    { id: 'spaces', label: t('sidebar.spaces'), icon: <Building2 className="h-5 w-5" /> },
    { id: 'reservations', label: t('sidebar.reservations'), icon: <CalendarCheck className="h-5 w-5" /> },
    { id: 'ai', label: t('sidebar.aiAssistant'), icon: <BrainCircuit className="h-5 w-5" /> },
  ];

  // Solo admin puede ver "Agregar Espacio"
  const navItems = isAdmin 
    ? [
        baseNavItems[0], // spaces
        { id: 'add-space', label: t('sidebar.addSpace'), icon: <Plus className="h-5 w-5" /> },
        ...baseNavItems.slice(1) // reservations, ai
      ]
    : baseNavItems;

  const handleNavClick = (view: DashboardView) => {
    setCurrentView(view);
    setIsMobileOpen(false);
  };

  // Base sidebar content
  const sidebarContent = (isMobile: boolean = false) => (
    <>
      <div className={`flex items-center ${isCollapsed && !isMobile ? 'justify-center' : 'justify-between'} py-6 px-3`}>
        <div className={`flex items-center ${isCollapsed && !isMobile ? 'justify-center' : ''}`}>
          <div className={`p-2 rounded-lg ${isDark ? 'bg-slate-700' : 'bg-slate-100'}`}>
            <Building2 className={`h-6 w-6 ${isDark ? 'text-slate-300' : 'text-slate-700'}`} />
          </div>
          {(!isCollapsed || isMobile) && (
            <h1 className={`ml-3 text-xl font-bold ${isDark ? 'text-slate-100' : 'text-slate-800'}`}>SpaceIQ</h1>
          )}
        </div>
        
        {isMobile && (
          <button 
            className={`${isDark ? 'text-slate-400 hover:text-slate-200' : 'text-slate-500 hover:text-slate-700'}`}
            onClick={() => setIsMobileOpen(false)}
          >
            <X className="h-6 w-6" />
          </button>
        )}
      </div>

      {/* Toggle button for desktop */}
      {!isMobile && (
        <button
          onClick={() => setIsCollapsed(!isCollapsed)}
          className={`absolute -right-3 top-20 rounded-full p-1.5 shadow-md transition-colors z-10 ${
            isDark 
              ? 'bg-slate-700 border border-slate-600 hover:bg-slate-600' 
              : 'bg-white border border-slate-200 hover:bg-slate-50'
          }`}
          title={isCollapsed ? 'Expandir menú' : 'Colapsar menú'}
        >
          {isCollapsed ? (
            <ChevronRight className={`h-4 w-4 ${isDark ? 'text-slate-300' : 'text-slate-600'}`} />
          ) : (
            <ChevronLeft className={`h-4 w-4 ${isDark ? 'text-slate-300' : 'text-slate-600'}`} />
          )}
        </button>
      )}
      
      <div className="mt-6 px-3 space-y-1">
        {navItems.map((item) => (
          <button
            key={item.id}
            onClick={() => handleNavClick(item.id as DashboardView)}
            className={`w-full flex items-center ${isCollapsed && !isMobile ? 'justify-center px-2' : 'px-3'} py-2.5 rounded-lg transition-all duration-200 ${
              currentView === item.id
                ? isDark 
                  ? 'bg-slate-600 text-white shadow-md'
                  : 'bg-slate-700 text-white shadow-md'
                : isDark
                  ? 'text-slate-300 hover:bg-slate-700 hover:text-slate-100'
                  : 'text-slate-600 hover:bg-slate-100 hover:text-slate-800'
            }`}
            title={isCollapsed && !isMobile ? item.label : undefined}
          >
            <span className={isCollapsed && !isMobile ? '' : 'mr-3'}>{item.icon}</span>
            {(!isCollapsed || isMobile) && (
              <span className="font-medium">{item.label}</span>
            )}
          </button>
        ))}
      </div>

      {/* Chatbot Button - at bottom */}
      <div className="mt-auto px-3 mb-6">
        <button
          onClick={onChatbotOpen}
          className={`w-full flex items-center ${isCollapsed && !isMobile ? 'justify-center px-2' : 'px-3'} py-2.5 rounded-lg transition-all shadow-md ${
            isDark
              ? 'bg-slate-600 hover:bg-slate-500 text-white'
              : 'bg-slate-700 hover:bg-slate-800 text-white'
          }`}
          title={isCollapsed && !isMobile ? t('sidebar.chatbot') : undefined}
        >
          <Bot className={`h-5 w-5 ${isCollapsed && !isMobile ? '' : 'mr-3'}`} />
          {(!isCollapsed || isMobile) && (
            <span className="font-medium">{t('sidebar.chatbot')}</span>
          )}
        </button>
      </div>
    </>
  );

  return (
    <>
      {/* Mobile overlay */}
      {isMobileOpen && (
        <div 
          className="fixed inset-0 z-20 bg-black/30 backdrop-blur-sm md:hidden"
          onClick={() => setIsMobileOpen(false)}
        />
      )}
      
      {/* Mobile sidebar */}
      <div
        className={`fixed inset-y-0 left-0 z-30 w-64 transform transition-transform duration-300 ease-in-out md:hidden shadow-xl ${
          isMobileOpen ? 'translate-x-0' : '-translate-x-full'
        } ${isDark ? 'bg-slate-800' : 'bg-white'}`}
      >
        <div className="flex flex-col h-full relative">
          {sidebarContent(true)}
        </div>
      </div>
      
      {/* Desktop sidebar */}
      <div 
        className={`hidden md:flex md:flex-col relative transition-all duration-300 ease-in-out ${
          isCollapsed ? 'md:w-20' : 'md:w-64'
        } ${isDark ? 'bg-slate-800 border-r border-slate-700' : 'bg-white border-r border-slate-200'}`}
      >
        {sidebarContent(false)}
      </div>
    </>
  );
};

export default Sidebar;