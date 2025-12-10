/**
 * Utilidades para validación de horarios de reservas
 * 
 * Restricciones:
 * - Lunes a Viernes: 6:00 AM - 11:00 PM
 * - Sábado y Domingo: 6:00 AM - 6:00 PM
 */

export interface ScheduleValidationResult {
  isValid: boolean;
  error?: string;
  adjustedStartTime?: string;
  adjustedEndTime?: string;
}

// Horarios permitidos
export const SCHEDULE_LIMITS = {
  weekday: {
    start: '06:00',
    end: '23:00',
    label: 'Lunes a Viernes: 6:00 AM - 11:00 PM'
  },
  weekend: {
    start: '06:00',
    end: '18:00',
    label: 'Sábado y Domingo: 6:00 AM - 6:00 PM'
  }
};

/**
 * Obtiene el día de la semana (0 = domingo, 6 = sábado)
 */
export function getDayOfWeek(dateString: string): number {
  const date = new Date(dateString + 'T00:00:00');
  return date.getDay();
}

/**
 * Verifica si una fecha es fin de semana
 */
export function isWeekend(dateString: string): boolean {
  const day = getDayOfWeek(dateString);
  return day === 0 || day === 6; // Domingo = 0, Sábado = 6
}

/**
 * Obtiene los límites de horario para una fecha específica
 */
export function getScheduleLimits(dateString: string): { start: string; end: string; label: string } {
  return isWeekend(dateString) ? SCHEDULE_LIMITS.weekend : SCHEDULE_LIMITS.weekday;
}

/**
 * Convierte una hora string (HH:MM) a minutos desde medianoche
 */
export function timeToMinutes(time: string): number {
  const [hours, minutes] = time.split(':').map(Number);
  return hours * 60 + minutes;
}

/**
 * Convierte minutos desde medianoche a hora string (HH:MM)
 */
export function minutesToTime(minutes: number): string {
  const hours = Math.floor(minutes / 60);
  const mins = minutes % 60;
  return `${hours.toString().padStart(2, '0')}:${mins.toString().padStart(2, '0')}`;
}

/**
 * Valida si un horario está dentro de los límites permitidos
 */
export function validateSchedule(
  date: string,
  startTime: string,
  endTime: string
): ScheduleValidationResult {
  if (!date || !startTime || !endTime) {
    return { isValid: false, error: 'Fecha y horarios son requeridos' };
  }

  const limits = getScheduleLimits(date);
  const startMinutes = timeToMinutes(startTime);
  const endMinutes = timeToMinutes(endTime);
  const limitStartMinutes = timeToMinutes(limits.start);
  const limitEndMinutes = timeToMinutes(limits.end);

  // Verificar que hora inicio sea antes de hora fin
  if (startMinutes >= endMinutes) {
    return { 
      isValid: false, 
      error: 'La hora de inicio debe ser anterior a la hora de fin' 
    };
  }

  // Verificar límites
  if (startMinutes < limitStartMinutes) {
    return { 
      isValid: false, 
      error: `La hora de inicio no puede ser antes de las ${limits.start}. ${limits.label}` 
    };
  }

  if (endMinutes > limitEndMinutes) {
    return { 
      isValid: false, 
      error: `La hora de fin no puede ser después de las ${limits.end}. ${limits.label}` 
    };
  }

  return { isValid: true };
}

/**
 * Obtiene el rango de horas disponibles para un día específico
 */
export function getAvailableTimeRange(dateString: string): { minTime: string; maxTime: string } {
  const limits = getScheduleLimits(dateString);
  return {
    minTime: limits.start,
    maxTime: limits.end
  };
}

/**
 * Genera un mensaje de ayuda sobre los horarios permitidos
 */
export function getScheduleHelpText(dateString?: string): string {
  if (!dateString) {
    return `Horarios: Lun-Vie 7:00-22:00, Sáb-Dom 7:00-18:00`;
  }
  const limits = getScheduleLimits(dateString);
  return limits.label;
}

/**
 * Valida múltiples días de reserva
 */
export function validateMultipleDays(
  startDate: string,
  endDate: string,
  selectedDays: string[],
  startTime: string,
  endTime: string
): ScheduleValidationResult {
  // Mapeo de nombres de días a números (0 = domingo)
  const dayMap: Record<string, number> = {
    'sunday': 0,
    'monday': 1,
    'tuesday': 2,
    'wednesday': 3,
    'thursday': 4,
    'friday': 5,
    'saturday': 6
  };

  // Verificar si algún día seleccionado es fin de semana
  const hasWeekend = selectedDays.some(day => 
    dayMap[day] === 0 || dayMap[day] === 6
  );

  // Si hay días de fin de semana, validar contra horario de fin de semana
  if (hasWeekend) {
    const endMinutes = timeToMinutes(endTime);
    const weekendEndMinutes = timeToMinutes(SCHEDULE_LIMITS.weekend.end);
    
    if (endMinutes > weekendEndMinutes) {
      return {
        isValid: false,
        error: `Para Sábado/Domingo, la hora de fin no puede ser después de las 18:00`
      };
    }
  }

  // Validar hora de inicio (7 AM para todos los días)
  const startMinutes = timeToMinutes(startTime);
  const minStartMinutes = timeToMinutes('07:00');
  
  if (startMinutes < minStartMinutes) {
    return {
      isValid: false,
      error: 'La hora de inicio no puede ser antes de las 07:00'
    };
  }

  // Validar hora de fin máxima según los días seleccionados
  const hasWeekday = selectedDays.some(day => 
    ![0, 6].includes(dayMap[day])
  );

  if (hasWeekday && !hasWeekend) {
    const endMinutes = timeToMinutes(endTime);
    const weekdayEndMinutes = timeToMinutes(SCHEDULE_LIMITS.weekday.end);
    
    if (endMinutes > weekdayEndMinutes) {
      return {
        isValid: false,
        error: 'La hora de fin no puede ser después de las 22:00 (Lun-Vie)'
      };
    }
  }

  return { isValid: true };
}

/**
 * Formatea un día de la semana para mostrar
 */
export function formatDayName(day: string): string {
  const names: Record<string, string> = {
    'monday': 'Lunes',
    'tuesday': 'Martes',
    'wednesday': 'Miércoles',
    'thursday': 'Jueves',
    'friday': 'Viernes',
    'saturday': 'Sábado',
    'sunday': 'Domingo'
  };
  return names[day] || day;
}
