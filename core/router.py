"""
Router Module - Sistema de Enrutamiento Inteligente
═══════════════════════════════════════════════════════════════════════════════

"The right tool for the right job. Three minds, one intelligent dispatcher."
— Engineering Protocols, Raziel Relay LLM

Este router analiza cada consulta y decide qué combinación de modelos usar:
- Consultas simples → Solo Gemini (rápido y económico)
- Consultas técnicas/místicas → Gemini + GPT-4o + Claude (máxima profundidad)
- Consultas de código → Gemini + GPT-4o (sin Claude)

Incluye fallback automático cuando un modelo falla.
═══════════════════════════════════════════════════════════════════════════════
"""

import re
import logging
from typing import Dict, Tuple, Optional
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)


class QueryComplexity(Enum):
    """Niveles de complejidad de consulta"""
    SIMPLE = "simple"           # Saludos, preguntas rápidas
    MODERATE = "moderate"       # Consultas técnicas básicas
    COMPLEX = "complex"         # Análisis profundo, código, misticismo
    MYSTICAL = "mystical"       # Sefer Raziel, sabiduría espiritual


@dataclass
class RoutingDecision:
    """Decisión de enrutamiento"""
    complexity: QueryComplexity
    use_context: bool
    use_response: bool
    use_review: bool
    tier: str  # "free" o "premium"
    reasoning: str
    keywords_found: list


