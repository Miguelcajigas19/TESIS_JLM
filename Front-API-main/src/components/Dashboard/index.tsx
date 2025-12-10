import React, { useEffect, useState } from 'react';
import { useAuth } from '../../context/AuthContext';
import { useTheme } from '../../context/ThemeContext';
import AIAssistant from '../AI/AIAssistant';
import Chatbot from '../AI/Chatbot';
import Reservations from '../Reservations';
import SpaceForm from '../Spaces/SpaceForm';
import SpacesList from '../Spaces/SpacesList';
import Settings from '../User/Settings';
import UserProfile from '../User/UserProfile';
import Header from './Header';
import Sidebar from './Sidebar';

export type DashboardView = 'spaces' | 'add-space' | 'ai' | 'profile' | 'reservations' | 'settings';

const Dashboard: React.FC = () => {
  const { theme } = useTheme();
  const { currentUser } = useAuth();
  const [currentView, setCurrentView] = useState<DashboardView>('spaces');
  const [isMobileSidebarOpen, setIsMobileSidebarOpen] = useState(false);
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState(false);
  const [selectedSpaceId, setSelectedSpaceId] = useState<string | null>(null);
  const [isChatbotOpen, setIsChatbotOpen] = useState(false);

  const isDark = theme === 'dark';
  const isAdmin = currentUser?.role === 'admin';

  // Redirigir a spaces si un usuario normal intenta acceder a add-space
  useEffect(() => {
    if (currentView === 'add-space' && !isAdmin && !selectedSpaceId) {
      setCurrentView('spaces');
    }
  }, [currentView, isAdmin, selectedSpaceId]);

  const handleSpaceSelect = (spaceId: string) => {
    // Solo admin puede editar espacios
    if (isAdmin) {
      setSelectedSpaceId(spaceId);
      setCurrentView('add-space');
    }
  };

  // Handler seguro para cambiar vista
  const handleSetCurrentView = (view: DashboardView) => {
    // Bloquear acceso a add-space para usuarios normales (excepto edición por admin)
    if (view === 'add-space' && !isAdmin) {
      setCurrentView('spaces');
      return;
    }
    setCurrentView(view);
  };

  return (
    <div className={`flex h-screen overflow-hidden transition-colors ${
      isDark ? 'bg-slate-900' : 'bg-slate-100'
    }`}>
      {/* Sidebar */}
      <Sidebar 
        currentView={currentView}
        setCurrentView={handleSetCurrentView}
        isMobileOpen={isMobileSidebarOpen}
        setIsMobileOpen={setIsMobileSidebarOpen}
        isCollapsed={isSidebarCollapsed}
        setIsCollapsed={setIsSidebarCollapsed}
        onChatbotOpen={() => setIsChatbotOpen(true)}
      />
      
      {/* Main content */}
      <div className="flex-1 flex flex-col overflow-hidden">
        <Header 
          currentView={currentView} 
          openMobileSidebar={() => setIsMobileSidebarOpen(true)}
          onNavigateToProfile={() => handleSetCurrentView('profile')}
          onNavigateToSettings={() => handleSetCurrentView('settings')}
        />
        
        <main className={`flex-1 overflow-y-auto p-4 sm:p-6 transition-colors ${
          isDark ? 'bg-slate-900' : 'bg-slate-100'
        }`}>
          {currentView === 'spaces' && (
            <SpacesList onSpaceSelect={handleSpaceSelect} />
          )}
          
          {currentView === 'add-space' && (
            <SpaceForm 
              spaceId={selectedSpaceId} 
              onComplete={() => {
                setCurrentView('spaces');
                setSelectedSpaceId(null);
              }} 
            />
          )}
          
          {currentView === 'ai' && <AIAssistant />}
          
          {currentView === 'profile' && <UserProfile />}

          {currentView === 'reservations' && <Reservations />}

          {currentView === 'settings' && <Settings />}
        </main>
      </div>

      {/* Chatbot Component */}
      <Chatbot isOpen={isChatbotOpen} onClose={() => setIsChatbotOpen(false)} />
    </div>
  );
};

export default Dashboard;