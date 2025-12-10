import { FileEdit, MapPin, Search, Settings, Trash2, Users } from 'lucide-react';
import React, { useState } from 'react';
import { useSpaces } from '../../context/SpaceContext';
import { useTheme } from '../../context/ThemeContext';
import { SpaceType } from '../../types';

interface SpacesListProps {
  onSpaceSelect: (id: string) => void;
}

// Traducción de tipos de espacio
const spaceTypeLabels: Record<SpaceType | 'all', string> = {
  'all': 'Todos los Espacios',
  'classroom': 'Aula',
  'laboratory': 'Laboratorio',
  'parking': 'Parqueadero',
  'office': 'Oficina',
  'conference': 'Sala de Conferencias',
  'auditorium': 'Auditorio',
  'outdoor': 'Espacio Exterior',
  'other': 'Otro'
};

const SpacesList: React.FC<SpacesListProps> = ({ onSpaceSelect }) => {
  const { spaces, deleteSpace } = useSpaces();
  const { theme } = useTheme();
  const isDark = theme === 'dark';
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedType, setSelectedType] = useState<SpaceType | 'all'>('all');
  const [showEquipmentModal, setShowEquipmentModal] = useState<string | null>(null);
  
  const spaceTypes: Array<SpaceType | 'all'> = [
    'all', 'classroom', 'laboratory', 'parking', 'office', 
    'conference', 'auditorium', 'outdoor', 'other'
  ];
  
  // Filter spaces by search and type
  const filteredSpaces = spaces.filter(space => {
    // Búsqueda en múltiples campos con manejo seguro de valores undefined/null
    const query = searchQuery.toLowerCase().trim();
    
    if (query) {
      const nameMatch = (space.name || '').toLowerCase().includes(query);
      const locationMatch = (space.location || '').toLowerCase().includes(query);
      const descriptionMatch = (space.description || '').toLowerCase().includes(query);
      // Buscar también en el ID (útil para búsquedas numéricas como "610")
      const idMatch = (space.id || '').toString().includes(query);
      // Buscar en características/features
      const featuresMatch = space.features?.some(f => 
        (f || '').toLowerCase().includes(query)
      ) || false;
      
      const matchesSearch = nameMatch || locationMatch || descriptionMatch || idMatch || featuresMatch;
      
      if (!matchesSearch) return false;
    }
    
    // Filtro por tipo
    const matchesType = selectedType === 'all' || space.type === selectedType;
    
    return matchesType;
  });

  // Obtener espacio para el modal de equipos
  const equipmentModalSpace = showEquipmentModal ? spaces.find(s => s.id === showEquipmentModal) : null;

  return (
    <div className="space-y-6">
      <div className={`rounded-xl shadow-sm border p-4 transition-colors ${
        isDark ? 'bg-slate-800 border-slate-700' : 'bg-white border-slate-200'
      }`}>
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
          <div className="flex items-center gap-4 flex-1">
            <div className="relative flex-1">
              <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none">
                <Search className={`h-4 w-4 ${isDark ? 'text-slate-500' : 'text-slate-400'}`} />
              </div>
              <input
                type="text"
                placeholder="Buscar por nombre, ubicación o número de aula (ej: 610)..."
                className={`pl-10 w-full pr-4 py-2 border rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-[#00acc9] transition-colors ${
                  isDark 
                    ? 'bg-slate-700 border-slate-600 text-slate-200 placeholder-slate-400 hover:bg-slate-600' 
                    : 'bg-slate-50 border-slate-200 text-slate-800 placeholder-slate-400 hover:bg-white'
                }`}
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
              />
            </div>
            
            <div className="flex-shrink-0">
              <select
                value={selectedType}
                onChange={(e) => setSelectedType(e.target.value as SpaceType | 'all')}
                className={`w-full sm:w-auto px-3 py-2 border rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-[#00acc9] transition-colors ${
                  isDark 
                    ? 'bg-slate-700 border-slate-600 text-slate-200 hover:bg-slate-600' 
                    : 'bg-slate-50 border-slate-200 text-slate-800 hover:bg-white'
                }`}
              >
                {spaceTypes.map(type => (
                  <option key={type} value={type}>
                    {spaceTypeLabels[type]}
                  </option>
                ))}
              </select>
            </div>
          </div>
          
          <div className={`flex items-center gap-2 text-sm ${isDark ? 'text-slate-400' : 'text-slate-600'}`}>
            <span className="font-semibold">{filteredSpaces.length}</span>
            <span>de</span>
            <span className="font-semibold">{spaces.length}</span>
            <span>espacios</span>
          </div>
        </div>
      </div>
      
      {filteredSpaces.length === 0 ? (
        <div className={`rounded-xl shadow-sm border p-6 text-center transition-colors ${
          isDark ? 'bg-slate-800 border-slate-700' : 'bg-white border-slate-200'
        }`}>
          <p className={isDark ? 'text-slate-400' : 'text-slate-500'}>
            {spaces.length === 0 
              ? "No se encontraron espacios. ¡Agrega tu primer espacio para comenzar!" 
              : "No hay espacios que coincidan con tu búsqueda."}
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {filteredSpaces.map(space => (
            <div 
              key={space.id}
              className={`rounded-lg shadow-sm border overflow-hidden transition-all hover:shadow-md ${
                isDark ? 'bg-slate-800 border-slate-700' : 'bg-white border-slate-200'
              }`}
            >
              <div 
                className="h-48 bg-slate-200 relative"
                style={{
                  backgroundImage: space.image ? `url(${space.image})` : undefined,
                  backgroundSize: 'cover',
                  backgroundPosition: 'center'
                }}
              >
                <div className="absolute top-2 right-2 flex gap-1">
                  <div className={`text-xs font-medium px-2 py-1 rounded ${
                    space.availability 
                      ? 'bg-[#80ba27] text-white' 
                      : 'bg-red-500 text-white'
                  }`}>
                    {space.availability ? 'Disponible' : 'No Disponible'}
                  </div>
                </div>
                <div className="absolute bottom-0 left-0 right-0 bg-gradient-to-t from-[#132740]/90 to-transparent p-4">
                  <div className="inline-block px-2 py-1 text-xs font-medium text-white bg-[#00acc9] rounded-md">
                    {spaceTypeLabels[space.type]}
                  </div>
                </div>
              </div>
              
              <div className="p-4">
                <h3 className={`text-lg font-semibold ${isDark ? 'text-slate-100' : 'text-[#132740]'}`}>{space.name}</h3>
                
                <div className={`flex items-center gap-4 mt-2 text-sm ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>
                  <div className="flex items-center gap-1">
                    <MapPin className="h-4 w-4" />
                    <span>{space.location}</span>
                  </div>
                  <div className="flex items-center gap-1">
                    <Users className="h-4 w-4" />
                    <span>{space.capacity} personas</span>
                  </div>
                </div>
                
                <p className={`mt-3 text-sm line-clamp-2 ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>
                  {space.description}
                </p>
                
                {/* Equipos/Características */}
                <div className="mt-3">
                  <div className="flex flex-wrap gap-1.5">
                    {space.features.slice(0, 3).map((feature, index) => (
                      <span 
                        key={index}
                        className="text-xs bg-[#00acc9]/10 text-[#00acc9] px-2 py-0.5 rounded"
                      >
                        {feature}
                      </span>
                    ))}
                    {space.features.length > 3 && (
                      <button
                        onClick={() => setShowEquipmentModal(space.id)}
                        className={`text-xs px-2 py-0.5 rounded ${
                          isDark 
                            ? 'bg-slate-700 text-slate-300 hover:bg-slate-600' 
                            : 'bg-slate-100 text-[#5f5e5e] hover:bg-slate-200'
                        }`}
                      >
                        +{space.features.length - 3} más
                      </button>
                    )}
                  </div>
                </div>
                
                {/* Acciones */}
                <div className={`mt-4 flex items-center justify-between border-t pt-3 ${
                  isDark ? 'border-slate-700' : 'border-slate-200'
                }`}>
                  <button
                    onClick={() => setShowEquipmentModal(space.id)}
                    className={`flex items-center gap-1 text-xs hover:text-[#00acc9] ${
                      isDark ? 'text-slate-400' : 'text-[#5f5e5e]'
                    }`}
                  >
                    <Settings className="h-3.5 w-3.5" />
                    Ver Equipos ({space.features.length})
                  </button>
                  
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => onSpaceSelect(space.id)}
                      className="p-1.5 text-[#00acc9] hover:bg-[#00acc9]/10 rounded-md"
                      title="Editar"
                    >
                      <FileEdit className="h-4 w-4" />
                    </button>
                    <button
                      onClick={() => {
                        if (window.confirm('¿Estás seguro de que deseas eliminar este espacio?')) {
                          deleteSpace(space.id);
                        }
                      }}
                      className="p-1.5 text-red-600 hover:bg-red-50 rounded-md"
                      title="Eliminar"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Modal de Equipos del Espacio */}
      {showEquipmentModal && equipmentModalSpace && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
          <div className={`rounded-lg shadow-xl max-w-md w-full ${
            isDark ? 'bg-slate-800' : 'bg-white'
          }`}>
            <div className={`p-4 border-b ${isDark ? 'border-slate-700' : 'border-slate-200'}`}>
              <h3 className={`text-lg font-semibold ${isDark ? 'text-slate-100' : 'text-[#132740]'}`}>
                Equipos de {equipmentModalSpace.name}
              </h3>
              <p className={`text-sm ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>
                {equipmentModalSpace.features.length} equipos/características
              </p>
            </div>
            
            <div className="p-4 max-h-[60vh] overflow-y-auto">
              {equipmentModalSpace.features.length === 0 ? (
                <p className={`text-center py-4 ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>
                  Este espacio no tiene equipos registrados.
                </p>
              ) : (
                <div className="flex flex-wrap gap-2">
                  {equipmentModalSpace.features.map((feature, index) => (
                    <span
                      key={index}
                      className="px-3 py-1.5 bg-[#00acc9]/10 text-[#00acc9] rounded-lg text-sm"
                    >
                      {feature}
                    </span>
                  ))}
                </div>
              )}
            </div>
            
            <div className={`p-4 border-t flex justify-end gap-2 ${isDark ? 'border-slate-700' : 'border-slate-200'}`}>
              <button
                onClick={() => {
                  setShowEquipmentModal(null);
                  onSpaceSelect(equipmentModalSpace.id);
                }}
                className="px-4 py-2 text-[#00acc9] hover:bg-[#00acc9]/10 rounded-md"
              >
                Editar Espacio
              </button>
              <button
                onClick={() => setShowEquipmentModal(null)}
                className={`px-4 py-2 rounded-md ${
                  isDark 
                    ? 'bg-slate-700 text-slate-200 hover:bg-slate-600' 
                    : 'bg-[#132740] text-white hover:bg-[#132740]/90'
                }`}
              >
                Cerrar
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default SpacesList;