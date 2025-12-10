import { Bot, Loader2, Maximize2, MessageSquare, Minimize2, Search, Send, Sparkles, User, X } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { useTheme } from '../../context/ThemeContext';

interface LayoutData {
  largo: number;
  ancho: number;
  tipoEspacio: string;
  elementos: Array<{ tipo: string; cantidad: number }>;
  esViable: boolean;
}

interface Message {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: Date;
  suggestions?: string[];
  spacesFound?: Array<{
    id: number;
    nombre: string;
    tipo: string;
    disponible: boolean;
  }>;
  layoutData?: LayoutData;
  is_reservation_intent?: boolean;  // Nuevo: indica si es una intención de reserva
}

interface ChatbotProps {
  isOpen: boolean;
  onClose: () => void;
}

const API_BASE_URL = 'http://localhost:8000/api/v1';

const Chatbot = ({ isOpen, onClose }: ChatbotProps) => {
  const { theme } = useTheme();
  const isDark = theme === 'dark';
  const [messages, setMessages] = useState<Message[]>([
    {
      id: '1',
      role: 'assistant',
      content: '¡Hola! Soy el asistente virtual de SpaceIQ. Puedo ayudarte a:\n\n• Encontrar espacios disponibles según tus necesidades\n• Informarte sobre equipos y características de los espacios\n• Dar recomendaciones basadas en capacidad y tipo\n\n¿En qué puedo ayudarte hoy?',
      timestamp: new Date(),
      suggestions: [
        '¿Qué espacios tienen proyector?',
        '¿Cuál es el aula más grande?',
        'Buscar laboratorio disponible'
      ]
    }
  ]);
  const [inputMessage, setInputMessage] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [isMinimized, setIsMinimized] = useState(false);
  const [_error, setError] = useState<string | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  // Función para detectar y limpiar planos ASCII de la respuesta
  const processResponse = (response: string): { cleanedContent: string; layoutData?: LayoutData } => {
    // Detectar si hay un plano ASCII (patrones típicos)
    const asciiPatterns = [
      /[-]{10,}/g,  // Líneas de guiones
      /[|]+.*[|]+/g, // Líneas con barras verticales
      /\[.*\]/g,     // Corchetes
      /[MVPC\s]{20,}/g, // Patrones repetitivos de letras
    ];
    
    let hasAsciiPlan = false;
    for (const pattern of asciiPatterns) {
      if (pattern.test(response) && response.includes('Plano')) {
        hasAsciiPlan = true;
        break;
      }
    }

    if (hasAsciiPlan) {
      // Eliminar el plano ASCII de la respuesta
      let cleanedContent = response;
      
      // Eliminar bloques que parezcan planos ASCII
      cleanedContent = cleanedContent.replace(/🗺️\s*Plano de Distribución[\s\S]*?(?=\n\n[A-Z🔹💡⚠️]|$)/gi, '');
      cleanedContent = cleanedContent.replace(/[-|]{5,}[\s\S]*?[-|]{5,}/g, '');
      cleanedContent = cleanedContent.replace(/\n{3,}/g, '\n\n');
      cleanedContent = cleanedContent.trim();

      // Agregar nota sobre visualización gráfica
      if (cleanedContent && !cleanedContent.includes('visualización gráfica')) {
        cleanedContent += '\n\n📊 *Usa el Asistente IA en el menú lateral para ver la distribución gráfica del espacio.*';
      }

      return { cleanedContent };
    }

    return { cleanedContent: response };
  };

  // Auto-scroll to bottom when new messages arrive
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  // Focus input when chat opens
  useEffect(() => {
    if (isOpen && !isMinimized) {
      inputRef.current?.focus();
    }
  }, [isOpen, isMinimized]);

  const getAuthToken = (): string | null => {
    // Get token from localStorage - matches AuthContext implementation
    const token = localStorage.getItem('access_token');
    if (token) {
      return token;
    }
    return null;
  };

  const sendMessage = async (messageText: string) => {
    if (!messageText.trim() || isLoading) return;

    const userMessage: Message = {
      id: Date.now().toString(),
      role: 'user',
      content: messageText.trim(),
      timestamp: new Date()
    };

    setMessages(prev => [...prev, userMessage]);
    setInputMessage('');
    setIsLoading(true);
    setError(null);

    try {
      const token = getAuthToken();
      
      if (!token) {
        // If no token, show a mock response or prompt to login
        const mockResponse: Message = {
          id: (Date.now() + 1).toString(),
          role: 'assistant',
          content: 'Para usar el chatbot con IA, necesitas iniciar sesión. Por ahora, puedo mostrarte información básica del sistema.\n\n¿Te gustaría iniciar sesión para acceder a todas las funcionalidades?',
          timestamp: new Date(),
          suggestions: ['Ver espacios disponibles', 'Información del sistema']
        };
        setMessages(prev => [...prev, mockResponse]);
        setIsLoading(false);
        return;
      }

      // Preparar historial de conversación (excluyendo el mensaje actual del usuario)
      const conversationHistory = messages.map(msg => ({
        role: msg.role,
        content: msg.content,
        timestamp: msg.timestamp.toISOString()
      }));

      const response = await fetch(`${API_BASE_URL}/chatbot/chat`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({
          message: messageText.trim(),
          context: null,
          conversation_history: conversationHistory
        })
      });

      if (!response.ok) {
        if (response.status === 401) {
          throw new Error('Sesión expirada. Por favor, inicia sesión nuevamente.');
        }
        if (response.status === 503) {
          throw new Error('El servicio de IA no está disponible en este momento.');
        }
        if (response.status === 409) {
          // Conflicto de horario - mostrar mensaje detallado
          const errorData = await response.json();
          const conflictMessage: Message = {
            id: (Date.now() + 1).toString(),
            role: 'assistant',
            content: `⚠️ **Conflicto de Horario Detectado**\n\n${errorData.detail || 'El espacio no está disponible en el horario solicitado.'}\n\nPor favor, intenta con:\n• Otro horario\n• Mayor o menor capacidad\n• Diferente tipo de espacio`,
            timestamp: new Date(),
            suggestions: ['Ver espacios disponibles', 'Buscar otro horario']
          };
          setMessages(prev => [...prev, conflictMessage]);
          setIsLoading(false);
          return;
        }
        const errorData = await response.json();
        throw new Error(errorData.detail || 'Error al procesar el mensaje');
      }

      const data = await response.json();

      // Procesar y limpiar la respuesta (eliminar planos ASCII)
      const { cleanedContent, layoutData } = processResponse(data.response);

      const assistantMessage: Message = {
        id: (Date.now() + 1).toString(),
        role: 'assistant',
        content: cleanedContent,
        timestamp: new Date(data.timestamp),
        suggestions: data.suggestions,
        spacesFound: data.spaces_mentioned,
        layoutData: layoutData,
        is_reservation_intent: data.is_reservation_intent || false
      };

      setMessages(prev => [...prev, assistantMessage]);
    } catch (err) {
      const errorMessage = err instanceof Error ? err.message : 'Error desconocido';
      setError(errorMessage);
      
      const errorResponse: Message = {
        id: (Date.now() + 1).toString(),
        role: 'assistant',
        content: `Lo siento, hubo un problema: ${errorMessage}\n\nPor favor, intenta de nuevo en unos momentos.`,
        timestamp: new Date(),
        suggestions: ['Intentar de nuevo', 'Ver ayuda']
      };
      setMessages(prev => [...prev, errorResponse]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    sendMessage(inputMessage);
  };

  const handleSuggestionClick = (suggestion: string) => {
    sendMessage(suggestion);
  };

  if (!isOpen) return null;

  return (
    <div className={`fixed bottom-4 right-4 z-50 transition-all duration-300 ${
      isMinimized ? 'w-72' : 'w-[480px]'
    }`}>
      {/* Chat Container - Square corners */}
      <div className={`rounded-none shadow-2xl border overflow-hidden ${
        isDark ? 'bg-slate-800 border-slate-700' : 'bg-white border-slate-200'
      }`}>
        {/* Header */}
        <div className={`px-4 py-3 flex items-center justify-between ${isDark ? 'bg-slate-900' : 'bg-slate-700'}`}>
          <div className="flex items-center gap-2">
            <div className={`p-1.5 rounded-lg ${isDark ? 'bg-slate-700' : 'bg-slate-600'}`}>
              <Bot className="h-5 w-5 text-white" />
            </div>
            <div>
              <h3 className="text-white font-semibold text-sm">Asistente SpaceIQ</h3>
              <p className="text-slate-300 text-xs">Powered by Gemini AI</p>
            </div>
          </div>
          <div className="flex items-center gap-1">
            <button
              onClick={() => setIsMinimized(!isMinimized)}
              className={`p-1.5 rounded-lg transition-colors ${isDark ? 'hover:bg-slate-700' : 'hover:bg-slate-600'}`}
            >
              {isMinimized ? (
                <Maximize2 className="h-4 w-4 text-white" />
              ) : (
                <Minimize2 className="h-4 w-4 text-white" />
              )}
            </button>
            <button
              onClick={onClose}
              className={`p-1.5 rounded-lg transition-colors ${isDark ? 'hover:bg-slate-700' : 'hover:bg-slate-600'}`}
            >
              <X className="h-4 w-4 text-white" />
            </button>
          </div>
        </div>

        {/* Messages Area */}
        {!isMinimized && (
          <>
            <div className={`h-72 overflow-y-auto p-4 space-y-4 ${isDark ? 'bg-slate-900/50' : 'bg-slate-50'}`}>
              {messages.map((message) => (
                <div
                  key={message.id}
                  className={`flex ${message.role === 'user' ? 'justify-end' : 'justify-start'}`}
                >
                  <div className={`max-w-[85%] ${message.role === 'user' ? 'order-2' : 'order-1'}`}>
                    <div className={`flex items-start gap-2 ${message.role === 'user' ? 'flex-row-reverse' : ''}`}>
                      <div className={`p-1.5 rounded-full flex-shrink-0 ${
                        message.role === 'user' 
                          ? (isDark ? 'bg-slate-600' : 'bg-slate-600')
                          : (isDark ? 'bg-slate-600' : 'bg-slate-500')
                      }`}>
                        {message.role === 'user' ? (
                          <User className="h-4 w-4 text-white" />
                        ) : (
                          <Sparkles className="h-4 w-4 text-white" />
                        )}
                      </div>
                      <div className={`rounded-2xl px-4 py-2.5 ${
                        message.role === 'user'
                          ? 'bg-slate-600 text-white rounded-br-md'
                          : isDark 
                            ? 'bg-slate-700 text-slate-200 rounded-bl-md shadow-sm border border-slate-600' 
                            : 'bg-white text-slate-800 rounded-bl-md shadow-sm border border-slate-200'
                      }`}>
                        <p className="text-sm whitespace-pre-wrap">{message.content}</p>
                        <p className={`text-xs mt-1 ${
                          message.role === 'user' ? 'text-slate-300' : (isDark ? 'text-slate-400' : 'text-slate-400')
                        }`}>
                          {message.timestamp.toLocaleTimeString('es-CO', { hour: '2-digit', minute: '2-digit' })}
                        </p>
                      </div>
                    </div>

                    {/* Suggestions */}
                    {message.suggestions && message.suggestions.length > 0 && (
                      <div className="mt-2 flex flex-wrap gap-1.5 ml-8">
                        {message.suggestions.map((suggestion, index) => (
                          <button
                            key={index}
                            onClick={() => handleSuggestionClick(suggestion)}
                            className={`text-xs px-3 py-1.5 rounded-full transition-colors ${
                              isDark 
                                ? 'bg-slate-700 text-slate-300 hover:bg-slate-600' 
                                : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                            }`}
                          >
                            {suggestion}
                          </button>
                        ))}
                      </div>
                    )}

                    {/* Reservation Intent Button */}
                    {message.is_reservation_intent && message.role === 'assistant' && (
                      <div className="mt-3 ml-8">
                        <div className={`border rounded-lg p-3 ${
                          isDark ? 'bg-emerald-900/30 border-emerald-700' : 'bg-emerald-50 border-emerald-200'
                        }`}>
                          <p className={`text-xs mb-2 font-medium ${isDark ? 'text-emerald-300' : 'text-emerald-800'}`}>
                            💡 ¿Te gustaría que busque automáticamente el mejor espacio disponible?
                          </p>
                          <button
                            onClick={() => handleSuggestionClick(`Por favor busca y reserva automáticamente un espacio según lo que te indiqué`)}
                            className="w-full text-sm px-4 py-2 bg-emerald-600 text-white rounded-lg hover:bg-emerald-700 transition-all shadow-sm font-medium flex items-center justify-center gap-2"
                          >
                            <Search className="h-4 w-4" />
                            Buscar y Reservar Automáticamente
                          </button>
                        </div>
                      </div>
                    )}

                    {/* Spaces Found */}
                    {message.spacesFound && message.spacesFound.length > 0 && (
                      <div className="mt-2 ml-8 space-y-1">
                        <p className={`text-xs ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>Espacios mencionados:</p>
                        {message.spacesFound.map((space) => (
                          <div
                            key={space.id}
                            className={`flex items-center gap-2 text-xs px-2 py-1 rounded-lg ${
                              isDark ? 'bg-slate-700' : 'bg-slate-100'
                            }`}
                          >
                            <span className={`w-2 h-2 rounded-full ${space.disponible ? 'bg-green-500' : 'bg-red-500'}`} />
                            <span className={`font-medium ${isDark ? 'text-slate-200' : ''}`}>{space.nombre}</span>
                            <span className={isDark ? 'text-slate-400' : 'text-slate-400'}>({space.tipo})</span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              ))}

              {/* Loading indicator */}
              {isLoading && (
                <div className="flex justify-start">
                  <div className={`flex items-center gap-2 rounded-2xl px-4 py-3 shadow-sm border ${
                    isDark ? 'bg-slate-700 border-slate-600' : 'bg-white border-slate-200'
                  }`}>
                    <Loader2 className="h-4 w-4 animate-spin text-slate-600" />
                    <span className={`text-sm ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>Pensando...</span>
                  </div>
                </div>
              )}

              <div ref={messagesEndRef} />
            </div>

            {/* Quick Actions */}
            <div className={`px-4 py-2 border-t ${isDark ? 'bg-slate-800 border-slate-700' : 'bg-white border-slate-200'}`}>
              <div className="flex gap-2 overflow-x-auto pb-1">
                <button
                  onClick={() => handleSuggestionClick('¿Qué espacios están disponibles?')}
                  className={`flex items-center gap-1 text-xs px-2.5 py-1.5 rounded-full whitespace-nowrap ${
                    isDark ? 'bg-emerald-900/30 text-emerald-400 hover:bg-emerald-900/50' : 'bg-emerald-50 text-emerald-700 hover:bg-emerald-100'
                  }`}
                >
                  <Search className="h-3 w-3" />
                  Disponibles
                </button>
                <button
                  onClick={() => handleSuggestionClick('Recomiéndame un espacio para 30 personas')}
                  className={`flex items-center gap-1 text-xs px-2.5 py-1.5 rounded-full whitespace-nowrap ${
                    isDark ? 'bg-slate-700 text-slate-300 hover:bg-slate-600' : 'bg-slate-100 text-slate-700 hover:bg-slate-200'
                  }`}
                >
                  <Sparkles className="h-3 w-3" />
                  Recomendar
                </button>
                <button
                  onClick={() => handleSuggestionClick('¿Qué laboratorios hay disponibles?')}
                  className={`flex items-center gap-1 text-xs px-2.5 py-1.5 rounded-full whitespace-nowrap ${
                    isDark ? 'bg-amber-900/30 text-amber-400 hover:bg-amber-900/50' : 'bg-amber-50 text-amber-700 hover:bg-amber-100'
                  }`}
                >
                  <MessageSquare className="h-3 w-3" />
                  Laboratorios
                </button>
              </div>
            </div>

            {/* Input Area */}
            <form onSubmit={handleSubmit} className={`p-4 border-t ${isDark ? 'bg-slate-800 border-slate-700' : 'bg-white border-slate-200'}`}>
              <div className="flex items-center gap-2">
                <input
                  ref={inputRef}
                  type="text"
                  value={inputMessage}
                  onChange={(e) => setInputMessage(e.target.value)}
                  placeholder="Escribe tu mensaje..."
                  className={`flex-1 px-4 py-2.5 rounded-xl text-sm focus:outline-none focus:ring-2 ${
                    isDark 
                      ? 'bg-slate-700 focus:ring-slate-500 text-slate-200 placeholder-slate-400' 
                      : 'bg-slate-100 focus:ring-slate-400 text-slate-800 placeholder-slate-400'
                  }`}
                  disabled={isLoading}
                />
                <button
                  type="submit"
                  disabled={!inputMessage.trim() || isLoading}
                  className="p-2.5 bg-slate-600 text-white rounded-xl hover:bg-slate-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                >
                  <Send className="h-5 w-5" />
                </button>
              </div>
            </form>
          </>
        )}

        {/* Minimized View */}
        {isMinimized && (
          <div className={`p-3 ${isDark ? 'bg-slate-700' : 'bg-slate-50'}`}>
            <p className={`text-xs text-center ${isDark ? 'text-slate-400' : 'text-slate-500'}`}>
              Click para expandir el chat
            </p>
          </div>
        )}
      </div>
    </div>
  );
};

export default Chatbot;
