import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import { AIProvider } from './context/AIContext';
import { AuthProvider } from './context/AuthContext';
import { NotificationProvider } from './context/NotificationContext';
import { SpaceProvider } from './context/SpaceContext';
import { ThemeProvider } from './context/ThemeContext';
import './index.css';

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <ThemeProvider>
      <AuthProvider>
        <NotificationProvider>
          <SpaceProvider>
            <AIProvider>
              <App />
            </AIProvider>
          </SpaceProvider>
        </NotificationProvider>
      </AuthProvider>
    </ThemeProvider>
  </StrictMode>
);