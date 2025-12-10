import { AlertCircle, BarChart2, BookOpen, Building2, Calendar, CalendarDays, Car, CheckCircle, ChevronLeft, ChevronRight, Clock, Filter, GraduationCap, Layout, Lightbulb, Loader2, MapPin, Monitor, Plus, Ruler, Search, Settings, Sparkles, Trash2, Users, Wand2, X } from 'lucide-react';
import React, { useMemo, useState } from 'react';
import { useAI } from '../../context/AIContext';
import { useSpaces } from '../../context/SpaceContext';
import { useTheme } from '../../context/ThemeContext';
import apiClient from '../../services/apiClient';
import realtimeNotificationService from '../../services/realtimeNotificationService';
import Button from '../common/Button';
import SpaceLayoutVisualization from './SpaceLayoutVisualization';

// Lista de características/equipos disponibles para las aulas
const AVAILABLE_FEATURES = [
  { id: '01', name: 'Aire Acondicionado' },
  { id: '02', name: 'Calefacción' },
  { id: '03', name: 'Tarima' },
  { id: '04', name: 'Pizarra Blanca' },
  { id: '05', name: 'Retroproyector' },
  { id: '06', name: 'Televisión' },
  { id: '07', name: 'Conexión Red' },
  { id: '08', name: 'Sillas en Hilera' },
  { id: '09', name: 'Butacas' },
  { id: '10', name: 'Estudio Circuito Cerrado TV' },
  { id: '11', name: 'Ordenador' },
  { id: '12', name: 'Ventana' },
  { id: '13', name: 'Amplificadores' },
  { id: '14', name: 'Conexión Satélite' },
  { id: '15', name: 'Laboratorio Biología' },
  { id: '16', name: 'Laboratorio Química' },
  { id: '17', name: 'Laboratorio Informática' },
  { id: '18', name: 'Laboratorio Cocina' },
  { id: '19', name: 'Laboratorio Mantenim Aviación' },
  { id: '20', name: 'Laboratorio Médico' },
  { id: '21', name: 'Sala Entrevista Practicum' },
  { id: '22', name: 'Video Beam' },
  { id: '23', name: 'DVD' },
  { id: '24', name: 'Equipos de Laboratorio' },
  { id: '25', name: 'Acceso para Discapacitados' },
  { id: '26', name: 'Clínica' },
  { id: '27', name: 'Implementos Deportivos' },
  { id: '28', name: 'Sonido' },
  { id: '29', name: 'Otros' },
];

const DAYS_OF_WEEK = [
  { id: 'monday', name: 'Lunes', short: 'L' },
  { id: 'tuesday', name: 'Martes', short: 'M' },
  { id: 'wednesday', name: 'Miércoles', short: 'X' },
  { id: 'thursday', name: 'Jueves', short: 'J' },
  { id: 'friday', name: 'Viernes', short: 'V' },
  { id: 'saturday', name: 'Sábado', short: 'S' },
  { id: 'sunday', name: 'Domingo', short: 'D' },
];

