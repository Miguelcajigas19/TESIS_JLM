import { Globe, Moon, Palette, Shield, Sun } from 'lucide-react';
import React, { useState } from 'react';
import { useAuth } from '../../context/AuthContext';
import { useTheme } from '../../context/ThemeContext';

const Settings: React.FC = () => {
  const { currentUser } = useAuth();
  const { theme, toggleTheme, language, setLanguage, t } = useTheme();
  
  // Estados para configuraciones adicionales
  const [autoApprove, setAutoApprove] = useState(false);

  const ToggleSwitch = ({ enabled, onChange }: { enabled: boolean; onChange: (value: boolean) => void }) => (
    <button
      onClick={() => onChange(!enabled)}
      className={`relative inline-flex h-6 w-11 items-center rounded-full transition-colors ${
        enabled ? 'bg-slate-700 dark:bg-slate-500' : 'bg-slate-300 dark:bg-slate-600'
      }`}
    >
      <span
        className={`inline-block h-4 w-4 transform rounded-full bg-white transition-transform ${
          enabled ? 'translate-x-6' : 'translate-x-1'
        }`}
      />
    </button>
  );

  const isDark = theme === 'dark';

  return (
    <div className="max-w-3xl mx-auto space-y-6">
      <div className={`rounded-lg shadow-sm border overflow-hidden transition-colors ${
        isDark ? 'bg-slate-800 border-slate-700' : 'bg-white border-slate-200'
      }`}>
        {/* Header */}
        <div className={`px-6 py-4 border-b ${
          isDark ? 'border-slate-700 bg-slate-800/50' : 'border-slate-200 bg-slate-50'
        }`}>
          <h2 className={`text-lg font-semibold ${isDark ? 'text-slate-100' : 'text-slate-800'}`}>
            {t('settings.title')}
          </h2>
          <p className={`text-sm ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>
            {t('settings.subtitle')}
          </p>
        </div>

        {/* Apariencia */}
        <div className={`p-6 border-b ${isDark ? 'border-slate-700' : 'border-slate-100'}`}>
          <div className="flex items-center gap-3 mb-4">
            <div className={`p-2 rounded-lg ${isDark ? 'bg-slate-700' : 'bg-slate-100'}`}>
              <Palette className={`h-5 w-5 ${isDark ? 'text-slate-300' : 'text-slate-600'}`} />
            </div>
            <h3 className={`text-md font-medium ${isDark ? 'text-slate-100' : 'text-slate-800'}`}>
              {t('settings.appearance')}
            </h3>
          </div>
          
          <div className="space-y-4 ml-12">
            <div className="flex items-center justify-between">
              <div>
                <p className={`text-sm font-medium ${isDark ? 'text-slate-200' : 'text-slate-700'}`}>
                  {t('settings.darkMode')}
                </p>
                <p className={`text-xs ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>
                  {t('settings.darkModeDesc')}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <Sun className={`h-4 w-4 ${!isDark ? 'text-amber-500' : 'text-slate-500'}`} />
                <ToggleSwitch enabled={isDark} onChange={toggleTheme} />
                <Moon className={`h-4 w-4 ${isDark ? 'text-blue-400' : 'text-slate-400'}`} />
              </div>
            </div>
          </div>
        </div>

        {/* Idioma */}
        <div className={`p-6 border-b ${isDark ? 'border-slate-700' : 'border-slate-100'}`}>
          <div className="flex items-center gap-3 mb-4">
            <div className={`p-2 rounded-lg ${isDark ? 'bg-slate-700' : 'bg-slate-100'}`}>
              <Globe className={`h-5 w-5 ${isDark ? 'text-slate-300' : 'text-slate-600'}`} />
            </div>
            <h3 className={`text-md font-medium ${isDark ? 'text-slate-100' : 'text-slate-800'}`}>
              {t('settings.language')}
            </h3>
          </div>
          
          <div className="space-y-4 ml-12">
            <div className="flex items-center justify-between">
              <div>
                <p className={`text-sm font-medium ${isDark ? 'text-slate-200' : 'text-slate-700'}`}>
                  {t('settings.languageInterface')}
                </p>
                <p className={`text-xs ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>
                  {t('settings.languageDesc')}
                </p>
              </div>
              <select
                value={language}
                onChange={(e) => setLanguage(e.target.value as 'es' | 'en')}
                className={`px-3 py-2 border rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-slate-500 transition-colors ${
                  isDark 
                    ? 'bg-slate-700 border-slate-600 text-slate-200' 
                    : 'bg-white border-slate-300 text-slate-700'
                }`}
              >
                <option value="es">{t('common.spanish')}</option>
                <option value="en">{t('common.english')}</option>
              </select>
            </div>
          </div>
        </div>

        {/* Configuración de Admin */}
        {currentUser?.role === 'admin' && (
          <div className="p-6">
            <div className="flex items-center gap-3 mb-4">
              <div className={`p-2 rounded-lg ${isDark ? 'bg-slate-700' : 'bg-slate-100'}`}>
                <Shield className={`h-5 w-5 ${isDark ? 'text-slate-300' : 'text-slate-600'}`} />
              </div>
              <h3 className={`text-md font-medium ${isDark ? 'text-slate-100' : 'text-slate-800'}`}>
                {t('settings.administration')}
              </h3>
            </div>
            
            <div className="space-y-4 ml-12">
              <div className="flex items-center justify-between">
                <div>
                  <p className={`text-sm font-medium ${isDark ? 'text-slate-200' : 'text-slate-700'}`}>
                    {t('settings.autoApprove')}
                  </p>
                  <p className={`text-xs ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>
                    {t('settings.autoApproveDesc')}
                  </p>
                </div>
                <ToggleSwitch enabled={autoApprove} onChange={setAutoApprove} />
              </div>
              
              <div className={`p-4 rounded-lg border ${
                isDark 
                  ? 'bg-amber-900/30 border-amber-700' 
                  : 'bg-amber-50 border-amber-200'
              }`}>
                <p className={`text-sm ${isDark ? 'text-amber-300' : 'text-amber-800'}`}>
                  <strong>{t('common.note')}:</strong> {t('settings.adminNote')}
                </p>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Información del Sistema */}
      <div className={`rounded-lg shadow-sm border p-6 transition-colors ${
        isDark ? 'bg-slate-800 border-slate-700' : 'bg-white border-slate-200'
      }`}>
        <h3 className={`text-md font-medium mb-4 ${isDark ? 'text-slate-100' : 'text-slate-800'}`}>
          {t('settings.systemInfo')}
        </h3>
        <div className="grid grid-cols-2 gap-4 text-sm">
          <div>
            <p className={isDark ? 'text-slate-400' : 'text-slate-500'}>{t('settings.version')}</p>
            <p className={`font-medium ${isDark ? 'text-slate-200' : 'text-slate-800'}`}>1.0.0</p>
          </div>
          <div>
            <p className={isDark ? 'text-slate-400' : 'text-slate-500'}>{t('settings.lastUpdate')}</p>
            <p className={`font-medium ${isDark ? 'text-slate-200' : 'text-slate-800'}`}>
              {language === 'es' ? 'Diciembre 2025' : 'December 2025'}
            </p>
          </div>
          <div>
            <p className={isDark ? 'text-slate-400' : 'text-slate-500'}>{t('settings.user')}</p>
            <p className={`font-medium ${isDark ? 'text-slate-200' : 'text-slate-800'}`}>{currentUser?.email}</p>
          </div>
          <div>
            <p className={isDark ? 'text-slate-400' : 'text-slate-500'}>{t('settings.role')}</p>
            <p className={`font-medium capitalize ${isDark ? 'text-slate-200' : 'text-slate-800'}`}>
              {currentUser?.role === 'admin' ? t('settings.roleAdmin') : t('settings.roleUser')}
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};

export default Settings;