class IntelligentRouter:
    """
    Sistema de Enrutamiento Inteligente
    
    "In the Foundation novels, Hari Seldon's equations predicted the optimal
    path. Our router predicts the optimal model combination."
    
    Características:
    - Clasificación automática de complejidad
    - Detección de palabras clave especializadas
    - Fallback automático si un modelo falla
    - Optimización de costos según tier del usuario
    """
    
    # Palabras clave por categoría
    SIMPLE_KEYWORDS = [
        'hola', 'hi', 'hello', 'gracias', 'thanks', 'adiós', 'bye',
        'qué tal', 'cómo estás', 'buenos días', 'buenas tardes',
        'ayuda', 'help'
    ]
    
    TECHNICAL_KEYWORDS = [
        'algoritmo', 'código', 'programación', 'función', 'clase',
        'variable', 'array', 'lista', 'diccionario', 'bucle', 'loop',
        'estructura', 'datos', 'base de datos', 'sql', 'api',
        'backend', 'frontend', 'servidor', 'cliente',
        'estabilidad', 'transitorio', 'sistema', 'análisis',
        'optimización', 'performance', 'eficiencia',
        # Power and mechanical engineering (Spanish, English, German)
        'turbina', 'turbine', 'generador', 'generator', 'potencia',
        'reactiva', 'reactive', 'factor de potencia', 'power factor',
        'tensión', 'voltaje', 'voltage', 'spannung', 'frecuencia', 'frequency',
        'frequenz', 'transformador', 'transformer', 'compresor', 'compressor',
        'verdichter', 'combustión', 'combustion', 'termodinámica',
        'thermodynamic', 'efficiency', 'wirkungsgrad', 'leistung',
        # Japanese
        'タービン', '発電', '出力', '電力', '電圧', '力率', '効率', '圧縮機',
        # Chinese
        '涡轮', '轮机', '发电', '功率', '电压', '电流', '效率', '变压器', '压气机'
    ]

    # Japanese kana and CJK ideographs: these scripts do not separate words
    # with spaces, so a whole sentence would otherwise count as one word.
    CJK_CHARS = re.compile(r'[぀-ヿ一-鿿가-힯]')
    
    MYSTICAL_KEYWORDS = [
        'sefer', 'raziel', 'kabbalah', 'cábala', 'místico', 'mystical',
        'espiritual', 'spiritual', 'divino', 'divine', 'sabiduría',
        'wisdom', 'angel', 'ángel', 'celestial', 'sagrado', 'sacred',
        'tmf', 'transformación', 'enlightenment', 'iluminación',
        'meditación', 'meditation', 'conciencia', 'consciousness'
    ]
    
    CODE_PATTERNS = [
        r'def\s+\w+',           # Python functions
        r'class\s+\w+',         # Python classes
        r'import\s+\w+',        # Python imports
        r'function\s+\w+',      # JavaScript functions
        r'const\s+\w+\s*=',     # JavaScript const
        r'let\s+\w+\s*=',       # JavaScript let
        r'<\w+>',               # HTML tags
        r'\{\s*\w+:',           # JSON objects
    ]
    
    def __init__(self):
        """Inicializar el router inteligente"""
        self.fallback_history = []
        logger.info("IntelligentRouter initialized")
    
    def _word_count(self, text: str) -> int:
        """Approximate word count; two CJK characters count as one word."""
        cjk = len(self.CJK_CHARS.findall(text))
        if not cjk:
            return len(text.split())
        latin = len(self.CJK_CHARS.sub(" ", text).split())
        return latin + max(1, cjk // 2)

    def classify_query(self, text: str) -> Tuple[QueryComplexity, list]:
        """
        Clasificar la complejidad de una consulta
        
        Args:
            text: Texto de la consulta del usuario
            
        Returns:
            Tuple[QueryComplexity, list]: Complejidad y keywords encontradas
        """
        text_lower = text.lower()
        keywords_found = []
        
        # Detectar palabras clave simples
        simple_count = sum(1 for kw in self.SIMPLE_KEYWORDS if kw in text_lower)
        if simple_count > 0:
            keywords_found.extend([kw for kw in self.SIMPLE_KEYWORDS if kw in text_lower])
        
        # Detectar palabras clave técnicas
        technical_count = sum(1 for kw in self.TECHNICAL_KEYWORDS if kw in text_lower)
        if technical_count > 0:
            keywords_found.extend([kw for kw in self.TECHNICAL_KEYWORDS if kw in text_lower])
        
        # Detectar palabras clave místicas
        mystical_count = sum(1 for kw in self.MYSTICAL_KEYWORDS if kw in text_lower)
        if mystical_count > 0:
            keywords_found.extend([kw for kw in self.MYSTICAL_KEYWORDS if kw in text_lower])
        
        # Detectar patrones de código
        has_code = any(re.search(pattern, text) for pattern in self.CODE_PATTERNS)
        if has_code:
            keywords_found.append('[CODE_DETECTED]')
        
        # Lógica de clasificación
        # 1. Si tiene keywords místicas → MYSTICAL
        if mystical_count >= 1:
            return QueryComplexity.MYSTICAL, keywords_found
        
        # 2. Si tiene código o muchas keywords técnicas → COMPLEX
        if has_code or technical_count >= 2:
            return QueryComplexity.COMPLEX, keywords_found
        
        # 3. Si tiene algunas keywords técnicas → MODERATE
        if technical_count == 1:
            return QueryComplexity.MODERATE, keywords_found
        
        # 4. Si es saludo o consulta muy corta → SIMPLE
        if simple_count > 0 or self._word_count(text) <= 5:
            return QueryComplexity.SIMPLE, keywords_found
        
        # 5. Por defecto, si la consulta es larga pero sin keywords específicas → MODERATE
        if self._word_count(text) > 20:
            return QueryComplexity.MODERATE, keywords_found
        
        # 6. Fallback final → SIMPLE
        return QueryComplexity.SIMPLE, keywords_found
    
    def make_routing_decision(
        self,
        text: str,
        user_tier: str = "free",
        force_claude: bool = False
    ) -> RoutingDecision:
        """
        Tomar decisión de enrutamiento basada en la consulta
        
        Args:
            text: Texto de la consulta
            user_tier: Tier del usuario ("free" o "premium")
            force_claude: Forzar uso de Claude (para testing)
            
        Returns:
            RoutingDecision: Decisión completa de enrutamiento
        """
        # Clasificar consulta
        complexity, keywords = self.classify_query(text)
        
        # Lógica de decisión por complejidad
        if complexity == QueryComplexity.SIMPLE:
            # Consultas simples: Solo Gemini (rápido y gratis)
            return RoutingDecision(
                complexity=complexity,
                use_context=True,
                use_response=False,
                use_review=force_claude,
                tier="free",
                reasoning="Simple query - Gemini only for speed and cost efficiency",
                keywords_found=keywords
            )
        
        elif complexity == QueryComplexity.MODERATE:
            # Consultas moderadas: Gemini + GPT-4o
            return RoutingDecision(
                complexity=complexity,
                use_context=True,
                use_response=True,
                use_review=force_claude,
                tier=user_tier,
                reasoning="Moderate complexity - Gemini context + GPT-4o response",
                keywords_found=keywords
            )
        
        elif complexity == QueryComplexity.COMPLEX:
            # Consultas complejas con código: Gemini + GPT-4o (sin Claude)
            # GPT-4o es mejor para código que Claude
            return RoutingDecision(
                complexity=complexity,
                use_context=True,
                use_response=True,
                use_review=force_claude,
                tier="premium",  # Forzar premium para consultas complejas
                reasoning="Complex/code query - Gemini context + GPT-4o (better for code)",
                keywords_found=keywords
            )
        
        elif complexity == QueryComplexity.MYSTICAL:
            # Consultas místicas: Full tri-modelo (Gemini + GPT-4o + Claude)
            # Claude excels at philosophical and mystical content
            return RoutingDecision(
                complexity=complexity,
                use_context=True,
                use_response=True,
                use_review=True,
                tier="premium",  # Forzar premium para contenido místico
                reasoning="Mystical/Sefer Raziel query - Full tri-model for maximum depth",
                keywords_found=keywords
            )
        
        # Fallback por seguridad
        return RoutingDecision(
            complexity=QueryComplexity.MODERATE,
            use_context=True,
            use_response=True,
            use_review=force_claude,
            tier=user_tier,
            reasoning="Fallback decision - default to Gemini + GPT-4o",
            keywords_found=keywords
        )
    
    def handle_fallback(
        self,
        original_decision: RoutingDecision,
        failed_model: str,
        error: Exception
    ) -> RoutingDecision:
        """
        Manejar fallback automático cuando un modelo falla
        
        "When one path is blocked, the Foundation always has a backup plan."
        
        Args:
            original_decision: Decisión original de enrutamiento
            failed_model: Nombre del modelo que falló ("gemini", "gpt4o", "claude")
            error: Excepción que causó el fallo
            
        Returns:
            RoutingDecision: Nueva decisión con fallback
        """
        logger.warning(f"Model {failed_model} failed: {error}. Applying fallback...")
        
        # Registrar en historial
        self.fallback_history.append({
            "failed_model": failed_model,
            "error": str(error),
            "original_complexity": original_decision.complexity.value
        })
        
        # Crear nueva decisión con fallback
        new_decision = RoutingDecision(
            complexity=original_decision.complexity,
            use_context=original_decision.use_context,
            use_response=original_decision.use_response,
            use_review=original_decision.use_review,
            tier=original_decision.tier,
            reasoning=original_decision.reasoning,
            keywords_found=original_decision.keywords_found
        )
        
        # Aplicar fallback según el modelo que falló
        if failed_model == "claude":
            # Si Claude falla, simplemente deshabilitarlo
            new_decision.use_review = False
            new_decision.reasoning += " | Claude fallback: disabled due to error"
            logger.info("Fallback: Claude disabled, continuing with Gemini + GPT-4o")
        
        elif failed_model == "gemini":
            # Si Gemini falla, usar solo GPT-4o
            new_decision.use_context = False
            new_decision.use_response = True
            new_decision.tier = "premium"  # Forzar premium si usamos solo GPT-4o
            new_decision.reasoning += " | Gemini fallback: using GPT-4o only"
            logger.info("Fallback: Gemini failed, using GPT-4o as primary")
        
        elif failed_model == "gpt4o":
            # Si GPT-4o falla, intentar solo con Gemini
            new_decision.use_response = False
            new_decision.use_context = True
            new_decision.use_review = False
            new_decision.tier = "free"  # Gemini es gratis
            new_decision.reasoning += " | GPT-4o fallback: using Gemini only"
            logger.info("Fallback: GPT-4o failed, using Gemini as primary")
        
        return new_decision
    
    def get_fallback_stats(self) -> Dict:
        """
        Obtener estadísticas de fallbacks
        
        Returns:
            Dict: Estadísticas de fallbacks
        """
        if not self.fallback_history:
            return {"total_fallbacks": 0, "by_model": {}}
        
        stats = {"total_fallbacks": len(self.fallback_history), "by_model": {}}
        
        for entry in self.fallback_history:
            model = entry["failed_model"]
            stats["by_model"][model] = stats["by_model"].get(model, 0) + 1
        
        return stats
    
    def explain_decision(self, decision: RoutingDecision) -> str:
        """
        Explicar una decisión de enrutamiento en lenguaje humano
        
        Args:
            decision: Decisión a explicar
            
        Returns:
            str: Explicación legible
        """
        models_used = []
        if decision.use_context:
            models_used.append("Gemini")
        if decision.use_response:
            models_used.append("GPT-4o")
        if decision.use_review:
            models_used.append("Claude")
        
        models_str = " + ".join(models_used) if models_used else "None"
        
        explanation = f"""
╔════════════════════════════════════════════════════════════════════╗
║ ROUTING DECISION                                                   ║
╠════════════════════════════════════════════════════════════════════╣
║ Complexity:  {decision.complexity.value.upper():<50} ║
║ Models:      {models_str:<50} ║
║ Tier:        {decision.tier.upper():<50} ║
║ Keywords:    {len(decision.keywords_found)} found{' ' * 43}║
╠════════════════════════════════════════════════════════════════════╣
║ Reasoning:                                                         ║
║ {decision.reasoning[:64]:<66} ║
╚════════════════════════════════════════════════════════════════════╝
"""
        return explanation


# Instancia global del router
router = IntelligentRouter()


def route_query(
    text: str,
    user_tier: str = "free",
    force_claude: bool = False
) -> RoutingDecision:
    """
    Función de conveniencia para enrutar una consulta
    
    Args:
        text: Texto de la consulta
        user_tier: Tier del usuario
        force_claude: Forzar uso de Claude
        
    Returns:
        RoutingDecision: Decisión de enrutamiento
    """
    return router.make_routing_decision(text, user_tier, force_claude)


# "Thus the intelligent router stands ready, analyzing each query,
# dispatching it to the optimal combination of minds, always ready
# to adapt when the unexpected occurs."