const AIAssistant: React.FC = () => {
  const { getSpaceRecommendations, analyzeSpaceUsage, getOptimizationSuggestions, isProcessing } = useAI();
  const { spaces, updateSpace } = useSpaces();
  const { theme } = useTheme();
  const isDark = theme === 'dark';
  
  const [query, setQuery] = useState('');
  const [recommendations, setRecommendations] = useState<any[]>([]);
  const [analysis, setAnalysis] = useState<string | null>(null);
  const [selectedSpace, setSelectedSpace] = useState<any>(null);
  const [suggestions, setSuggestions] = useState<string[] | null>(null);
  const [activeTab, setActiveTab] = useState<'recommend' | 'analyze' | 'optimize' | 'smart' | 'layout'>('recommend');
  
  // Search filters
  const [filters, setFilters] = useState({
    type: '',
    minCapacity: '',
    maxCapacity: '',
    location: '',
    availability: 'all'
  });
  const [showFilters, setShowFilters] = useState(false);
  
  // Analysis pagination
  const [analysisPage, setAnalysisPage] = useState(1);
  const [sortBy, setSortBy] = useState<'name' | 'capacity' | 'type'>('name');
  const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('asc');
  const spacesPerPage = 6;
  
  // Reservation modal
  const [showReservation, setShowReservation] = useState(false);
  const [reservationData, setReservationData] = useState({
    spaceId: '',
    spaceName: '',
    spaceCapacity: 0,
    installationId: '',
    startDate: '',
    endDate: '',
    startTime: '',
    endTime: '',
    selectedDays: [] as string[],
    purpose: '',
    attendees: '',
    eventType: 'class' // class, meeting, event, other
  });
  const [reservationSuccess, setReservationSuccess] = useState(false);
  
  // Feature management modal
  const [showFeatureManager, setShowFeatureManager] = useState(false);
  const [featureManagerSpace, setFeatureManagerSpace] = useState<any>(null);
  const [selectedFeatures, setSelectedFeatures] = useState<string[]>([]);
  const [featureSaveSuccess, setFeatureSaveSuccess] = useState(false);

  // Smart Reservation states
  const [smartDescription, setSmartDescription] = useState('');
  const [smartCapacity, setSmartCapacity] = useState('');
  const [smartDate, setSmartDate] = useState('');
  const [smartTimeStart, setSmartTimeStart] = useState('');
  const [smartTimeEnd, setSmartTimeEnd] = useState('');
  const [smartEquipment, setSmartEquipment] = useState<string[]>([]);
  const [smartSpaceType, setSmartSpaceType] = useState('');
  const [smartAutoCreate, setSmartAutoCreate] = useState(true);
  const [smartResult, setSmartResult] = useState<any>(null);
  const [smartLoading, setSmartLoading] = useState(false);
  const [smartError, setSmartError] = useState<string | null>(null);

  // Multi-class scheduling states
  interface ClaseMateria {
    id: string;
    semestre: string;
    materia: string;
    numeroEstudiantes: number;
    diasSemana: string[];
    horaInicio: string;
    horaFin: string;
    fechaInicio: string;
    fechaFin: string;
    equipamientoRequerido: string[];
  }
  const [multiClasses, setMultiClasses] = useState<ClaseMateria[]>([]);
  const [multiClassMode, setMultiClassMode] = useState(false);
  const [multiClassResult, setMultiClassResult] = useState<any>(null);
  const [multiClassLoading, setMultiClassLoading] = useState(false);
  const [multiClassError, setMultiClassError] = useState<string | null>(null);

  const SEMESTERS = ['1', '2', '3', '4', '5', '6', '7', '8', '9', '10'];
  const DAYS_MAP = {
    'Lunes': 'monday',
    'Martes': 'tuesday',
    'Miércoles': 'wednesday',
    'Jueves': 'thursday',
    'Viernes': 'friday',
    'Sábado': 'saturday',
    'Domingo': 'sunday'
  };

  // Space Layout Analysis states
  const [layoutSpaceType, setLayoutSpaceType] = useState('aula');
  const [layoutMetros, setLayoutMetros] = useState('');
  const [layoutForma, setLayoutForma] = useState('rectangular');
  const [layoutLargo, setLayoutLargo] = useState('');
  const [layoutAncho, setLayoutAncho] = useState('');
  const [layoutElementos, setLayoutElementos] = useState<Array<{tipo: string, cantidad: number}>>([]);
  const [layoutIncluirInstructor, setLayoutIncluirInstructor] = useState(true);
  const [layoutAnchoPasillo, setLayoutAnchoPasillo] = useState('1.2');
  const [layoutVentanas, setLayoutVentanas] = useState('');
  const [layoutPuerta, setLayoutPuerta] = useState('');
  const [layoutRestricciones, setLayoutRestricciones] = useState('');
  // Para parqueaderos
  const [layoutVehiculos, setLayoutVehiculos] = useState('');
  const [layoutMotos, setLayoutMotos] = useState('');
  const [layoutDiscapacitados, setLayoutDiscapacitados] = useState('');
  // Resultado
  const [layoutResult, setLayoutResult] = useState<any>(null);
  const [layoutLoading, setLayoutLoading] = useState(false);
  const [layoutError, setLayoutError] = useState<string | null>(null);

  // Elementos disponibles para agregar según tipo de espacio
  const elementosDisponibles: Record<string, Array<{id: string, nombre: string, area: number}>> = {
    aula: [
      { id: 'computador', nombre: 'Computador/PC', area: 2.0 },
      { id: 'escritorio_estudiante', nombre: 'Escritorio estudiante', area: 1.5 },
      { id: 'silla', nombre: 'Silla', area: 0.5 },
      { id: 'pupitre', nombre: 'Pupitre', area: 1.2 },
      { id: 'proyector', nombre: 'Proyector', area: 1.0 },
      { id: 'pantalla', nombre: 'Pantalla/Pizarra digital', area: 3.0 },
      { id: 'pizarra', nombre: 'Pizarra tradicional', area: 4.0 },
    ],
    laboratorio: [
      { id: 'computador', nombre: 'Computador/PC', area: 2.0 },
      { id: 'mesa_laboratorio', nombre: 'Mesa de laboratorio', area: 4.0 },
      { id: 'equipo_laboratorio', nombre: 'Equipo de laboratorio', area: 2.0 },
      { id: 'silla', nombre: 'Silla/Banqueta', area: 0.5 },
      { id: 'proyector', nombre: 'Proyector', area: 1.0 },
    ],
    parqueadero: [
      { id: 'vehiculo', nombre: 'Espacio vehículo', area: 12.5 },
      { id: 'motocicleta', nombre: 'Espacio motocicleta', area: 2.5 },
      { id: 'vehiculo_discapacitado', nombre: 'Espacio discapacitado', area: 18.0 },
    ],
    auditorio: [
      { id: 'butacas', nombre: 'Butaca/Asiento', area: 0.8 },
      { id: 'silla', nombre: 'Silla apilable', area: 0.5 },
      { id: 'proyector', nombre: 'Proyector', area: 1.0 },
      { id: 'pantalla', nombre: 'Pantalla grande', area: 5.0 },
    ],
    oficina: [
      { id: 'escritorio_oficina', nombre: 'Escritorio de trabajo', area: 4.0 },
      { id: 'silla_oficina', nombre: 'Silla de oficina', area: 1.0 },
      { id: 'archivador', nombre: 'Archivador', area: 0.8 },
      { id: 'mesa_trabajo', nombre: 'Mesa de reuniones', area: 2.5 },
    ],
    sala_conferencias: [
      { id: 'mesa_trabajo', nombre: 'Mesa de conferencias', area: 2.5 },
      { id: 'silla_oficina', nombre: 'Silla ejecutiva', area: 1.0 },
      { id: 'proyector', nombre: 'Proyector', area: 1.0 },
      { id: 'pantalla', nombre: 'Pantalla', area: 3.0 },
      { id: 'televisor', nombre: 'TV/Monitor grande', area: 1.5 },
    ],
  };

  // Get unique types and locations for filters
  const spaceTypes = useMemo(() => {
    const types = [...new Set(spaces.map(s => s.type))];
    return types.sort();
  }, [spaces]);

  const spaceLocations = useMemo(() => {
    const locations = [...new Set(spaces.map(s => s.location).filter(Boolean))];
    return locations.sort();
  }, [spaces]);

  // Sorted and paginated spaces for analysis
  const sortedSpaces = useMemo(() => {
    let sorted = [...spaces];
    sorted.sort((a, b) => {
      let comparison = 0;
      if (sortBy === 'name') {
        comparison = a.name.localeCompare(b.name);
      } else if (sortBy === 'capacity') {
        comparison = a.capacity - b.capacity;
      } else if (sortBy === 'type') {
        comparison = a.type.localeCompare(b.type);
      }
      return sortOrder === 'asc' ? comparison : -comparison;
    });
    return sorted;
  }, [spaces, sortBy, sortOrder]);

  const totalPages = Math.ceil(sortedSpaces.length / spacesPerPage);
  const paginatedSpaces = sortedSpaces.slice(
    (analysisPage - 1) * spacesPerPage,
    analysisPage * spacesPerPage
  );

  // Filter spaces for search
  const filterSpaces = (spacesToFilter: any[]) => {
    return spacesToFilter.filter(space => {
      if (filters.type && space.type !== filters.type) return false;
      if (filters.minCapacity && space.capacity < parseInt(filters.minCapacity)) return false;
      if (filters.maxCapacity && space.capacity > parseInt(filters.maxCapacity)) return false;
      if (filters.location && !space.location?.toLowerCase().includes(filters.location.toLowerCase())) return false;
      if (filters.availability === 'available' && !space.availability) return false;
      if (filters.availability === 'occupied' && space.availability) return false;
      return true;
    });
  };

  const handleSearch = async () => {
    if (!query.trim() && !Object.values(filters).some(v => v && v !== 'all')) {
      return;
    }
    
    // First apply local filters
    let filtered = filterSpaces(spaces);
    
    // If there's a text query, also search by name/description
    if (query.trim()) {
      const queryLower = query.toLowerCase();
      filtered = filtered.filter(space => 
        space.name.toLowerCase().includes(queryLower) ||
        space.type.toLowerCase().includes(queryLower) ||
        space.location?.toLowerCase().includes(queryLower) ||
        space.features?.some((f: string) => f.toLowerCase().includes(queryLower))
      );
    }
    
    // Create recommendations from filtered results
    const recs = filtered.map((space, index) => ({
      spaceId: space.id,
      space: space,
      score: 10 - (index * 0.5),
      reason: generateRecommendationReason(space, query, filters)
    }));
    
    setRecommendations(recs.slice(0, 10));
    setAnalysis(null);
    setSuggestions(null);
  };

  const generateRecommendationReason = (space: any, query: string, filters: any) => {
    const reasons = [];
    if (query && space.name.toLowerCase().includes(query.toLowerCase())) {
      reasons.push(`Name matches "${query}"`);
    }
    if (filters.type && space.type === filters.type) {
      reasons.push(`Type: ${space.type}`);
    }
    if (filters.minCapacity || filters.maxCapacity) {
      reasons.push(`Capacity: ${space.capacity} people`);
    }
    if (space.availability) {
      reasons.push('Currently available');
    }
    if (space.features?.length > 0) {
      reasons.push(`Features: ${space.features.slice(0, 3).join(', ')}`);
    }
    return reasons.length > 0 ? reasons.join(' • ') : 'Matches your search criteria';
  };

  const handleSpaceAnalysis = async (spaceId: string) => {
    const space = spaces.find(s => s.id === spaceId);
    setSelectedSpace(space);
    const result = await analyzeSpaceUsage(spaceId);
    setAnalysis(result);
  };

  const handleOptimization = async () => {
    const result = await getOptimizationSuggestions();
    setSuggestions(result);
    setRecommendations([]);
    setAnalysis(null);
  };

  const openReservation = (space: any) => {
    setReservationData({
      spaceId: space.id,
      spaceName: space.name,
      spaceCapacity: space.capacity || 0,
      installationId: space.id,
      startDate: '',
      endDate: '',
      startTime: '',
      endTime: '',
      selectedDays: [],
      purpose: '',
      attendees: '',
      eventType: 'class'
    });
    setShowReservation(true);
    setReservationSuccess(false);
  };

  const [reservationError, setReservationError] = useState<string | null>(null);

  const handleReservation = async () => {
    setReservationError(null);
    
    // Validar horarios según los días seleccionados
    const scheduleValidation = validateMultipleDays(
      reservationData.startDate,
      reservationData.endDate,
      reservationData.selectedDays,
      reservationData.startTime,
      reservationData.endTime
    );

    if (!scheduleValidation.isValid) {
      setReservationError(scheduleValidation.error || 'Horario no válido');
      return;
    }

    try {
      // Crear la reserva en la API
      const response = await apiClient.post('/assignments', {
        space_id: parseInt(reservationData.spaceId),
        resource_id: 1, // Default resource
        fecha_inicio: `${reservationData.startDate}T${reservationData.startTime}:00`,
        fecha_fin: `${reservationData.endDate}T${reservationData.endTime}:00`,
        estado: 'pendiente',
        tipo: reservationData.eventType,
        proposito: reservationData.purpose,
        notas: `Asistentes: ${reservationData.attendees || 'No especificado'}. Días: ${reservationData.selectedDays.join(', ')}`
      });

      // Notificar la creación de la reserva
      realtimeNotificationService.notifyReservationCreated(
        reservationData.spaceName,
        response.data.id,
        reservationData.startDate
      );

      setReservationSuccess(true);
      setTimeout(() => {
        setShowReservation(false);
        setReservationSuccess(false);
        setReservationError(null);
      }, 2000);
    } catch (error: any) {
      console.error('Error creating reservation:', error);
      if (error.response?.status === 409) {
        setReservationError(`⚠️ Conflicto: ${error.response?.data?.detail || 'El espacio no está disponible en ese horario'}`);
      } else {
        setReservationError(error.response?.data?.detail || 'Error al crear la reserva');
      }
    }
  };

  const toggleDay = (dayId: string) => {
    setReservationData(prev => ({
      ...prev,
      selectedDays: prev.selectedDays.includes(dayId)
        ? prev.selectedDays.filter(d => d !== dayId)
        : [...prev.selectedDays, dayId]
    }));
  };

  // Feature management functions
  const openFeatureManager = (space: any) => {
    setFeatureManagerSpace(space);
    setSelectedFeatures(space.features || []);
    setShowFeatureManager(true);
    setFeatureSaveSuccess(false);
  };

  const toggleFeature = (featureName: string) => {
    setSelectedFeatures(prev => 
      prev.includes(featureName)
        ? prev.filter(f => f !== featureName)
        : [...prev, featureName]
    );
  };

  const saveFeatures = async () => {
    if (featureManagerSpace && updateSpace) {
      try {
        await updateSpace(featureManagerSpace.id, {
          ...featureManagerSpace,
          features: selectedFeatures
        });
        setFeatureSaveSuccess(true);
        setTimeout(() => {
          setShowFeatureManager(false);
          setFeatureSaveSuccess(false);
        }, 1500);
      } catch (error) {
        console.error('Error saving features:', error);
      }
    }
  };

  // Smart Reservation function
  const handleSmartReservation = async () => {
    if (!smartDescription.trim()) {
      setSmartError('Por favor, describe lo que necesitas');
      return;
    }

    setSmartLoading(true);
    setSmartError(null);
    setSmartResult(null);

    try {
      const response = await apiClient.post('/chatbot/smart-reservation', {
        descripcion: smartDescription,
        fecha_preferida: smartDate || null,
        hora_inicio_preferida: smartTimeStart || null,
        hora_fin_preferida: smartTimeEnd || null,
        capacidad_minima: smartCapacity ? parseInt(smartCapacity) : null,
        equipamiento_requerido: smartEquipment,
        tipo_espacio_preferido: smartSpaceType || null,
        crear_reserva: smartAutoCreate
      });

      setSmartResult(response.data);
      
      // Notificar creación de reserva si se creó automáticamente
      if (response.data?.reserva_creada) {
        realtimeNotificationService.notifyReservationCreated(
          response.data.reserva_creada.espacio_nombre || 'Espacio',
          response.data.reserva_creada.id,
          response.data.reserva_creada.fecha_inicio
        );
      }
    } catch (error: any) {
      console.error('Error en reserva inteligente:', error);
      if (error.response?.status === 409) {
        setSmartError(`⚠️ Conflicto de Horario:\n\n${error.response?.data?.detail || 'El espacio no está disponible en el horario solicitado.'}\n\nPor favor, intenta con otro horario o espacio.`);
      } else {
        setSmartError(error.response?.data?.detail || error.message || 'Error al conectar con el servidor');
      }
    } finally {
      setSmartLoading(false);
    }
  };

  const toggleSmartEquipment = (equipment: string) => {
    setSmartEquipment(prev =>
      prev.includes(equipment)
        ? prev.filter(e => e !== equipment)
        : [...prev, equipment]
    );
  };

  const clearSmartForm = () => {
    setSmartDescription('');
    setSmartCapacity('');
    setSmartDate('');
    setSmartTimeStart('');
    setSmartTimeEnd('');
    setSmartEquipment([]);
    setSmartSpaceType('');
    setSmartResult(null);
    setSmartError(null);
  };

  // Multi-class scheduling functions
  const addNewClass = () => {
    const newClass: ClaseMateria = {
      id: `class-${Date.now()}`,
      semestre: '1',
      materia: '',
      numeroEstudiantes: 0,
      diasSemana: [],
      horaInicio: '',
      horaFin: '',
      fechaInicio: '',
      fechaFin: '',
      equipamientoRequerido: []
    };
    setMultiClasses([...multiClasses, newClass]);
  };

  const removeClassByID = (id: string) => {
    setMultiClasses(multiClasses.filter(c => c.id !== id));
  };

  const updateClass = (id: string, field: keyof ClaseMateria, value: any) => {
    setMultiClasses(multiClasses.map(c => 
      c.id === id ? { ...c, [field]: value } : c
    ));
  };

  const toggleClassDay = (classId: string, day: string) => {
    setMultiClasses(multiClasses.map(c => {
      if (c.id === classId) {
        const dias = c.diasSemana.includes(day)
          ? c.diasSemana.filter(d => d !== day)
          : [...c.diasSemana, day];
        return { ...c, diasSemana: dias };
      }
      return c;
    }));
  };

  const toggleClassEquipment = (classId: string, equipment: string) => {
    setMultiClasses(multiClasses.map(c => {
      if (c.id === classId) {
        const equip = c.equipamientoRequerido.includes(equipment)
          ? c.equipamientoRequerido.filter(e => e !== equipment)
          : [...c.equipamientoRequerido, equipment];
        return { ...c, equipamientoRequerido: equip };
      }
      return c;
    }));
  };

  const handleMultiClassScheduling = async () => {
    if (multiClasses.length === 0) {
      setMultiClassError('Debes agregar al menos una clase');
      return;
    }

    // Validar que todas las clases tengan datos completos
    for (const clase of multiClasses) {
      if (!clase.materia.trim()) {
        setMultiClassError(`La clase de semestre ${clase.semestre} debe tener nombre de materia`);
        return;
      }
      if (clase.numeroEstudiantes <= 0) {
        setMultiClassError(`La clase "${clase.materia}" debe tener número de estudiantes válido`);
        return;
      }
      if (clase.diasSemana.length === 0) {
        setMultiClassError(`La clase "${clase.materia}" debe tener al menos un día seleccionado`);
        return;
      }
      if (!clase.horaInicio || !clase.horaFin) {
        setMultiClassError(`La clase "${clase.materia}" debe tener horario de inicio y fin`);
        return;
      }
      if (!clase.fechaInicio || !clase.fechaFin) {
        setMultiClassError(`La clase "${clase.materia}" debe tener fechas de inicio y fin`);
        return;
      }
    }

    setMultiClassLoading(true);
    setMultiClassError(null);
    setMultiClassResult(null);

    try {
      const response = await apiClient.post('/chatbot/multi-class-scheduling', {
        clases: multiClasses.map(c => ({
          semestre: c.semestre,
          materia: c.materia,
          numero_estudiantes: c.numeroEstudiantes,
          dias_semana: c.diasSemana,
          hora_inicio: c.horaInicio,
          hora_fin: c.horaFin,
          fecha_inicio: c.fechaInicio,
          fecha_fin: c.fechaFin,
          equipamiento_requerido: c.equipamientoRequerido
        }))
      });

      setMultiClassResult(response.data);
      
      // Notificar creación de reservas si se crearon clases
      if (response.data?.clases_agendadas?.length > 0) {
        response.data.clases_agendadas.forEach((clase: any) => {
          realtimeNotificationService.notifyReservationCreated(
            clase.espacio_nombre || 'Espacio',
            clase.reserva_id || 0,
            clase.fecha_inicio
          );
        });
      }
    } catch (error: any) {
      console.error('Error en agendamiento múltiple:', error);
      const errorMessage = error.response?.data?.detail || error.message || 'Error al conectar con el servidor';
      setMultiClassError(errorMessage);
    } finally {
      setMultiClassLoading(false);
    }
  };

  const clearMultiClassForm = () => {
    setMultiClasses([]);
    setMultiClassResult(null);
    setMultiClassError(null);
    setMultiClassMode(false);
  };

  // Space Layout Analysis functions
  const handleLayoutAnalysis = async () => {
    if (!layoutMetros || parseFloat(layoutMetros) <= 0) {
      setLayoutError('Por favor, ingresa los metros cuadrados del espacio');
      return;
    }

    if (layoutSpaceType !== 'parqueadero' && layoutElementos.length === 0) {
      setLayoutError('Por favor, agrega al menos un elemento a distribuir');
      return;
    }

    setLayoutLoading(true);
    setLayoutError(null);
    setLayoutResult(null);

    try {
      const requestBody: any = {
        tipo_espacio: layoutSpaceType,
        metros_cuadrados: parseFloat(layoutMetros),
        forma: layoutForma,
        largo: layoutLargo ? parseFloat(layoutLargo) : null,
        ancho: layoutAncho ? parseFloat(layoutAncho) : null,
        elementos: layoutElementos.map(e => ({ tipo: e.tipo, cantidad: e.cantidad })),
        incluir_espacio_instructor: layoutIncluirInstructor,
        incluir_pasillos: true,
        ancho_pasillo_minimo: parseFloat(layoutAnchoPasillo) || 1.2,
        ventanas_en: layoutVentanas || null,
        puerta_en: layoutPuerta || null,
        restricciones_adicionales: layoutRestricciones || null,
      };

      // Para parqueaderos, agregar campos específicos
      if (layoutSpaceType === 'parqueadero') {
        requestBody.espacios_vehiculos = layoutVehiculos ? parseInt(layoutVehiculos) : null;
        requestBody.espacios_motos = layoutMotos ? parseInt(layoutMotos) : null;
        requestBody.espacios_discapacitados = layoutDiscapacitados ? parseInt(layoutDiscapacitados) : null;
      }

      const response = await apiClient.post('/chatbot/analyze-space-layout', requestBody);

      setLayoutResult(response.data);
    } catch (error: any) {
      console.error('Error en análisis de espacio:', error);
      setLayoutError(error.response?.data?.detail || error.message || 'Error al conectar con el servidor');
    } finally {
      setLayoutLoading(false);
    }
  };

  const addLayoutElemento = (tipo: string) => {
    const existing = layoutElementos.find(e => e.tipo === tipo);
    if (existing) {
      setLayoutElementos(prev => 
        prev.map(e => e.tipo === tipo ? { ...e, cantidad: e.cantidad + 1 } : e)
      );
    } else {
      setLayoutElementos(prev => [...prev, { tipo, cantidad: 1 }]);
    }
  };

  const updateLayoutElementoCantidad = (tipo: string, cantidad: number) => {
    if (cantidad <= 0) {
      setLayoutElementos(prev => prev.filter(e => e.tipo !== tipo));
    } else {
      setLayoutElementos(prev => 
        prev.map(e => e.tipo === tipo ? { ...e, cantidad } : e)
      );
    }
  };

  const removeLayoutElemento = (tipo: string) => {
    setLayoutElementos(prev => prev.filter(e => e.tipo !== tipo));
  };

  const clearLayoutForm = () => {
    setLayoutSpaceType('aula');
    setLayoutMetros('');
    setLayoutForma('rectangular');
    setLayoutLargo('');
    setLayoutAncho('');
    setLayoutElementos([]);
    setLayoutIncluirInstructor(true);
    setLayoutAnchoPasillo('1.2');
    setLayoutVentanas('');
    setLayoutPuerta('');
    setLayoutRestricciones('');
    setLayoutVehiculos('');
    setLayoutMotos('');
    setLayoutDiscapacitados('');
    setLayoutResult(null);
    setLayoutError(null);
  };

  const calcularAreaEstimada = () => {
    let areaTotal = 0;
    const elementos = elementosDisponibles[layoutSpaceType] || [];
    
    layoutElementos.forEach(item => {
      const elementoInfo = elementos.find(e => e.id === item.tipo);
      if (elementoInfo) {
        areaTotal += elementoInfo.area * item.cantidad;
      }
    });

    if (layoutIncluirInstructor && ['aula', 'laboratorio', 'sala_conferencias'].includes(layoutSpaceType)) {
      areaTotal += 8; // Espacio instructor
    }

    // Para parqueaderos
    if (layoutSpaceType === 'parqueadero') {
      if (layoutVehiculos) areaTotal += parseInt(layoutVehiculos) * 12.5;
      if (layoutMotos) areaTotal += parseInt(layoutMotos) * 2.5;
      if (layoutDiscapacitados) areaTotal += parseInt(layoutDiscapacitados) * 18;
    }

    return areaTotal;
  };

  const clearFilters = () => {
    setFilters({
      type: '',
      minCapacity: '',
      maxCapacity: '',
      location: '',
      availability: 'all'
    });
    setQuery('');
    setRecommendations([]);
  };

  return (
    <div className="space-y-6">
      <div className={`rounded-lg shadow-sm border p-6 ${isDark ? 'bg-slate-800 border-slate-700' : 'bg-white border-slate-200'}`}>
        <h2 className={`text-xl font-semibold mb-4 ${isDark ? 'text-slate-100' : 'text-[#132740]'}`}>
          Asistente IA de Espacios
        </h2>
        <p className={`mb-6 ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>
          Obtén recomendaciones con IA, analiza tus espacios y descubre oportunidades de optimización.
        </p>
        
        {/* Tabs */}
        <div className={`flex flex-wrap border-b mb-6 ${isDark ? 'border-slate-700' : 'border-slate-200'}`}>
          <button
            onClick={() => setActiveTab('recommend')}
            className={`px-4 py-2 font-medium text-sm -mb-px ${
              activeTab === 'recommend'
                ? 'text-[#00acc9] border-b-2 border-[#00acc9]'
                : isDark ? 'text-slate-400 hover:text-slate-200' : 'text-[#5f5e5e] hover:text-[#132740]'
            }`}
          >
            <div className="flex items-center">
              <Search className="h-4 w-4 mr-2" />
              Buscar Espacios
            </div>
          </button>
          
          <button
            onClick={() => setActiveTab('analyze')}
            className={`px-4 py-2 font-medium text-sm -mb-px ${
              activeTab === 'analyze'
                ? 'text-[#00acc9] border-b-2 border-[#00acc9]'
                : isDark ? 'text-slate-400 hover:text-slate-200' : 'text-[#5f5e5e] hover:text-[#132740]'
            }`}
          >
            <div className="flex items-center">
              <BarChart2 className="h-4 w-4 mr-2" />
              Análisis
            </div>
          </button>
          
          <button
            onClick={() => setActiveTab('optimize')}
            className={`px-4 py-2 font-medium text-sm -mb-px ${
              activeTab === 'optimize'
                ? 'text-[#00acc9] border-b-2 border-[#00acc9]'
                : isDark ? 'text-slate-400 hover:text-slate-200' : 'text-[#5f5e5e] hover:text-[#132740]'
            }`}
          >
            <div className="flex items-center">
              <Lightbulb className="h-4 w-4 mr-2" />
              Optimización
            </div>
          </button>
          
          <button
            onClick={() => setActiveTab('smart')}
            className={`px-4 py-2 font-medium text-sm -mb-px ${
              activeTab === 'smart'
                ? 'text-[#00acc9] border-b-2 border-[#00acc9]'
                : isDark ? 'text-slate-400 hover:text-slate-200' : 'text-[#5f5e5e] hover:text-[#132740]'
            }`}
          >
            <div className="flex items-center">
              <Wand2 className="h-4 w-4 mr-2" />
              <Sparkles className="h-3 w-3 mr-1 text-[#cad400]" />
              Reserva IA
            </div>
          </button>
          
          <button
            onClick={() => setActiveTab('layout')}
            className={`px-4 py-2 font-medium text-sm -mb-px ${
              activeTab === 'layout'
                ? 'text-[#80ba27] border-b-2 border-[#80ba27]'
                : isDark ? 'text-slate-400 hover:text-slate-200' : 'text-[#5f5e5e] hover:text-[#132740]'
            }`}
          >
            <div className="flex items-center">
              <Layout className="h-4 w-4 mr-2" />
              <Ruler className="h-3 w-3 mr-1 text-[#80ba27]" />
              Diseño Espacio
            </div>
          </button>
        </div>
        
        {/* Tab Content */}
        {activeTab === 'recommend' && (
          <div className="space-y-4">
            {/* Search bar with filter toggle */}
            <div className="flex gap-2">
              <input
                type="text"
                placeholder="Search by name, type, or features..."
                className={`flex-1 px-4 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-[#00acc9] ${
                  isDark ? 'bg-slate-700 border-slate-600 text-slate-200 placeholder-slate-400' : 'bg-white border-slate-300 text-[#132740]'
                }`}
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleSearch()}
              />
              <Button
                variant="secondary"
                onClick={() => setShowFilters(!showFilters)}
                icon={<Filter className="h-4 w-4" />}
              >
                Filters
              </Button>
              <Button
                onClick={handleSearch}
                disabled={isProcessing}
                loading={isProcessing}
              >
                Search
              </Button>
            </div>
            
            {/* Advanced filters */}
            {showFilters && (
              <div className={`p-4 rounded-lg ${isDark ? 'bg-slate-700' : 'bg-slate-50'}`}>
                <div className="grid grid-cols-1 md:grid-cols-3 lg:grid-cols-5 gap-4">
                  <div>
                    <label className={`block text-sm font-medium mb-1 ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                      Type
                    </label>
                    <select
                      value={filters.type}
                      onChange={(e) => setFilters({...filters, type: e.target.value})}
                      className={`w-full px-3 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-[#00acc9] ${
                        isDark ? 'bg-slate-600 border-slate-500 text-slate-200' : 'bg-white border-slate-300 text-[#132740]'
                      }`}
                    >
                      <option value="">All Types</option>
                      {spaceTypes.map(type => (
                        <option key={type} value={type}>{type}</option>
                      ))}
                    </select>
                  </div>
                  
                  <div>
                    <label className={`block text-sm font-medium mb-1 ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                      Min Capacity
                    </label>
                    <input
                      type="number"
                      value={filters.minCapacity}
                      onChange={(e) => setFilters({...filters, minCapacity: e.target.value})}
                      placeholder="Min"
                      className={`w-full px-3 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-[#00acc9] ${
                        isDark ? 'bg-slate-600 border-slate-500 text-slate-200' : 'bg-white border-slate-300 text-[#132740]'
                      }`}
                    />
                  </div>
                  
                  <div>
                    <label className={`block text-sm font-medium mb-1 ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                      Max Capacity
                    </label>
                    <input
                      type="number"
                      value={filters.maxCapacity}
                      onChange={(e) => setFilters({...filters, maxCapacity: e.target.value})}
                      placeholder="Max"
                      className={`w-full px-3 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-[#00acc9] ${
                        isDark ? 'bg-slate-600 border-slate-500 text-slate-200' : 'bg-white border-slate-300 text-[#132740]'
                      }`}
                    />
                  </div>
                  
                  <div>
                    <label className={`block text-sm font-medium mb-1 ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                      Location
                    </label>
                    <select
                      value={filters.location}
                      onChange={(e) => setFilters({...filters, location: e.target.value})}
                      className={`w-full px-3 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-[#00acc9] ${
                        isDark ? 'bg-slate-600 border-slate-500 text-slate-200' : 'bg-white border-slate-300 text-[#132740]'
                      }`}
                    >
                      <option value="">All Locations</option>
                      {spaceLocations.map(loc => (
                        <option key={loc} value={loc}>{loc}</option>
                      ))}
                    </select>
                  </div>
                  
                  <div>
                    <label className={`block text-sm font-medium mb-1 ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                      Availability
                    </label>
                    <select
                      value={filters.availability}
                      onChange={(e) => setFilters({...filters, availability: e.target.value})}
                      className={`w-full px-3 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-[#00acc9] ${
                        isDark ? 'bg-slate-600 border-slate-500 text-slate-200' : 'bg-white border-slate-300 text-[#132740]'
                      }`}
                    >
                      <option value="all">All</option>
                      <option value="available">Available Only</option>
                      <option value="occupied">Occupied Only</option>
                    </select>
                  </div>
                </div>
                
                <div className="mt-4 flex justify-end">
                  <Button variant="secondary" size="sm" onClick={clearFilters}>
                    Clear Filters
                  </Button>
                </div>
              </div>
            )}
            
            {/* Results */}
            {isProcessing ? (
              <div className="text-center py-10">
                <Loader2 className="h-10 w-10 text-[#00acc9] animate-spin mx-auto mb-4" />
                <p className={`${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>Searching spaces...</p>
              </div>
            ) : recommendations.length > 0 ? (
              <div className="space-y-4 pt-2">
                <div className="flex justify-between items-center">
                  <h3 className={`text-md font-medium ${isDark ? 'text-white' : 'text-[#132740]'}`}>
                    Found {recommendations.length} Space{recommendations.length !== 1 ? 's' : ''}
                  </h3>
                </div>
                
                <div className="grid gap-4">
                  {recommendations.map((rec, index) => (
                    <div 
                      key={index}
                      className={`border rounded-lg p-4 hover:shadow-md transition-shadow ${isDark ? 'border-slate-600 bg-slate-700/50' : 'border-slate-200'}`}
                    >
                      <div className="flex justify-between items-start">
                        <div className="flex-1">
                          <div className="flex items-center gap-2">
                            <Building2 className="h-5 w-5 text-[#00acc9]" />
                            <h4 className={`font-medium text-lg ${isDark ? 'text-white' : 'text-[#132740]'}`}>
                              {rec.space?.name}
                            </h4>
                            {rec.space?.availability && (
                              <span className="bg-[#80ba27]/10 text-[#80ba27] text-xs px-2 py-0.5 rounded-full font-medium">
                                Available
                              </span>
                            )}
                          </div>
                          
                          <div className={`flex items-center mt-2 text-sm flex-wrap gap-x-4 gap-y-1 ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>
                            <span className="flex items-center">
                              <span className="font-medium mr-1">Type:</span>
                              {rec.space?.type}
                            </span>
                            <span className="flex items-center">
                              <MapPin className="h-4 w-4 mr-1" />
                              {rec.space?.location || 'N/A'}
                            </span>
                            <span className="flex items-center">
                              <Users className="h-4 w-4 mr-1" />
                              Capacity: {rec.space?.capacity}
                            </span>
                          </div>
                          
                          <p className={`mt-2 text-sm ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>
                            {rec.reason}
                          </p>
                          
                          {rec.space?.features && rec.space.features.length > 0 && (
                            <div className="mt-3 flex flex-wrap gap-1">
                              {rec.space.features.slice(0, 5).map((feature: string, i: number) => (
                                <span 
                                  key={i}
                                  className={`text-xs px-2 py-0.5 rounded ${isDark ? 'bg-slate-600 text-slate-300' : 'bg-slate-100 text-[#5f5e5e]'}`}
                                >
                                  {feature}
                                </span>
                              ))}
                              {rec.space.features.length > 5 && (
                                <span className={`text-xs px-2 py-0.5 rounded ${isDark ? 'bg-slate-600 text-slate-300' : 'bg-slate-100 text-[#5f5e5e]'}`}>
                                  +{rec.space.features.length - 5} more
                                </span>
                              )}
                            </div>
                          )}
                        </div>
                        
                        <div className="ml-4 flex flex-col gap-2">
                          <Button
                            size="sm"
                            onClick={() => openReservation(rec.space)}
                            icon={<Calendar className="h-4 w-4" />}
                          >
                            Reservar
                          </Button>
                          <Button
                            variant="secondary"
                            size="sm"
                            onClick={() => openFeatureManager(rec.space)}
                            icon={<Settings className="h-4 w-4" />}
                          >
                            Equipos
                          </Button>
                          <Button
                            variant="secondary"
                            size="sm"
                            onClick={() => {
                              setActiveTab('analyze');
                              handleSpaceAnalysis(rec.space?.id);
                            }}
                          >
                            Analizar
                          </Button>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ) : query || Object.values(filters).some(v => v && v !== 'all') ? (
              <div className="text-center py-10">
                <p className={`${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>No spaces found matching your criteria</p>
                <Button variant="secondary" size="sm" className="mt-4" onClick={clearFilters}>
                  Clear Filters
                </Button>
              </div>
            ) : (
              <div className={`text-center py-10 ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>
                <Search className="h-12 w-12 mx-auto mb-4 opacity-50" />
                <p>Enter search terms or use filters to find spaces</p>
              </div>
            )}
          </div>
        )}
        
        {activeTab === 'analyze' && (
          <div className="space-y-4">
            {/* Sort controls */}
            <div className="flex justify-between items-center mb-4">
              <div className={`text-sm ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>
                Showing {paginatedSpaces.length} of {spaces.length} spaces
              </div>
              <div className="flex items-center gap-4">
                <div className="flex items-center gap-2">
                  <label className={`text-sm ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>Sort by:</label>
                  <select
                    value={sortBy}
                    onChange={(e) => setSortBy(e.target.value as 'name' | 'capacity' | 'type')}
                    className={`px-2 py-1 border rounded text-sm focus:ring-[#00acc9] ${isDark ? 'bg-slate-700 border-slate-600 text-white' : 'border-slate-300 text-[#132740]'}`}
                  >
                    <option value="name">Name</option>
                    <option value="capacity">Capacity</option>
                    <option value="type">Type</option>
                  </select>
                  <button
                    onClick={() => setSortOrder(sortOrder === 'asc' ? 'desc' : 'asc')}
                    className={`p-1 rounded ${isDark ? 'hover:bg-slate-600 text-slate-300' : 'hover:bg-slate-100'}`}
                    title={sortOrder === 'asc' ? 'Ascending' : 'Descending'}
                  >
                    {sortOrder === 'asc' ? '↑' : '↓'}
                  </button>
                </div>
              </div>
            </div>
            
            {/* Space cards grid */}
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
              {spaces.length === 0 ? (
                <div className="md:col-span-2 lg:col-span-3 text-center py-10">
                  <p className={`${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>No spaces available for analysis</p>
                </div>
              ) : (
                paginatedSpaces.map(space => (
                  <div 
                    key={space.id}
                    className={`border rounded-lg p-4 cursor-pointer transition-all ${
                      selectedSpace?.id === space.id 
                        ? 'border-[#00acc9] bg-[#00acc9]/5' 
                        : isDark ? 'border-slate-600 hover:border-[#00acc9]' : 'border-slate-200 hover:border-[#00acc9]'
                    }`}
                    onClick={() => handleSpaceAnalysis(space.id)}
                  >
                    <div className="flex justify-between items-start">
                      <h4 className={`font-medium ${isDark ? 'text-white' : 'text-[#132740]'}`}>{space.name}</h4>
                      {space.availability ? (
                        <span className="text-xs bg-[#80ba27]/10 text-[#80ba27] px-2 py-0.5 rounded font-medium">
                          Available
                        </span>
                      ) : (
                        <span className="text-xs bg-red-100 text-red-700 px-2 py-0.5 rounded">
                          Occupied
                        </span>
                      )}
                    </div>
                    <p className={`text-sm mt-1 ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>
                      {space.type} • Capacity: {space.capacity}
                    </p>
                    <p className={`text-xs mt-1 ${isDark ? 'text-slate-500' : 'text-[#5f5e5e]'}`}>
                      {space.location}
                    </p>
                  </div>
                ))
              )}
            </div>
            
            {/* Pagination */}
            {totalPages > 1 && (
              <div className="flex justify-center items-center gap-2 mt-6">
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => setAnalysisPage(p => Math.max(1, p - 1))}
                  disabled={analysisPage === 1}
                  icon={<ChevronLeft className="h-4 w-4" />}
                >
                  Previous
                </Button>
                <span className={`text-sm px-4 ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>
                  Page {analysisPage} of {totalPages}
                </span>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => setAnalysisPage(p => Math.min(totalPages, p + 1))}
                  disabled={analysisPage === totalPages}
                >
                  Next
                  <ChevronRight className="h-4 w-4 ml-1" />
                </Button>
              </div>
            )}
            
            {/* Analysis results */}
            {isProcessing ? (
              <div className="text-center py-10">
                <Loader2 className="h-10 w-10 text-[#00acc9] animate-spin mx-auto mb-4" />
                <p className={`${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>Analyzing space usage...</p>
              </div>
            ) : analysis && selectedSpace ? (
              <div className={`mt-6 p-6 rounded-lg border ${isDark ? 'bg-[#00acc9]/10 border-[#00acc9]/30' : 'bg-[#00acc9]/5 border-[#00acc9]/20'}`}>
                <div className="flex justify-between items-start mb-4">
                  <div>
                    <h3 className={`text-lg font-semibold ${isDark ? 'text-white' : 'text-[#132740]'}`}>
                      Análisis: {selectedSpace.name}
                    </h3>
                    <p className={`text-sm ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>
                      {selectedSpace.type} • {selectedSpace.location} • Capacidad: {selectedSpace.capacity}
                    </p>
                  </div>
                  <div className="flex gap-2">
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => openFeatureManager(selectedSpace)}
                      icon={<Settings className="h-4 w-4" />}
                    >
                      Gestionar Equipos
                    </Button>
                    <Button
                      size="sm"
                      onClick={() => openReservation(selectedSpace)}
                      icon={<Calendar className="h-4 w-4" />}
                    >
                      Reservar
                    </Button>
                  </div>
                </div>
                
                {/* Features display */}
                {selectedSpace.features && selectedSpace.features.length > 0 && (
                  <div className={`mb-4 p-3 rounded-lg ${isDark ? 'bg-slate-700/50' : 'bg-white/50'}`}>
                    <h4 className={`text-sm font-medium mb-2 ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>
                      Equipos y Características:
                    </h4>
                    <div className="flex flex-wrap gap-1">
                      {selectedSpace.features.map((feature: string, i: number) => (
                        <span 
                          key={i}
                          className="text-xs bg-[#00acc9]/10 text-[#00acc9] px-2 py-1 rounded font-medium"
                        >
                          {feature}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
                
                <div className="prose prose-sm max-w-none">
                  <p className={`whitespace-pre-line ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>{analysis}</p>
                </div>
              </div>
            ) : null}
          </div>
        )}
        
        {activeTab === 'optimize' && (
          <div className="space-y-4">
            <div className="flex justify-center">
              <Button
                onClick={handleOptimization}
                disabled={isProcessing}
                loading={isProcessing}
                size="lg"
                icon={<Lightbulb className="h-5 w-5" />}
              >
                Generate Optimization Insights
              </Button>
            </div>
            
            {isProcessing ? (
              <div className="text-center py-10">
                <Loader2 className="h-10 w-10 text-[#00acc9] animate-spin mx-auto mb-4" />
                <p className={`${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>Generating optimization suggestions...</p>
              </div>
            ) : suggestions ? (
              <div className="mt-6">
                <h3 className={`text-md font-medium mb-4 ${isDark ? 'text-white' : 'text-[#132740]'}`}>
                  Optimization Suggestions ({suggestions.length})
                </h3>
                <div className="space-y-3">
                  {suggestions.map((suggestion, index) => (
                    <div 
                      key={index}
                      className={`p-4 rounded-lg border flex items-start gap-3 ${isDark ? 'bg-[#00acc9]/10 border-[#00acc9]/30' : 'bg-[#00acc9]/5 border-[#00acc9]/20'}`}
                    >
                      <div className="flex-shrink-0 w-8 h-8 bg-[#00acc9]/10 rounded-full flex items-center justify-center text-[#00acc9] font-semibold text-sm">
                        {index + 1}
                      </div>
                      <p className={`flex-1 ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>{suggestion}</p>
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              <div className={`text-center py-10 ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>
                <Lightbulb className="h-12 w-12 mx-auto mb-4 opacity-50" />
                <p>Click the button above to generate AI-powered optimization insights</p>
              </div>
            )}
          </div>
        )}

        {/* Smart Reservation Tab */}
        {activeTab === 'smart' && (
          <div className="space-y-6">
            {/* Header */}
            <div className="bg-[#132740] rounded-lg p-6 text-white">
              <div className="flex items-center gap-3 mb-2">
                <Wand2 className="h-8 w-8" />
                <Sparkles className="h-5 w-5 text-[#cad400]" />
                <h3 className="text-xl font-bold">Reserva Inteligente con IA</h3>
              </div>
              <p className="text-slate-300">
                {multiClassMode 
                  ? 'Agenda múltiples clases y la IA gestionará los horarios para evitar conflictos'
                  : 'Describe lo que necesitas en lenguaje natural y la IA encontrará y reservará automáticamente el mejor espacio disponible'}
              </p>
            </div>

            {/* Mode Toggle */}
            <div className="flex justify-center">
              <div className={`inline-flex rounded-lg p-1 ${isDark ? 'bg-slate-700' : 'bg-slate-200'}`}>
                <button
                  onClick={() => setMultiClassMode(false)}
                  className={`px-4 py-2 rounded-md text-sm font-medium transition-colors ${
                    !multiClassMode
                      ? isDark ? 'bg-slate-600 text-[#00acc9] shadow' : 'bg-white text-[#00acc9] shadow'
                      : isDark ? 'text-slate-400' : 'text-[#5f5e5e]'
                  }`}
                >
                  Reserva Simple
                </button>
                <button
                  onClick={() => setMultiClassMode(true)}
                  className={`px-4 py-2 rounded-md text-sm font-medium transition-colors ${
                    multiClassMode
                      ? isDark ? 'bg-slate-600 text-[#00acc9] shadow' : 'bg-white text-[#00acc9] shadow'
                      : isDark ? 'text-slate-400' : 'text-[#5f5e5e]'
                  }`}
                >
                  Agendamiento Múltiple
                </button>
              </div>
            </div>

            {/* Simple Mode (Original) */}
            {!multiClassMode && (
              <>
                {/* Main Form */}
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                  {/* Left Column - Description */}
                  <div className="space-y-4">
                    <div>
                      <label className={`block text-sm font-medium mb-2 ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                        <Sparkles className="h-4 w-4 inline mr-2 text-[#00acc9]" />
                        Describe lo que necesitas
                      </label>
                      <textarea
                        value={smartDescription}
                        onChange={(e) => setSmartDescription(e.target.value)}
                        placeholder="Ej: Necesito un aula para 20 estudiantes con proyector para una clase de programación el lunes de 8 a 10 de la mañana..."
                        className={`w-full px-4 py-3 border rounded-lg focus:outline-none focus:ring-2 focus:ring-[#00acc9] h-32 resize-none ${isDark ? 'bg-slate-700 border-slate-600 text-white placeholder-slate-400' : 'bg-white border-slate-300 text-[#132740]'}`}
                      />
                      <p className={`text-xs mt-1 ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>
                        La IA interpretará tu descripción para encontrar el espacio ideal
                      </p>
                    </div>

                    {/* Quick equipment selection */}
                    <div>
                      <label className={`block text-sm font-medium mb-2 ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                        Equipamiento requerido (opcional)
                      </label>
                      <div className="flex flex-wrap gap-2">
                        {['Video Beam', 'Pizarra Blanca', 'Ordenador', 'Aire Acondicionado', 'Sonido', 'Conexión Red'].map(eq => (
                          <button
                            key={eq}
                            onClick={() => toggleSmartEquipment(eq)}
                            className={`px-3 py-1.5 text-sm rounded-full transition-colors ${
                              smartEquipment.includes(eq)
                                ? 'bg-[#00acc9] text-white'
                                : isDark ? 'bg-slate-700 text-slate-300 hover:bg-slate-600' : 'bg-slate-100 text-[#5f5e5e] hover:bg-slate-200'
                            }`}
                          >
                            {eq}
                          </button>
                        ))}
                      </div>
                    </div>
                  </div>

                  {/* Right Column - Optional Details */}
                  <div className="space-y-4">
                    <div className="grid grid-cols-2 gap-4">
                      <div>
                        <label className={`block text-sm font-medium mb-1 ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                          <Users className="h-4 w-4 inline mr-1" />
                          Capacidad mínima
                        </label>
                        <input
                          type="number"
                          value={smartCapacity}
                          onChange={(e) => setSmartCapacity(e.target.value)}
                          placeholder="Ej: 20"
                          className={`w-full px-3 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-[#00acc9] ${isDark ? 'bg-slate-700 border-slate-600 text-white' : 'bg-white border-slate-300 text-[#132740]'}`}
                        />
                      </div>
                      <div>
                        <label className={`block text-sm font-medium mb-1 ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                          <Building2 className="h-4 w-4 inline mr-1" />
                          Tipo de espacio
                        </label>
                        <select
                          value={smartSpaceType}
                          onChange={(e) => setSmartSpaceType(e.target.value)}
                          className={`w-full px-3 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-[#00acc9] ${isDark ? 'bg-slate-700 border-slate-600 text-white' : 'bg-white border-slate-300 text-[#132740]'}`}
                        >
                          <option value="">Cualquiera</option>
                          <option value="aula">Aula</option>
                          <option value="laboratorio">Laboratorio</option>
                          <option value="auditorio">Auditorio</option>
                          <option value="sala">Sala de reuniones</option>
                        </select>
                      </div>
                    </div>

                    <div>
                      <label className={`block text-sm font-medium mb-1 ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                        <Calendar className="h-4 w-4 inline mr-1" />
                        Fecha preferida
                      </label>
                      <input
                        type="date"
                        value={smartDate}
                        onChange={(e) => setSmartDate(e.target.value)}
                        className={`w-full px-3 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-[#00acc9] ${isDark ? 'bg-slate-700 border-slate-600 text-white' : 'bg-white border-slate-300 text-[#132740]'}`}
                      />
                    </div>

                    <div className="grid grid-cols-2 gap-4">
                      <div>
                        <label className={`block text-sm font-medium mb-1 ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                          <Clock className="h-4 w-4 inline mr-1" />
                          Hora inicio
                        </label>
                        <input
                          type="time"
                          value={smartTimeStart}
                          onChange={(e) => setSmartTimeStart(e.target.value)}
                          className={`w-full px-3 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-[#00acc9] ${isDark ? 'bg-slate-700 border-slate-600 text-white' : 'bg-white border-slate-300 text-[#132740]'}`}
                        />
                      </div>
                      <div>
                        <label className={`block text-sm font-medium mb-1 ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                          <Clock className="h-4 w-4 inline mr-1" />
                          Hora fin
                        </label>
                        <input
                          type="time"
                          value={smartTimeEnd}
                          onChange={(e) => setSmartTimeEnd(e.target.value)}
                          className={`w-full px-3 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-[#00acc9] ${isDark ? 'bg-slate-700 border-slate-600 text-white' : 'bg-white border-slate-300 text-[#132740]'}`}
                        />
                      </div>
                    </div>

                    <div className={`flex items-center gap-3 p-3 rounded-lg ${isDark ? 'bg-slate-700' : 'bg-slate-50'}`}>
                      <input
                        type="checkbox"
                        id="autoCreate"
                        checked={smartAutoCreate}
                        onChange={(e) => setSmartAutoCreate(e.target.checked)}
                        className="w-4 h-4 text-[#00acc9] rounded focus:ring-[#00acc9]"
                      />
                      <label htmlFor="autoCreate" className={`text-sm ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                        <span className="font-medium">Crear reserva automáticamente</span>
                        <span className={`block text-xs ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>Si está activo, la IA creará la reserva al encontrar el mejor espacio</span>
                      </label>
                    </div>
                  </div>
                </div>

                {/* Action Buttons */}
                <div className="flex gap-3 justify-center">
                  <Button
                    variant="secondary"
                    onClick={clearSmartForm}
                    disabled={smartLoading}
                  >
                    Limpiar
                  </Button>
                  <Button
                    onClick={handleSmartReservation}
                    disabled={smartLoading || !smartDescription.trim()}
                    loading={smartLoading}
                    className="bg-[#00acc9] hover:bg-[#00acc9]/90"
                  >
                    <Wand2 className="h-4 w-4 mr-2" />
                    {smartLoading ? 'Analizando...' : 'Buscar y Reservar con IA'}
                  </Button>
                </div>

                {/* Error Message */}
                {smartError && (
                  <div className={`border rounded-lg p-4 ${isDark ? 'bg-red-900/30 border-red-700' : 'bg-red-50 border-red-200'}`}>
                    <div className={`flex items-center gap-2 ${isDark ? 'text-red-400' : 'text-red-700'}`}>
                      <AlertCircle className="h-5 w-5" />
                      <span className="font-medium">Error</span>
                    </div>
                    <p className={`mt-1 ${isDark ? 'text-red-300' : 'text-red-600'}`}>{smartError}</p>
                  </div>
                )}

                {/* Results */}
                {smartResult && (
                  <div className={`space-y-4 border-t pt-6 ${isDark ? 'border-slate-700' : 'border-slate-200'}`}>
                    {/* Success/Info Header */}
                    <div className={`rounded-lg p-4 ${
                      smartResult.success 
                        ? 'bg-[#80ba27]/10 border border-[#80ba27]/30'
                        : 'bg-[#cad400]/10 border border-[#cad400]/30'
                    }`}>
                      <div className="flex items-center gap-2">
                        {smartResult.success ? (
                          <CheckCircle className="h-6 w-6 text-[#80ba27]" />
                        ) : (
                          <AlertCircle className="h-6 w-6 text-[#cad400]" />
                        )}
                        <span className={`font-semibold ${
                          smartResult.success ? 'text-[#80ba27]' : 'text-[#5f5e5e]'
                        }`}>
                          {smartResult.message}
                        </span>
                      </div>
                    </div>

                    {/* Selected Space */}
                    {smartResult.espacio_seleccionado && (
                      <div className="bg-[#00acc9]/5 rounded-lg p-5 border border-[#00acc9]/30">
                        <h4 className={`font-semibold mb-3 flex items-center gap-2 ${isDark ? 'text-white' : 'text-[#132740]'}`}>
                          <Building2 className="h-5 w-5 text-[#00acc9]" />
                          Espacio Seleccionado por IA
                        </h4>
                        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                          <div>
                            <span className={`text-xs ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>Nombre</span>
                            <p className={`font-medium ${isDark ? 'text-white' : 'text-[#132740]'}`}>{smartResult.espacio_seleccionado.nombre}</p>
                          </div>
                          <div>
                            <span className={`text-xs ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>Tipo</span>
                            <p className={`font-medium ${isDark ? 'text-white' : 'text-[#132740]'}`}>{smartResult.espacio_seleccionado.tipo}</p>
                          </div>
                          <div>
                            <span className={`text-xs ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>Capacidad</span>
                            <p className={`font-medium ${isDark ? 'text-white' : 'text-[#132740]'}`}>{smartResult.espacio_seleccionado.capacidad} personas</p>
                          </div>
                          <div>
                            <span className={`text-xs ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>Puntuación</span>
                            <p className="font-medium text-[#00acc9]">
                              {Math.round((smartResult.espacio_seleccionado.puntuacion || 0) * 100)}% compatible
                            </p>
                          </div>
                        </div>
                        {smartResult.espacio_seleccionado.ubicacion && (
                          <div className={`mt-3 flex items-center gap-1 text-sm ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>
                            <MapPin className="h-4 w-4" />
                            {smartResult.espacio_seleccionado.ubicacion}
                          </div>
                        )}
                        {smartResult.espacio_seleccionado.caracteristicas?.length > 0 && (
                          <div className="mt-3 flex flex-wrap gap-1">
                            {smartResult.espacio_seleccionado.caracteristicas.slice(0, 6).map((feat: string, idx: number) => (
                              <span key={idx} className="px-2 py-0.5 bg-[#00acc9]/10 text-[#00acc9] text-xs rounded-full">
                                {feat}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    )}

                    {/* Reservation Created */}
                    {smartResult.reserva_creada && (
                      <div className="bg-[#80ba27]/10 rounded-lg p-4 border border-[#80ba27]/30">
                        <h4 className="font-semibold text-[#80ba27] mb-2 flex items-center gap-2">
                          <CheckCircle className="h-5 w-5" />
                          ¡Reserva Creada Exitosamente!
                        </h4>
                        <div className="grid grid-cols-2 gap-4 text-sm">
                          <div>
                            <span className="text-[#80ba27]">ID Reserva:</span>
                            <span className={`ml-2 font-medium ${isDark ? 'text-white' : 'text-[#132740]'}`}>#{smartResult.reserva_creada.id}</span>
                          </div>
                          <div>
                            <span className="text-[#80ba27]">Espacio:</span>
                            <span className={`ml-2 font-medium ${isDark ? 'text-white' : 'text-[#132740]'}`}>{smartResult.reserva_creada.espacio_nombre}</span>
                          </div>
                          <div>
                            <span className="text-[#80ba27]">Inicio:</span>
                            <span className={`ml-2 font-medium ${isDark ? 'text-white' : 'text-[#132740]'}`}>
                              {new Date(smartResult.reserva_creada.fecha_inicio).toLocaleString('es-ES')}
                            </span>
                          </div>
                          <div>
                            <span className="text-[#80ba27]">Fin:</span>
                            <span className={`ml-2 font-medium ${isDark ? 'text-white' : 'text-[#132740]'}`}>
                              {new Date(smartResult.reserva_creada.fecha_fin).toLocaleString('es-ES')}
                            </span>
                          </div>
                        </div>
                      </div>
                    )}

                    {/* AI Analysis */}
                    {smartResult.razon_seleccion && (
                      <div className={`rounded-lg p-4 ${isDark ? 'bg-slate-700' : 'bg-slate-50'}`}>
                        <h4 className={`font-semibold mb-2 flex items-center gap-2 ${isDark ? 'text-white' : 'text-[#132740]'}`}>
                          <Sparkles className="h-4 w-4 text-[#cad400]" />
                          Análisis de la IA
                        </h4>
                        <p className={`text-sm ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>{smartResult.razon_seleccion}</p>
                      </div>
                    )}

                    {/* Alternatives */}
                    {smartResult.alternativas?.length > 0 && (
                      <div>
                        <h4 className={`font-medium mb-3 ${isDark ? 'text-white' : 'text-[#132740]'}`}>Alternativas sugeridas</h4>
                        <div className="grid gap-3">
                          {smartResult.alternativas.map((alt: any, idx: number) => (
                            <div key={idx} className={`border rounded-lg p-3 flex justify-between items-center ${isDark ? 'bg-slate-700 border-slate-600' : 'bg-white border-slate-200'}`}>
                              <div>
                                <span className={`font-medium ${isDark ? 'text-white' : 'text-[#132740]'}`}>{alt.nombre}</span>
                                <span className={`ml-2 text-sm ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>({alt.tipo} - {alt.capacidad} personas)</span>
                              </div>
                              <span className={`text-xs ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>{alt.ubicacion}</span>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}

                    {/* Additional Info */}
                    <div className={`text-xs flex justify-between items-center pt-2 border-t ${isDark ? 'text-slate-400 border-slate-700' : 'text-[#5f5e5e] border-slate-200'}`}>
                      <span>Modelo: {smartResult.model_used}</span>
                      <span>{new Date(smartResult.timestamp).toLocaleString('es-ES')}</span>
                    </div>
                  </div>
                )}

                {/* Empty State */}
                {!smartResult && !smartLoading && !smartError && (
                  <div className="text-center py-8 text-slate-500 dark:text-slate-400">
                    <Wand2 className="h-16 w-16 mx-auto mb-4 opacity-30" />
                    <p className="text-lg mb-2">Describe tus necesidades</p>
                    <p className="text-sm">La IA analizará tu solicitud y encontrará el espacio perfecto</p>
                  </div>
                )}
              </>
            )}

            {/* Multi-Class Mode */}
            {multiClassMode && (
              <>
                {/* Add Class Button */}
                <div className="flex justify-center">
                  <Button
                    onClick={addNewClass}
                    className="bg-[#00acc9] hover:bg-[#00acc9]/90"
                  >
                    <Plus className="h-4 w-4 mr-2" />
                    Agregar Clase
                  </Button>
                </div>

                {/* Classes List */}
                {multiClasses.length > 0 && (
                  <div className="space-y-4">
                    {multiClasses.map((clase, idx) => (
                      <div key={clase.id} className={`border-2 border-[#00acc9]/30 rounded-lg p-5 ${isDark ? 'bg-slate-700' : 'bg-white'}`}>
                        <div className="flex justify-between items-center mb-4">
                          <h4 className={`font-semibold flex items-center gap-2 ${isDark ? 'text-white' : 'text-[#132740]'}`}>
                            <BookOpen className="h-5 w-5 text-[#00acc9]" />
                            Clase {idx + 1}
                          </h4>
                          <button
                            onClick={() => removeClassByID(clase.id)}
                            className="text-red-500 hover:text-red-700 p-1"
                          >
                            <Trash2 className="h-5 w-5" />
                          </button>
                        </div>

                        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                          {/* Semestre */}
                          <div>
                            <label className={`block text-sm font-medium mb-1 ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                              <GraduationCap className="h-4 w-4 inline mr-1" />
                              Semestre
                            </label>
                            <select
                              value={clase.semestre}
                              onChange={(e) => updateClass(clase.id, 'semestre', e.target.value)}
                              className={`w-full px-3 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-[#00acc9] ${isDark ? 'bg-slate-600 border-slate-500 text-white' : 'bg-white border-slate-300 text-[#132740]'}`}
                            >
                              {SEMESTERS.map(sem => (
                                <option key={sem} value={sem}>{sem}</option>
                              ))}
                            </select>
                          </div>

                          {/* Materia */}
                          <div>
                            <label className={`block text-sm font-medium mb-1 ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                              <BookOpen className="h-4 w-4 inline mr-1" />
                              Materia
                            </label>
                            <input
                              type="text"
                              value={clase.materia}
                              onChange={(e) => updateClass(clase.id, 'materia', e.target.value)}
                              placeholder="Ej: Programación Avanzada"
                              className={`w-full px-3 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-[#00acc9] ${isDark ? 'bg-slate-600 border-slate-500 text-white placeholder-slate-400' : 'bg-white border-slate-300 text-[#132740]'}`}
                            />
                          </div>

                          {/* Número de Estudiantes */}
                          <div>
                            <label className={`block text-sm font-medium mb-1 ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                              <Users className="h-4 w-4 inline mr-1" />
                              N° Estudiantes
                            </label>
                            <input
                              type="number"
                              value={clase.numeroEstudiantes || ''}
                              onChange={(e) => updateClass(clase.id, 'numeroEstudiantes', parseInt(e.target.value) || 0)}
                              placeholder="30"
                              className={`w-full px-3 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-[#00acc9] ${isDark ? 'bg-slate-600 border-slate-500 text-white placeholder-slate-400' : 'bg-white border-slate-300 text-[#132740]'}`}
                            />
                          </div>

                          {/* Fecha Inicio */}
                          <div>
                            <label className={`block text-sm font-medium mb-1 ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                              <Calendar className="h-4 w-4 inline mr-1" />
                              Fecha Inicio
                            </label>
                            <input
                              type="date"
                              value={clase.fechaInicio}
                              onChange={(e) => updateClass(clase.id, 'fechaInicio', e.target.value)}
                              className={`w-full px-3 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-[#00acc9] ${isDark ? 'bg-slate-600 border-slate-500 text-white' : 'bg-white border-slate-300 text-[#132740]'}`}
                            />
                          </div>

                          {/* Fecha Fin */}
                          <div>
                            <label className={`block text-sm font-medium mb-1 ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                              <Calendar className="h-4 w-4 inline mr-1" />
                              Fecha Fin
                            </label>
                            <input
                              type="date"
                              value={clase.fechaFin}
                              onChange={(e) => updateClass(clase.id, 'fechaFin', e.target.value)}
                              className={`w-full px-3 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-[#00acc9] ${isDark ? 'bg-slate-600 border-slate-500 text-white' : 'bg-white border-slate-300 text-[#132740]'}`}
                            />
                          </div>

                          {/* Hora Inicio */}
                          <div>
                            <label className={`block text-sm font-medium mb-1 ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                              <Clock className="h-4 w-4 inline mr-1" />
                              Hora Inicio
                            </label>
                            <input
                              type="time"
                              value={clase.horaInicio}
                              onChange={(e) => updateClass(clase.id, 'horaInicio', e.target.value)}
                              className={`w-full px-3 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-[#00acc9] ${isDark ? 'bg-slate-600 border-slate-500 text-white' : 'bg-white border-slate-300 text-[#132740]'}`}
                            />
                          </div>

                          {/* Hora Fin */}
                          <div>
                            <label className={`block text-sm font-medium mb-1 ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                              <Clock className="h-4 w-4 inline mr-1" />
                              Hora Fin
                            </label>
                            <input
                              type="time"
                              value={clase.horaFin}
                              onChange={(e) => updateClass(clase.id, 'horaFin', e.target.value)}
                              className={`w-full px-3 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-[#00acc9] ${isDark ? 'bg-slate-600 border-slate-500 text-white' : 'bg-white border-slate-300 text-[#132740]'}`}
                            />
                          </div>
                        </div>

                        {/* Días de la Semana */}
                        <div className="mt-4">
                          <label className={`block text-sm font-medium mb-2 ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                            Días de la semana
                          </label>
                          <div className="flex flex-wrap gap-2">
                            {Object.keys(DAYS_MAP).map(day => (
                              <button
                                key={day}
                                onClick={() => toggleClassDay(clase.id, day)}
                                className={`px-3 py-1.5 text-sm rounded-lg transition-colors ${
                                  clase.diasSemana.includes(day)
                                    ? 'bg-[#00acc9] text-white'
                                    : isDark ? 'bg-slate-600 text-slate-300 hover:bg-slate-500' : 'bg-slate-100 text-[#5f5e5e] hover:bg-slate-200'
                                }`}
                              >
                                {day}
                              </button>
                            ))}
                          </div>
                        </div>

                        {/* Equipamiento */}
                        <div className="mt-4">
                          <label className={`block text-sm font-medium mb-2 ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                            Equipamiento requerido
                          </label>
                          <div className="flex flex-wrap gap-2">
                            {['Video Beam', 'Pizarra Blanca', 'Ordenador', 'Aire Acondicionado', 'Sonido', 'Conexión Red'].map(eq => (
                              <button
                                key={eq}
                                onClick={() => toggleClassEquipment(clase.id, eq)}
                                className={`px-3 py-1.5 text-sm rounded-full transition-colors ${
                                  clase.equipamientoRequerido.includes(eq)
                                    ? 'bg-[#00acc9] text-white'
                                    : isDark ? 'bg-slate-600 text-slate-300 hover:bg-slate-500' : 'bg-slate-100 text-[#5f5e5e] hover:bg-slate-200'
                                }`}
                              >
                                {eq}
                              </button>
                            ))}
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                )}

                {/* Action Buttons */}
                {multiClasses.length > 0 && (
                  <div className="flex gap-3 justify-center">
                    <Button
                      variant="secondary"
                      onClick={clearMultiClassForm}
                      disabled={multiClassLoading}
                    >
                      Limpiar Todo
                    </Button>
                    <Button
                      onClick={handleMultiClassScheduling}
                      disabled={multiClassLoading || multiClasses.length === 0}
                      loading={multiClassLoading}
                      className="bg-[#132740] hover:bg-[#132740]/90"
                    >
                      <Wand2 className="h-4 w-4 mr-2" />
                      {multiClassLoading ? 'Agendando...' : `Agendar ${multiClasses.length} Clase${multiClasses.length > 1 ? 's' : ''} con IA`}
                    </Button>
                  </div>
                )}

                {/* Error Message */}
                {multiClassError && (
                  <div className={`border rounded-lg p-4 ${isDark ? 'bg-red-900/30 border-red-700' : 'bg-red-50 border-red-200'}`}>
                    <div className={`flex items-center gap-2 ${isDark ? 'text-red-400' : 'text-red-700'}`}>
                      <AlertCircle className="h-5 w-5" />
                      <span className="font-medium">Error</span>
                    </div>
                    <p className={`mt-1 ${isDark ? 'text-red-300' : 'text-red-600'}`}>{multiClassError}</p>
                  </div>
                )}

                {/* Results */}
                {multiClassResult && (
                  <div className={`space-y-4 border-t pt-6 ${isDark ? 'border-slate-700' : 'border-slate-200'}`}>
                    <div className={`rounded-lg p-4 ${
                      multiClassResult.success 
                        ? 'bg-[#80ba27]/10 border border-[#80ba27]/30'
                        : 'bg-[#cad400]/10 border border-[#cad400]/30'
                    }`}>
                      <div className="flex items-center gap-2">
                        {multiClassResult.success ? (
                          <CheckCircle className="h-6 w-6 text-[#80ba27]" />
                        ) : (
                          <AlertCircle className="h-6 w-6 text-[#cad400]" />
                        )}
                        <span className={`font-semibold ${
                          multiClassResult.success ? 'text-[#80ba27]' : 'text-[#5f5e5e]'
                        }`}>
                          {multiClassResult.message}
                        </span>
                      </div>
                    </div>

                    {/* Classes Scheduled */}
                    {multiClassResult.clases_agendadas?.length > 0 && (
                      <div className="space-y-3">
                        <h4 className={`font-semibold ${isDark ? 'text-white' : 'text-[#132740]'}`}>Clases Agendadas</h4>
                        {multiClassResult.clases_agendadas.map((clase: any, idx: number) => (
                          <div key={idx} className="bg-[#00acc9]/5 rounded-lg p-4 border border-[#00acc9]/20">
                            <div className="flex justify-between items-start mb-3">
                              <div>
                                <h5 className={`font-semibold ${isDark ? 'text-white' : 'text-[#132740]'}`}>{clase.materia}</h5>
                                <p className={`text-sm ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>Semestre {clase.semestre} • {clase.numero_estudiantes} estudiantes</p>
                              </div>
                              <span className="px-3 py-1 bg-[#80ba27]/10 text-[#80ba27] text-xs rounded-full font-medium">
                                Confirmada
                              </span>
                            </div>
                            <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-sm">
                              <div>
                                <span className={`${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>Espacio:</span>
                                <p className={`font-medium ${isDark ? 'text-white' : 'text-[#132740]'}`}>{clase.espacio_nombre}</p>
                              </div>
                              <div>
                                <span className={`${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>Días:</span>
                                <p className={`font-medium ${isDark ? 'text-white' : 'text-[#132740]'}`}>{clase.dias_semana.join(', ')}</p>
                              </div>
                              <div>
                                <span className={`${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>Horario:</span>
                                <p className={`font-medium ${isDark ? 'text-white' : 'text-[#132740]'}`}>{clase.hora_inicio} - {clase.hora_fin}</p>
                              </div>
                              <div>
                                <span className={`${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>Período:</span>
                                <p className={`font-medium ${isDark ? 'text-white' : 'text-[#132740]'}`}>
                                  {new Date(clase.fecha_inicio).toLocaleDateString('es-ES')} - {new Date(clase.fecha_fin).toLocaleDateString('es-ES')}
                                </p>
                              </div>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}

                    {/* Conflicts Detected */}
                    {multiClassResult.conflictos?.length > 0 && (
                      <div className="bg-[#cad400]/10 border border-[#cad400]/30 rounded-lg p-4">
                        <h4 className={`font-semibold mb-2 flex items-center gap-2 ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                          <AlertCircle className="h-5 w-5 text-[#cad400]" />
                          Conflictos Detectados
                        </h4>
                        <div className="space-y-2">
                          {multiClassResult.conflictos.map((conf: any, idx: number) => (
                            <div key={idx} className={`text-sm ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>
                              • {conf.descripcion}
                            </div>
                          ))}
                        </div>
                      </div>
                    )}

                    {/* AI Analysis */}
                    {multiClassResult.analisis_ia && (
                      <div className={`rounded-lg p-4 ${isDark ? 'bg-slate-700' : 'bg-slate-50'}`}>
                        <h4 className={`font-semibold mb-2 flex items-center gap-2 ${isDark ? 'text-white' : 'text-[#132740]'}`}>
                          <Sparkles className="h-4 w-4 text-[#cad400]" />
                          Análisis de la IA
                        </h4>
                        <p className={`text-sm ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>{multiClassResult.analisis_ia}</p>
                      </div>
                    )}
                  </div>
                )}

                {/* Empty State */}
                {multiClasses.length === 0 && !multiClassLoading && !multiClassError && (
                  <div className={`text-center py-8 ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>
                    <CalendarDays className="h-16 w-16 mx-auto mb-4 opacity-30" />
                    <p className="text-lg mb-2">Agrega tus clases</p>
                    <p className="text-sm">La IA gestionará los horarios para evitar conflictos</p>
                  </div>
                )}
              </>
            )}
          </div>
        )}

        {/* Space Layout Analysis Tab */}
        {activeTab === 'layout' && (
          <div className="space-y-6">
            {/* Header */}
            <div className="bg-[#132740] rounded-lg p-6 text-white">
              <div className="flex items-center gap-3 mb-2">
                <Layout className="h-8 w-8" />
                <Ruler className="h-5 w-5 text-[#00acc9]" />
                <h3 className="text-xl font-bold">Diseño y Distribución de Espacios</h3>
              </div>
              <p className="text-slate-300">
                Analiza si tus elementos caben en un espacio y obtén la distribución óptima. Ideal para aulas, laboratorios, parqueaderos y más.
              </p>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              {/* Left Column - Space Configuration */}
              <div className="lg:col-span-2 space-y-4">
                {/* Basic Space Info */}
                <div className={`rounded-lg p-4 ${isDark ? 'bg-slate-700' : 'bg-slate-50'}`}>
                  <h4 className={`font-semibold mb-4 flex items-center gap-2 ${isDark ? 'text-white' : 'text-[#132740]'}`}>
                    <Building2 className="h-5 w-5 text-[#00acc9]" />
                    Información del Espacio
                  </h4>
                  
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div>
                      <label className={`block text-sm font-medium mb-1 ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                        Tipo de espacio *
                      </label>
                      <select
                        value={layoutSpaceType}
                        onChange={(e) => {
                          setLayoutSpaceType(e.target.value);
                          setLayoutElementos([]);
                        }}
                        className={`w-full px-3 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-[#00acc9] ${isDark ? 'bg-slate-600 border-slate-500 text-white' : 'bg-white border-slate-300 text-[#132740]'}`}
                      >
                        <option value="aula">Aula de clases</option>
                        <option value="laboratorio">Laboratorio de cómputo</option>
                        <option value="parqueadero">Parqueadero</option>
                        <option value="auditorio">Auditorio</option>
                        <option value="oficina">Oficina</option>
                        <option value="sala_conferencias">Sala de conferencias</option>
                      </select>
                    </div>

                    <div>
                      <label className={`block text-sm font-medium mb-1 ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                        <Ruler className="h-4 w-4 inline mr-1" />
                        Metros cuadrados *
                      </label>
                      <input
                        type="number"
                        value={layoutMetros}
                        onChange={(e) => setLayoutMetros(e.target.value)}
                        placeholder="Ej: 90"
                        min="1"
                        className={`w-full px-3 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-[#00acc9] ${isDark ? 'bg-slate-600 border-slate-500 text-white placeholder-slate-400' : 'bg-white border-slate-300 text-[#132740]'}`}
                      />
                    </div>

                    <div>
                      <label className={`block text-sm font-medium mb-1 ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                        Forma del espacio
                      </label>
                      <select
                        value={layoutForma}
                        onChange={(e) => setLayoutForma(e.target.value)}
                        className={`w-full px-3 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-[#00acc9] ${isDark ? 'bg-slate-600 border-slate-500 text-white' : 'bg-white border-slate-300 text-[#132740]'}`}
                      >
                        <option value="rectangular">Rectangular</option>
                        <option value="cuadrado">Cuadrado</option>
                        <option value="L">Forma de L</option>
                        <option value="irregular">Irregular</option>
                      </select>
                    </div>

                    <div className="grid grid-cols-2 gap-2">
                      <div>
                        <label className={`block text-sm font-medium mb-1 ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                          Largo (m)
                        </label>
                        <input
                          type="number"
                          value={layoutLargo}
                          onChange={(e) => setLayoutLargo(e.target.value)}
                          placeholder="Opcional"
                          min="1"
                          step="0.1"
                          className={`w-full px-3 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-[#00acc9] ${isDark ? 'bg-slate-600 border-slate-500 text-white placeholder-slate-400' : 'bg-white border-slate-300 text-[#132740]'}`}
                        />
                      </div>
                      <div>
                        <label className={`block text-sm font-medium mb-1 ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                          Ancho (m)
                        </label>
                        <input
                          type="number"
                          value={layoutAncho}
                          onChange={(e) => setLayoutAncho(e.target.value)}
                          placeholder="Opcional"
                          min="1"
                          step="0.1"
                          className={`w-full px-3 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-[#00acc9] ${isDark ? 'bg-slate-600 border-slate-500 text-white placeholder-slate-400' : 'bg-white border-slate-300 text-[#132740]'}`}
                        />
                      </div>
                    </div>
                  </div>
                </div>

                {/* Elements to Add - For non-parking spaces */}
                {layoutSpaceType !== 'parqueadero' && (
                  <div className={`rounded-lg p-4 ${isDark ? 'bg-slate-700' : 'bg-slate-50'}`}>
                    <h4 className={`font-semibold mb-4 flex items-center gap-2 ${isDark ? 'text-white' : 'text-[#132740]'}`}>
                      <Monitor className="h-5 w-5 text-[#00acc9]" />
                      Elementos a Distribuir
                    </h4>

                    {/* Available elements to add */}
                    <div className="mb-4">
                      <label className={`block text-sm mb-2 ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>
                        Agregar elementos:
                      </label>
                      <div className="flex flex-wrap gap-2">
                        {(elementosDisponibles[layoutSpaceType] || []).map(elem => (
                          <button
                            key={elem.id}
                            onClick={() => addLayoutElemento(elem.id)}
                            className="px-3 py-1.5 text-sm bg-[#00acc9]/10 text-[#00acc9] rounded-full hover:bg-[#00acc9]/20 transition-colors flex items-center gap-1 font-medium"
                          >
                            <Plus className="h-3 w-3" />
                            {elem.nombre}
                            <span className="text-xs text-[#00acc9]/70">({elem.area}m²)</span>
                          </button>
                        ))}
                      </div>
                    </div>

                    {/* Added elements */}
                    {layoutElementos.length > 0 ? (
                      <div className="space-y-2">
                        <label className="block text-sm text-slate-600 dark:text-slate-400">
                          Elementos agregados:
                        </label>
                        {layoutElementos.map(elem => {
                          const info = (elementosDisponibles[layoutSpaceType] || []).find(e => e.id === elem.tipo);
                          return (
                            <div key={elem.tipo} className="flex items-center justify-between bg-white dark:bg-slate-800 rounded-lg p-3 border border-slate-200 dark:border-slate-600">
                              <div className="flex items-center gap-3">
                                <span className="font-medium text-slate-800 dark:text-white">
                                  {info?.nombre || elem.tipo}
                                </span>
                                <span className="text-xs text-slate-500">
                                  ({info?.area || 2}m² c/u = {((info?.area || 2) * elem.cantidad).toFixed(1)}m² total)
                                </span>
                              </div>
                              <div className="flex items-center gap-2">
                                <button
                                  onClick={() => updateLayoutElementoCantidad(elem.tipo, elem.cantidad - 1)}
                                  className="w-8 h-8 rounded-full bg-slate-200 dark:bg-slate-700 text-slate-700 dark:text-slate-300 hover:bg-slate-300"
                                >
                                  -
                                </button>
                                <input
                                  type="number"
                                  value={elem.cantidad}
                                  onChange={(e) => updateLayoutElementoCantidad(elem.tipo, parseInt(e.target.value) || 0)}
                                  className="w-16 text-center px-2 py-1 border border-slate-300 rounded dark:bg-slate-700 dark:border-slate-600 dark:text-white"
                                  min="0"
                                />
                                <button
                                  onClick={() => updateLayoutElementoCantidad(elem.tipo, elem.cantidad + 1)}
                                  className="w-8 h-8 rounded-full bg-slate-200 dark:bg-slate-700 text-slate-700 dark:text-slate-300 hover:bg-slate-300"
                                >
                                  +
                                </button>
                                <button
                                  onClick={() => removeLayoutElemento(elem.tipo)}
                                  className="w-8 h-8 rounded-full bg-red-100 text-red-600 hover:bg-red-200 dark:bg-red-900/50 dark:text-red-400 ml-2"
                                >
                                  <Trash2 className="h-4 w-4 mx-auto" />
                                </button>
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    ) : (
                      <div className="text-center py-6 text-slate-400 dark:text-slate-500 border-2 border-dashed border-slate-200 dark:border-slate-600 rounded-lg">
                        <Monitor className="h-8 w-8 mx-auto mb-2 opacity-50" />
                        <p>Agrega elementos usando los botones de arriba</p>
                      </div>
                    )}
                  </div>
                )}

                {/* Parking specific fields */}
                {layoutSpaceType === 'parqueadero' && (
                  <div className={`rounded-lg p-4 ${isDark ? 'bg-slate-700' : 'bg-slate-50'}`}>
                    <h4 className={`font-semibold mb-4 flex items-center gap-2 ${isDark ? 'text-white' : 'text-[#132740]'}`}>
                      <Car className="h-5 w-5 text-[#00acc9]" />
                      Distribución del Parqueadero
                    </h4>

                    <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                      <div>
                        <label className={`block text-sm font-medium mb-1 ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                          🚗 Espacios vehículos
                        </label>
                        <input
                          type="number"
                          value={layoutVehiculos}
                          onChange={(e) => setLayoutVehiculos(e.target.value)}
                          placeholder="Cantidad"
                          min="0"
                          className={`w-full px-3 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-[#00acc9] ${isDark ? 'bg-slate-600 border-slate-500 text-white placeholder-slate-400' : 'bg-white border-slate-300 text-[#132740]'}`}
                        />
                        <span className={`text-xs ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>12.5 m² c/u</span>
                      </div>

                      <div>
                        <label className={`block text-sm font-medium mb-1 ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                          🏍️ Espacios motos
                        </label>
                        <input
                          type="number"
                          value={layoutMotos}
                          onChange={(e) => setLayoutMotos(e.target.value)}
                          placeholder="Cantidad"
                          min="0"
                          className={`w-full px-3 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-[#00acc9] ${isDark ? 'bg-slate-600 border-slate-500 text-white placeholder-slate-400' : 'bg-white border-slate-300 text-[#132740]'}`}
                        />
                        <span className={`text-xs ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>2.5 m² c/u</span>
                      </div>

                      <div>
                        <label className={`block text-sm font-medium mb-1 ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                          ♿ Espacios discapacitados
                        </label>
                        <input
                          type="number"
                          value={layoutDiscapacitados}
                          onChange={(e) => setLayoutDiscapacitados(e.target.value)}
                          placeholder="Cantidad"
                          min="0"
                          className={`w-full px-3 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-[#00acc9] ${isDark ? 'bg-slate-600 border-slate-500 text-white placeholder-slate-400' : 'bg-white border-slate-300 text-[#132740]'}`}
                        />
                        <span className={`text-xs ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>18 m² c/u</span>
                      </div>
                    </div>
                  </div>
                )}

                {/* Additional Options */}
                <div className={`rounded-lg p-4 ${isDark ? 'bg-slate-700' : 'bg-slate-50'}`}>
                  <h4 className={`font-semibold mb-4 flex items-center gap-2 ${isDark ? 'text-white' : 'text-[#132740]'}`}>
                    <Settings className="h-5 w-5 text-[#00acc9]" />
                    Opciones Adicionales
                  </h4>

                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    {layoutSpaceType !== 'parqueadero' && (
                      <div className="flex items-center gap-3">
                        <input
                          type="checkbox"
                          id="incluirInstructor"
                          checked={layoutIncluirInstructor}
                          onChange={(e) => setLayoutIncluirInstructor(e.target.checked)}
                          className="w-4 h-4 text-[#00acc9] rounded focus:ring-[#00acc9]"
                        />
                        <label htmlFor="incluirInstructor" className={`text-sm ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                          Incluir espacio para instructor/docente (+8 m²)
                        </label>
                      </div>
                    )}

                    <div>
                      <label className={`block text-sm font-medium mb-1 ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                        Ancho mínimo de pasillo (m)
                      </label>
                      <input
                        type="number"
                        value={layoutAnchoPasillo}
                        onChange={(e) => setLayoutAnchoPasillo(e.target.value)}
                        placeholder="1.2"
                        min="0.5"
                        step="0.1"
                        className={`w-full px-3 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-[#00acc9] ${isDark ? 'bg-slate-600 border-slate-500 text-white placeholder-slate-400' : 'bg-white border-slate-300 text-[#132740]'}`}
                      />
                    </div>

                    <div>
                      <label className={`block text-sm font-medium mb-1 ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                        Ventanas ubicadas en
                      </label>
                      <select
                        value={layoutVentanas}
                        onChange={(e) => setLayoutVentanas(e.target.value)}
                        className={`w-full px-3 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-[#00acc9] ${isDark ? 'bg-slate-600 border-slate-500 text-white' : 'bg-white border-slate-300 text-[#132740]'}`}
                      >
                        <option value="">No especificado</option>
                        <option value="norte">Norte</option>
                        <option value="sur">Sur</option>
                        <option value="este">Este</option>
                        <option value="oeste">Oeste</option>
                      </select>
                    </div>

                    <div>
                      <label className={`block text-sm font-medium mb-1 ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                        Puerta ubicada en
                      </label>
                      <select
                        value={layoutPuerta}
                        onChange={(e) => setLayoutPuerta(e.target.value)}
                        className={`w-full px-3 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-[#00acc9] ${isDark ? 'bg-slate-600 border-slate-500 text-white' : 'bg-white border-slate-300 text-[#132740]'}`}
                      >
                        <option value="">No especificado</option>
                        <option value="norte">Norte</option>
                        <option value="sur">Sur</option>
                        <option value="este">Este</option>
                        <option value="oeste">Oeste</option>
                        <option value="esquina">Esquina</option>
                      </select>
                    </div>
                  </div>

                  <div className="mt-4">
                    <label className={`block text-sm font-medium mb-1 ${isDark ? 'text-slate-300' : 'text-[#5f5e5e]'}`}>
                      Restricciones o consideraciones adicionales
                    </label>
                    <textarea
                      value={layoutRestricciones}
                      onChange={(e) => setLayoutRestricciones(e.target.value)}
                      placeholder="Ej: Columna en el centro, salida de emergencia al fondo, necesidad de ruta de evacuación..."
                      className={`w-full px-3 py-2 border rounded-lg focus:outline-none focus:ring-2 focus:ring-[#00acc9] h-20 resize-none ${isDark ? 'bg-slate-600 border-slate-500 text-white placeholder-slate-400' : 'bg-white border-slate-300 text-[#132740]'}`}
                    />
                  </div>
                </div>
              </div>

              {/* Right Column - Summary & Actions */}
              <div className="space-y-4">
                {/* Quick Summary */}
                <div className="bg-[#00acc9]/5 rounded-lg p-4 border border-[#00acc9]/20">
                  <h4 className={`font-semibold mb-3 ${isDark ? 'text-white' : 'text-[#132740]'}`}>
                    📊 Resumen Rápido
                  </h4>
                  <div className="space-y-2 text-sm">
                    <div className="flex justify-between">
                      <span className={`${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>Área total:</span>
                      <span className={`font-medium ${isDark ? 'text-white' : 'text-[#132740]'}`}>
                        {layoutMetros || 0} m²
                      </span>
                    </div>
                    <div className="flex justify-between">
                      <span className={`${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>Área utilizable (~70%):</span>
                      <span className={`font-medium ${isDark ? 'text-white' : 'text-[#132740]'}`}>
                        {(parseFloat(layoutMetros || '0') * 0.7).toFixed(1)} m²
                      </span>
                    </div>
                    <div className="flex justify-between">
                      <span className={`${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>Área requerida:</span>
                      <span className={`font-medium ${
                        calcularAreaEstimada() > parseFloat(layoutMetros || '0') * 0.7
                          ? 'text-red-600'
                          : 'text-[#80ba27]'
                      }`}>
                        {calcularAreaEstimada().toFixed(1)} m²
                      </span>
                    </div>
                    <hr className="border-[#00acc9]/20" />
                    <div className="flex justify-between">
                      <span className={`${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>Estado preliminar:</span>
                      <span className={`font-bold ${
                        calcularAreaEstimada() <= parseFloat(layoutMetros || '0') * 0.7
                          ? 'text-[#80ba27]'
                          : 'text-red-600'
                      }`}>
                        {calcularAreaEstimada() <= parseFloat(layoutMetros || '0') * 0.7 ? '✓ Viable' : '✗ Insuficiente'}
                      </span>
                    </div>
                  </div>
                </div>

                {/* Reference Info */}
                <div className={`rounded-lg p-4 ${isDark ? 'bg-slate-700' : 'bg-slate-100'}`}>
                  <h4 className={`font-medium mb-2 text-sm ${isDark ? 'text-white' : 'text-[#132740]'}`}>
                    📏 Referencia de espacios estándar
                  </h4>
                  <ul className={`text-xs space-y-1 ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>
                    <li>• Computador + espacio: 2.0 m²</li>
                    <li>• Pupitre/escritorio: 1.2-1.5 m²</li>
                    <li>• Espacio instructor: 8 m²</li>
                    <li>• Vehículo estándar: 12.5 m²</li>
                    <li>• Motocicleta: 2.5 m²</li>
                    <li>• Pasillo mínimo: 1.2 m ancho</li>
                  </ul>
                </div>

                {/* Action Buttons */}
                <div className="space-y-3">
                  <Button
                    onClick={handleLayoutAnalysis}
                    disabled={layoutLoading || !layoutMetros}
                    loading={layoutLoading}
                    className="w-full bg-[#132740] hover:bg-[#132740]/90"
                  >
                    <Layout className="h-4 w-4 mr-2" />
                    {layoutLoading ? 'Analizando...' : 'Analizar Distribución con IA'}
                  </Button>
                  
                  <Button
                    variant="secondary"
                    onClick={clearLayoutForm}
                    disabled={layoutLoading}
                    className="w-full"
                  >
                    Limpiar formulario
                  </Button>
                </div>
              </div>
            </div>

            {/* Error Message */}
            {layoutError && (
              <div className={`border rounded-lg p-4 ${isDark ? 'bg-red-900/30 border-red-700' : 'bg-red-50 border-red-200'}`}>
                <div className={`flex items-center gap-2 ${isDark ? 'text-red-400' : 'text-red-700'}`}>
                  <AlertCircle className="h-5 w-5" />
                  <span className="font-medium">Error</span>
                </div>
                <p className={`mt-1 ${isDark ? 'text-red-300' : 'text-red-600'}`}>{layoutError}</p>
              </div>
            )}

            {/* Results */}
            {layoutResult && (
              <div className={`space-y-4 border-t pt-6 ${isDark ? 'border-slate-700' : 'border-slate-200'}`}>
                {/* Viability Header */}
                <div className={`rounded-lg p-5 ${
                  layoutResult.es_viable 
                    ? 'bg-gradient-to-r from-[#80ba27]/10 to-[#80ba27]/5 border border-[#80ba27]/30'
                    : 'bg-gradient-to-r from-red-50 to-orange-50 border border-red-200'
                }`}>
                  <div className="flex items-center gap-3 mb-3">
                    {layoutResult.es_viable ? (
                      <CheckCircle className="h-8 w-8 text-[#80ba27]" />
                    ) : (
                      <AlertCircle className="h-8 w-8 text-red-500" />
                    )}
                    <div>
                      <h3 className={`text-xl font-bold ${
                        layoutResult.es_viable ? 'text-[#132740]' : 'text-red-700'
                      }`}>
                        {layoutResult.es_viable ? '✓ Distribución Viable' : '✗ Espacio Insuficiente'}
                      </h3>
                      <p className={`text-sm ${
                        layoutResult.es_viable ? 'text-[#5f5e5e]' : 'text-red-600'
                      }`}>
                        {layoutResult.mensaje}
                      </p>
                    </div>
                  </div>
                  
                  {/* Area Stats */}
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mt-4">
                    <div className="bg-white/50 rounded-lg p-3 text-center">
                      <span className="block text-2xl font-bold text-[#132740]">
                        {layoutResult.area_total}
                      </span>
                      <span className="text-xs text-[#5f5e5e]">m² Total</span>
                    </div>
                    <div className="bg-white/50 rounded-lg p-3 text-center">
                      <span className="block text-2xl font-bold text-[#132740]">
                        {layoutResult.area_utilizable?.toFixed(1)}
                      </span>
                      <span className="text-xs text-[#5f5e5e]">m² Utilizable</span>
                    </div>
                    <div className="bg-white/50 rounded-lg p-3 text-center">
                      <span className="block text-2xl font-bold text-[#132740]">
                        {layoutResult.area_requerida?.toFixed(1)}
                      </span>
                      <span className="text-xs text-[#5f5e5e]">m² Requerido</span>
                    </div>
                    <div className="bg-white/50 rounded-lg p-3 text-center">
                      <span className={`block text-2xl font-bold ${
                        layoutResult.porcentaje_ocupacion <= 85 
                          ? 'text-[#80ba27]' 
                          : layoutResult.porcentaje_ocupacion <= 100 
                            ? 'text-[#cad400]' 
                            : 'text-red-600'
                      }`}>
                        {layoutResult.porcentaje_ocupacion?.toFixed(0)}%
                      </span>
                      <span className="text-xs text-[#5f5e5e]">Ocupación</span>
                    </div>
                  </div>
                </div>

                {/* Distribution Details */}
                {layoutResult.distribucion_elementos?.length > 0 && (
                  <div className={`rounded-lg p-5 border ${isDark ? 'bg-slate-700 border-slate-600' : 'bg-white border-slate-200'}`}>
                    <h4 className={`font-semibold mb-4 flex items-center gap-2 ${isDark ? 'text-white' : 'text-[#132740]'}`}>
                      <Layout className="h-5 w-5 text-[#00acc9]" />
                      Distribución Sugerida
                    </h4>
                    <div className="grid gap-3">
                      {layoutResult.distribucion_elementos.map((elem: any, idx: number) => (
                        <div key={idx} className={`rounded-lg p-3 ${isDark ? 'bg-slate-600' : 'bg-slate-50'}`}>
                          <div className="flex justify-between items-start">
                            <div>
                              <span className={`font-medium capitalize ${isDark ? 'text-white' : 'text-[#132740]'}`}>
                                {elem.elemento || elem.tipo}
                              </span>
                              <span className={`ml-2 ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>x{elem.cantidad}</span>
                            </div>
                            <span className="text-sm text-[#80ba27]">
                              {elem.area_total?.toFixed(1)} m²
                            </span>
                          </div>
                          {elem.disposicion && (
                            <p className={`text-sm mt-1 ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>
                              📐 {elem.disposicion}
                            </p>
                          )}
                          {elem.filas && elem.columnas && (
                            <p className={`text-xs mt-1 ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>
                              Configuración: {elem.filas} filas × {elem.columnas} columnas
                            </p>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Graphical Floor Plan Visualization */}
                {layoutResult && (
                  <SpaceLayoutVisualization
                    layoutData={{
                      largo: layoutResult.dimensiones?.largo || parseFloat(layoutLargo) || 10,
                      ancho: layoutResult.dimensiones?.ancho || parseFloat(layoutAncho) || 8,
                      tipoEspacio: layoutSpaceType,
                      elementos: layoutResult.distribucion_elementos?.map((elem: any) => ({
                        tipo: elem.elemento || elem.tipo,
                        cantidad: elem.cantidad,
                        filas: elem.filas,
                        columnas: elem.columnas,
                        areaTotal: elem.area_total
                      })) || [],
                      incluyeInstructor: layoutIncluirInstructor,
                      anchoPasillo: parseFloat(layoutAnchoPasillo) || 1.2,
                      ventanas: layoutVentanas,
                      puerta: layoutPuerta,
                      esViable: layoutResult.es_viable,
                      porcentajeOcupacion: layoutResult.porcentaje_ocupacion
                    }}
                  />
                )}

                {/* Recommendations */}
                {layoutResult.recomendaciones?.length > 0 && (
                  <div className="bg-[#00acc9]/5 rounded-lg p-4 border border-[#00acc9]/20">
                    <h4 className="font-semibold text-[#132740] mb-3 flex items-center gap-2">
                      💡 Recomendaciones
                    </h4>
                    <ul className="space-y-2">
                      {layoutResult.recomendaciones.map((rec: string, idx: number) => (
                        <li key={idx} className="flex items-start gap-2 text-sm text-[#5f5e5e]">
                          <CheckCircle className="h-4 w-4 mt-0.5 flex-shrink-0 text-[#00acc9]" />
                          {rec}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {/* Warnings */}
                {layoutResult.advertencias?.length > 0 && (
                  <div className="bg-[#cad400]/10 rounded-lg p-4 border border-[#cad400]/30">
                    <h4 className="font-semibold text-[#132740] mb-3 flex items-center gap-2">
                      ⚠️ Advertencias
                    </h4>
                    <ul className="space-y-2">
                      {layoutResult.advertencias.map((warn: string, idx: number) => (
                        <li key={idx} className="flex items-start gap-2 text-sm text-[#5f5e5e]">
                          <AlertCircle className="h-4 w-4 mt-0.5 flex-shrink-0 text-[#cad400]" />
                          {warn}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {/* Alternatives if not viable */}
                {!layoutResult.es_viable && layoutResult.alternativas?.length > 0 && (
                  <div className={`rounded-lg p-4 border ${isDark ? 'bg-slate-700 border-slate-600' : 'bg-slate-50 border-slate-200'}`}>
                    <h4 className={`font-semibold mb-3 flex items-center gap-2 ${isDark ? 'text-white' : 'text-[#132740]'}`}>
                      🔄 Alternativas Sugeridas
                    </h4>
                    <div className="space-y-3">
                      {layoutResult.alternativas.map((alt: any, idx: number) => (
                        <div key={idx} className={`rounded-lg p-3 border ${isDark ? 'bg-slate-600 border-slate-500' : 'bg-white border-slate-200'}`}>
                          <p className={`font-medium ${isDark ? 'text-white' : 'text-[#132740]'}`}>{alt.opcion}</p>
                          {alt.beneficios && (
                            <p className="text-sm text-[#80ba27] mt-1">
                              ✓ {alt.beneficios}
                            </p>
                          )}
                          {alt.area_necesaria && (
                            <p className={`text-xs mt-1 ${isDark ? 'text-slate-400' : 'text-[#5f5e5e]'}`}>
                              Área necesaria: {alt.area_necesaria} m²
                            </p>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Metadata */}
                <div className={`text-xs flex justify-between items-center pt-2 border-t ${isDark ? 'text-slate-400 border-slate-700' : 'text-[#5f5e5e] border-slate-200'}`}>
                  <span>Modelo: {layoutResult.model_used}</span>
                  <span>{new Date(layoutResult.timestamp).toLocaleString('es-ES')}</span>
                </div>
              </div>
            )}

            {/* Empty State */}
            {!layoutResult && !layoutLoading && !layoutError && (
              <div className={`text-center py-8 border-2 border-dashed rounded-lg ${isDark ? 'text-slate-400 border-slate-600' : 'text-[#5f5e5e] border-slate-200'}`}>
                <Layout className="h-16 w-16 mx-auto mb-4 opacity-30" />
                <p className={`text-lg mb-2 ${isDark ? 'text-white' : 'text-[#132740]'}`}>Configura tu espacio</p>
                <p className="text-sm max-w-md mx-auto">
                  Ingresa las dimensiones y los elementos que deseas distribuir. La IA analizará si es viable y te dará la mejor distribución.
                </p>
              </div>
            )}
          </div>
        )}
      </div>
      
      {/* Reservation Modal - Enhanced */}
      {showReservation && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <div className="bg-white dark:bg-slate-800 rounded-lg p-6 max-w-2xl w-full mx-4 shadow-xl max-h-[90vh] overflow-y-auto">
            {reservationSuccess ? (
              <div className="text-center py-8">
                <CheckCircle className="h-16 w-16 text-green-500 mx-auto mb-4" />
                <h3 className="text-xl font-semibold text-slate-800 dark:text-white mb-2">
                  ¡Reserva Confirmada!
                </h3>
                <p className="text-slate-600 dark:text-slate-300">
                  El espacio "{reservationData.spaceName}" ha sido reservado exitosamente.
                </p>
              </div>
            ) : (
              <>
                <div className="flex justify-between items-start mb-6">
                  <div>
                    <h3 className="text-xl font-semibold text-slate-800 dark:text-white">
                      Reservar Espacio
                    </h3>
                    <p className="text-slate-500 dark:text-slate-400 text-sm mt-1">
                      Complete los datos para agendar
                    </p>
                  </div>
                  <button 
                    onClick={() => setShowReservation(false)}
                    className="text-slate-400 hover:text-slate-600 dark:hover:text-slate-300"
                  >
                    <X className="h-6 w-6" />
                  </button>
                </div>
                
                {/* Space Info Header */}
                <div className="bg-blue-50 dark:bg-blue-900/30 p-4 rounded-lg mb-6">
                  <div className="flex items-center gap-3">
                    <Building2 className="h-10 w-10 text-blue-600 dark:text-blue-400" />
                    <div>
                      <h4 className="font-semibold text-slate-800 dark:text-white">{reservationData.spaceName}</h4>
                      <div className="flex items-center gap-4 text-sm text-slate-600 dark:text-slate-300">
                        <span>ID: <strong>{reservationData.installationId}</strong></span>
                        <span className="flex items-center">
                          <Users className="h-4 w-4 mr-1" />
                          Capacidad: <strong>{reservationData.spaceCapacity}</strong>
                        </span>
                      </div>
                    </div>
                  </div>
                </div>
                
                <div className="space-y-5">
                  {/* Event Type */}
                  <div>
                    <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-2">
                      Tipo de Evento *
                    </label>
                    <div className="grid grid-cols-2 md:grid-cols-4 gap-2">
                      {[
                        { value: 'class', label: 'Clase', icon: '📚' },
                        { value: 'meeting', label: 'Reunión', icon: '👥' },
                        { value: 'event', label: 'Evento', icon: '🎉' },
                        { value: 'other', label: 'Otro', icon: '📋' }
                      ].map(type => (
                        <button
                          key={type.value}
                          onClick={() => setReservationData({...reservationData, eventType: type.value})}
                          className={`p-3 rounded-lg border-2 text-center transition-all ${
                            reservationData.eventType === type.value
                              ? 'border-blue-500 bg-blue-50 dark:bg-blue-900/30'
                              : 'border-slate-200 dark:border-slate-600 hover:border-slate-300'
                          }`}
                        >
                          <span className="text-2xl block mb-1">{type.icon}</span>
                          <span className="text-sm font-medium text-slate-700 dark:text-slate-300">{type.label}</span>
                        </button>
                      ))}
                    </div>
                  </div>
                  
                  {/* Date Range */}
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div>
                      <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                        Fecha Inicio *
                      </label>
                      <input
                        type="date"
                        value={reservationData.startDate}
                        onChange={(e) => setReservationData({...reservationData, startDate: e.target.value})}
                        className="w-full px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 dark:bg-slate-700 dark:border-slate-600 dark:text-white"
                        min={new Date().toISOString().split('T')[0]}
                      />
                    </div>
                    <div>
                      <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                        Fecha Fin *
                      </label>
                      <input
                        type="date"
                        value={reservationData.endDate}
                        onChange={(e) => setReservationData({...reservationData, endDate: e.target.value})}
                        className="w-full px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 dark:bg-slate-700 dark:border-slate-600 dark:text-white"
                        min={reservationData.startDate || new Date().toISOString().split('T')[0]}
                      />
                    </div>
                  </div>
                  
                  {/* Time Range with Schedule Limits */}
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div>
                      <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                        Hora Inicio *
                      </label>
                      <input
                        type="time"
                        value={reservationData.startTime}
                        onChange={(e) => setReservationData({...reservationData, startTime: e.target.value})}
                        className="w-full px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 dark:bg-slate-700 dark:border-slate-600 dark:text-white"
                        min={SCHEDULE_LIMITS.weekday.start}
                      />
                    </div>
                    <div>
                      <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                        Hora Fin *
                      </label>
                      <input
                        type="time"
                        value={reservationData.endTime}
                        onChange={(e) => setReservationData({...reservationData, endTime: e.target.value})}
                        className="w-full px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 dark:bg-slate-700 dark:border-slate-600 dark:text-white"
                        max={reservationData.selectedDays.some(d => d === 'saturday' || d === 'sunday') 
                          ? SCHEDULE_LIMITS.weekend.end 
                          : SCHEDULE_LIMITS.weekday.end}
                      />
                    </div>
                  </div>
                  
                  {/* Schedule Info */}
                  <div className="text-xs text-amber-600 dark:text-amber-400 bg-amber-50 dark:bg-amber-900/20 p-2 rounded-lg">
                    ⏰ {getScheduleHelpText()}
                  </div>
                  
                  {/* Days of Week Selection */}
                  <div>
                    <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-2">
                      Días de la Semana *
                    </label>
                    <p className="text-xs text-slate-500 dark:text-slate-400 mb-2">
                      Seleccione los días en que se usará el espacio dentro del rango de fechas
                    </p>
                    <div className="flex flex-wrap gap-2">
                      {DAYS_OF_WEEK.map(day => (
                        <button
                          key={day.id}
                          onClick={() => toggleDay(day.id)}
                          className={`w-12 h-12 rounded-full font-medium transition-all ${
                            reservationData.selectedDays.includes(day.id)
                              ? 'bg-blue-600 text-white'
                              : 'bg-slate-100 text-slate-600 dark:bg-slate-700 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-600'
                          }`}
                          title={day.name}
                        >
                          {day.short}
                        </button>
                      ))}
                    </div>
                    {reservationData.selectedDays.length > 0 && (
                      <p className="text-sm text-blue-600 dark:text-blue-400 mt-2">
                        Seleccionados: {reservationData.selectedDays.map(d => 
                          DAYS_OF_WEEK.find(day => day.id === d)?.name
                        ).join(', ')}
                      </p>
                    )}
                  </div>
                  
                  {/* Purpose */}
                  <div>
                    <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                      Propósito / Descripción
                    </label>
                    <textarea
                      value={reservationData.purpose}
                      onChange={(e) => setReservationData({...reservationData, purpose: e.target.value})}
                      placeholder="Ej: Clase de Matemáticas II, Reunión de departamento, etc."
                      className="w-full px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 dark:bg-slate-700 dark:border-slate-600 dark:text-white"
                      rows={2}
                    />
                  </div>
                  
                  {/* Attendees */}
                  <div>
                    <label className="block text-sm font-medium text-slate-700 dark:text-slate-300 mb-1">
                      Número de Asistentes
                    </label>
                    <input
                      type="number"
                      value={reservationData.attendees}
                      onChange={(e) => setReservationData({...reservationData, attendees: e.target.value})}
                      placeholder="Cantidad esperada de personas"
                      className="w-full px-3 py-2 border border-slate-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 dark:bg-slate-700 dark:border-slate-600 dark:text-white"
                      min="1"
                      max={reservationData.spaceCapacity}
                    />
                    {reservationData.attendees && parseInt(reservationData.attendees) > reservationData.spaceCapacity && (
                      <p className="text-sm text-red-500 mt-1">
                        ⚠️ El número de asistentes excede la capacidad del espacio ({reservationData.spaceCapacity})
                      </p>
                    )}
                  </div>

                  {/* Error Message */}
                  {reservationError && (
                    <div className="p-3 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg">
                      <p className="text-sm text-red-600 dark:text-red-400">{reservationError}</p>
                    </div>
                  )}
                </div>
                
                <div className="flex gap-3 mt-6">
                  <Button
                    variant="secondary"
                    className="flex-1"
                    onClick={() => {
                      setShowReservation(false);
                      setReservationError(null);
                    }}
                  >
                    Cancelar
                  </Button>
                  <Button
                    className="flex-1"
                    onClick={handleReservation}
                    disabled={
                      !reservationData.startDate || 
                      !reservationData.endDate || 
                      !reservationData.startTime || 
                      !reservationData.endTime ||
                      reservationData.selectedDays.length === 0
                    }
                  >
                    Confirmar Reserva
                  </Button>
                </div>
              </>
            )}
          </div>
        </div>
      )}
      
      {/* Feature Manager Modal */}
      {showFeatureManager && featureManagerSpace && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <div className="bg-white dark:bg-slate-800 rounded-lg p-6 max-w-3xl w-full mx-4 shadow-xl max-h-[90vh] overflow-y-auto">
            {featureSaveSuccess ? (
              <div className="text-center py-8">
                <CheckCircle className="h-16 w-16 text-green-500 mx-auto mb-4" />
                <h3 className="text-xl font-semibold text-slate-800 dark:text-white mb-2">
                  ¡Características Guardadas!
                </h3>
                <p className="text-slate-600 dark:text-slate-300">
                  Las características del espacio han sido actualizadas.
                </p>
              </div>
            ) : (
              <>
                <div className="flex justify-between items-start mb-6">
                  <div>
                    <h3 className="text-xl font-semibold text-slate-800 dark:text-white">
                      Gestionar Características del Aula
                    </h3>
                    <p className="text-slate-500 dark:text-slate-400 text-sm mt-1">
                      {featureManagerSpace.name}
                    </p>
                  </div>
                  <button 
                    onClick={() => setShowFeatureManager(false)}
                    className="text-slate-400 hover:text-slate-600 dark:hover:text-slate-300"
                  >
                    <X className="h-6 w-6" />
                  </button>
                </div>
                
                <div className="mb-4">
                  <p className="text-sm text-slate-600 dark:text-slate-400">
                    Seleccione los equipos y características disponibles en este espacio:
                  </p>
                  <p className="text-sm text-blue-600 dark:text-blue-400 mt-1">
                    {selectedFeatures.length} característica(s) seleccionada(s)
                  </p>
                </div>
                
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2 max-h-[50vh] overflow-y-auto p-1">
                  {AVAILABLE_FEATURES.map(feature => (
                    <label
                      key={feature.id}
                      className={`flex items-center p-3 rounded-lg border-2 cursor-pointer transition-all ${
                        selectedFeatures.includes(feature.name)
                          ? 'border-blue-500 bg-blue-50 dark:bg-blue-900/30'
                          : 'border-slate-200 dark:border-slate-600 hover:border-slate-300 dark:hover:border-slate-500'
                      }`}
                    >
                      <input
                        type="checkbox"
                        checked={selectedFeatures.includes(feature.name)}
                        onChange={() => toggleFeature(feature.name)}
                        className="sr-only"
                      />
                      <span className={`w-6 h-6 rounded flex items-center justify-center mr-3 ${
                        selectedFeatures.includes(feature.name)
                          ? 'bg-blue-600 text-white'
                          : 'bg-slate-200 dark:bg-slate-600'
                      }`}>
                        {selectedFeatures.includes(feature.name) && (
                          <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                          </svg>
                        )}
                      </span>
                      <span className="text-sm text-slate-700 dark:text-slate-300">
                        <span className="text-slate-400 dark:text-slate-500 mr-1">{feature.id}.</span>
                        {feature.name}
                      </span>
                    </label>
                  ))}
                </div>
                
                <div className="flex gap-3 mt-6 pt-4 border-t border-slate-200 dark:border-slate-700">
                  <Button
                    variant="secondary"
                    className="flex-1"
                    onClick={() => setShowFeatureManager(false)}
                  >
                    Cancelar
                  </Button>
                  <Button
                    className="flex-1"
                    onClick={saveFeatures}
                  >
                    Guardar Características
                  </Button>
                </div>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  );
};

export default AIAssistant;