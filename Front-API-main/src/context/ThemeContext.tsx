import React, { createContext, useContext, useEffect, useState } from 'react';

type Language = 'es' | 'en';
type Theme = 'light' | 'dark';

interface ThemeContextType {
  theme: Theme;
  setTheme: (theme: Theme) => void;
  toggleTheme: () => void;
  language: Language;
  setLanguage: (lang: Language) => void;
  t: (key: string) => string;
}

// Traducciones
const translations: Record<Language, Record<string, string>> = {
  es: {
    // Sidebar
    'sidebar.spaces': 'Espacios',
    'sidebar.addSpace': 'Agregar Espacio',
    'sidebar.reservations': 'Reservas',
    'sidebar.aiAssistant': 'Asistente IA',
    'sidebar.chatbot': 'Chatbot IA',
    
    // Header
    'header.profile': 'Mi Perfil',
    'header.settings': 'Configuración',
    'header.logout': 'Cerrar Sesión',
    
    // Settings
    'settings.title': 'Configuración',
    'settings.subtitle': 'Personaliza tu experiencia en SpaceIQ',
    'settings.appearance': 'Apariencia',
    'settings.darkMode': 'Modo Oscuro',
    'settings.darkModeDesc': 'Cambiar entre tema claro y oscuro',
    'settings.language': 'Idioma y Región',
    'settings.languageInterface': 'Idioma de la Interfaz',
    'settings.languageDesc': 'Selecciona el idioma preferido',
    'settings.administration': 'Administración',
    'settings.autoApprove': 'Aprobación Automática',
    'settings.autoApproveDesc': 'Aprobar automáticamente reservas de usuarios verificados',
    'settings.adminNote': 'Las configuraciones de administrador afectan a todos los usuarios del sistema.',
    'settings.systemInfo': 'Información del Sistema',
    'settings.version': 'Versión',
    'settings.lastUpdate': 'Última Actualización',
    'settings.user': 'Usuario',
    'settings.role': 'Rol',
    'settings.roleAdmin': 'Administrador',
    'settings.roleUser': 'Usuario',
    
    // Profile
    'profile.title': 'Perfil de Usuario',
    'profile.personalInfo': 'Información Personal',
    'profile.name': 'Nombre',
    'profile.email': 'Correo Electrónico',
    'profile.role': 'Rol',
    'profile.memberSince': 'Miembro desde',
    
    // Common
    'common.spanish': 'Español',
    'common.english': 'English',
    'common.note': 'Nota',
    'common.save': 'Guardar',
    'common.cancel': 'Cancelar',
    'common.edit': 'Editar',
    'common.delete': 'Eliminar',
    'common.search': 'Buscar',
    'common.loading': 'Cargando...',
  },
  en: {
    // Sidebar
    'sidebar.spaces': 'Spaces',
    'sidebar.addSpace': 'Add Space',
    'sidebar.reservations': 'Reservations',
    'sidebar.aiAssistant': 'AI Assistant',
    'sidebar.chatbot': 'AI Chatbot',
    
    // Header
    'header.profile': 'My Profile',
    'header.settings': 'Settings',
    'header.logout': 'Logout',
    
    // Settings
    'settings.title': 'Settings',
    'settings.subtitle': 'Customize your SpaceIQ experience',
    'settings.appearance': 'Appearance',
    'settings.darkMode': 'Dark Mode',
    'settings.darkModeDesc': 'Switch between light and dark theme',
    'settings.language': 'Language & Region',
    'settings.languageInterface': 'Interface Language',
    'settings.languageDesc': 'Select your preferred language',
    'settings.administration': 'Administration',
    'settings.autoApprove': 'Auto Approve',
    'settings.autoApproveDesc': 'Automatically approve reservations from verified users',
    'settings.adminNote': 'Administrator settings affect all system users.',
    'settings.systemInfo': 'System Information',
    'settings.version': 'Version',
    'settings.lastUpdate': 'Last Update',
    'settings.user': 'User',
    'settings.role': 'Role',
    'settings.roleAdmin': 'Administrator',
    'settings.roleUser': 'User',
    
    // Profile
    'profile.title': 'User Profile',
    'profile.personalInfo': 'Personal Information',
    'profile.name': 'Name',
    'profile.email': 'Email',
    'profile.role': 'Role',
    'profile.memberSince': 'Member since',
    
    // Common
    'common.spanish': 'Español',
    'common.english': 'English',
    'common.note': 'Note',
    'common.save': 'Save',
    'common.cancel': 'Cancel',
    'common.edit': 'Edit',
    'common.delete': 'Delete',
    'common.search': 'Search',
    'common.loading': 'Loading...',
  }
};

const ThemeContext = createContext<ThemeContextType | undefined>(undefined);

export const ThemeProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  // Cargar desde localStorage o usar valores por defecto
  const [theme, setThemeState] = useState<Theme>(() => {
    const saved = localStorage.getItem('spaceiq-theme');
    return (saved as Theme) || 'light';
  });
  
  const [language, setLanguageState] = useState<Language>(() => {
    const saved = localStorage.getItem('spaceiq-language');
    return (saved as Language) || 'es';
  });

  // Aplicar tema al documento
  useEffect(() => {
    const root = document.documentElement;
    if (theme === 'dark') {
      root.classList.add('dark');
    } else {
      root.classList.remove('dark');
    }
    localStorage.setItem('spaceiq-theme', theme);
  }, [theme]);

  // Guardar idioma
  useEffect(() => {
    localStorage.setItem('spaceiq-language', language);
  }, [language]);

  const setTheme = (newTheme: Theme) => {
    setThemeState(newTheme);
  };

  const toggleTheme = () => {
    setThemeState(prev => prev === 'light' ? 'dark' : 'light');
  };

  const setLanguage = (lang: Language) => {
    setLanguageState(lang);
  };

  // Función de traducción
  const t = (key: string): string => {
    return translations[language][key] || key;
  };

  return (
    <ThemeContext.Provider value={{ theme, setTheme, toggleTheme, language, setLanguage, t }}>
      {children}
    </ThemeContext.Provider>
  );
};

export const useTheme = () => {
  const context = useContext(ThemeContext);
  if (!context) {
    throw new Error('useTheme must be used within a ThemeProvider');
  }
  return context;
};
