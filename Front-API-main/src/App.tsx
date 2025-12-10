import { useEffect, useState } from 'react';
import Auth from './components/Auth';
import Dashboard from './components/Dashboard';
import LoadingScreen from './components/common/LoadingScreen';
import { useAuth } from './context/AuthContext';
import { useTheme } from './context/ThemeContext';

function App() {
  const { currentUser, loading } = useAuth();
  const { theme } = useTheme();
  const [appLoaded, setAppLoaded] = useState(false);

  // Simulate initial app loading
  useEffect(() => {
    const timer = setTimeout(() => {
      setAppLoaded(true);
    }, 1000);
    return () => clearTimeout(timer);
  }, []);

  if (loading || !appLoaded) {
    return <LoadingScreen />;
  }

  return (
    <div className={`min-h-screen transition-colors duration-300 ${
      theme === 'dark' 
        ? 'bg-slate-900 text-slate-100' 
        : 'bg-slate-100 text-slate-800'
    }`}>
      {currentUser ? <Dashboard /> : <Auth />}
    </div>
  );
}

export default App;