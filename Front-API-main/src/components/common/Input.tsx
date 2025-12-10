import React from 'react';
import { useTheme } from '../../context/ThemeContext';

interface InputProps {
  label: string;
  type?: string;
  value: string;
  onChange: (e: React.ChangeEvent<HTMLInputElement>) => void;
  placeholder?: string;
  required?: boolean;
  error?: string;
  id?: string;
}

const Input: React.FC<InputProps> = ({
  label,
  type = 'text',
  value,
  onChange,
  placeholder,
  required = false,
  error,
  id,
}) => {
  const { theme } = useTheme();
  const isDark = theme === 'dark';
  const uniqueId = id || `input-${label.toLowerCase().replace(/\s+/g, '-')}`;
  
  return (
    <div className="space-y-1">
      <label htmlFor={uniqueId} className={`block text-sm font-medium ${isDark ? 'text-slate-300' : 'text-slate-700'}`}>
        {label} {required && <span className="text-red-500">*</span>}
      </label>
      <input
        id={uniqueId}
        type={type}
        value={value}
        onChange={onChange}
        placeholder={placeholder}
        required={required}
        className={`w-full px-3 py-2 border rounded-md shadow-sm focus:outline-none focus:ring-2 focus:ring-slate-400
          ${isDark 
            ? 'bg-slate-700 border-slate-600 text-slate-200 placeholder-slate-400' 
            : 'bg-white border-slate-300 text-slate-800 placeholder-slate-400'}
          ${error ? 'border-red-500 focus:ring-red-500' : ''}`}
      />
      {error && <p className="text-red-500 text-xs mt-1">{error}</p>}
    </div>
  );
};

export default Input;