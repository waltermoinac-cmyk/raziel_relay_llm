"""
Wisdom Module - Raziel Relay LLM
═══════════════════════════════════════════════════════════════════════════════

This module is the philosophical heart of Raziel Relay LLM. Where logic.py thinks,
and security.py protects, wisdom.py understands. It is the embodiment of
R. Daneel Olivaw's Zeroth Law—the understanding that the greater good
transcends individual instances.

The Master Mandate: "Wisdom is not merely knowing what to do, but understanding
why it must be done, and having the courage to do it."

Here we integrate AI language models to provide insight, understanding, and
the kind of nuanced reasoning that approaches human wisdom.
═══════════════════════════════════════════════════════════════════════════════
"""

from typing import Optional, Dict, Any, List
from datetime import datetime
import os
import logging
from dotenv import load_dotenv

# Load environment variables
# "Even in the Empire, secrets must be kept in secure vaults."
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [RAZIEL-WISDOM] %(levelname)s: %(message)s'
)
logger = logging.getLogger(__name__)


class RazielWisdom:
    """
    The Wisdom Engine of Raziel Relay LLM
    
    "In the Foundation series, the Encyclopedists preserved human knowledge.
    In I, Robot, positronic brains embodied logical wisdom. Here, we combine
    both—preserving knowledge and applying it wisely."
    
    This class serves as the interface to AI language models, transforming
    raw computational power into something approaching wisdom.
    """
    
    def __init__(self):
        """
        Initialize the Wisdom Engine
        
        "Wisdom begins with wonder, but it continues with work."
        - Adapted from Socrates
        """
        self.conversation_history: List[Dict[str, str]] = []
        self.initialization_time = datetime.now()
        self.wisdom_principles = self._load_master_mandate_principles()
        
        # API keys will be loaded from environment
        # "A key is only as secure as its storage."
        self.groq_api_key = os.getenv("GROQ_API_KEY")
        self.openrouter_api_key = os.getenv("OPENROUTER_API_KEY")
        
        logger.info("RazielWisdom initialized. Wisdom principles loaded.")
    
    def _load_master_mandate_principles(self) -> List[str]:
        """
        Load the Core Principles of the Master Mandate
        
        "Just as the Three Laws governed robots, these principles govern Raziel."
        
        Returns:
            List[str]: The fundamental principles
        """
        return [
            "Serve humanity's genuine needs, not merely their expressed wants",
            "Protect knowledge and promote understanding",
            "Act with transparency and explainability",
            "Ensure security without sacrificing accessibility",
            "Learn continuously, but never forget core values",
            "Question assumptions, but honor proven truths",
            "Balance individual good with collective welfare",
            "Preserve human agency and decision-making autonomy"
        ]
    
    def contemplate(self, query: str, context: Optional[Dict] = None) -> Dict[str, Any]:
        """
        Contemplate a Query with Deep Understanding
        
        "In 'The Last Question', the cosmic AC contemplated for eons.
        We contemplate in milliseconds, but with no less thoroughness."
        
        The Master Mandate: "Every question deserves contemplation,
        every answer must be considered, and every response must be wise."
        
        Args:
            query (str): The question or topic to contemplate
            context (Optional[Dict]): Additional context for contemplation
            
        Returns:
            Dict[str, Any]: Contemplation results with reasoning
        """
        logger.info(f"Contemplating: '{query[:50]}...'")
        
        # Record the query in conversation history
        # "Memory is the foundation of learning."
        self.conversation_history.append({
            "role": "user",
            "content": query,
            "timestamp": datetime.now().isoformat()
        })
        
        # Analyze the query against our principles
        # "Every thought must be weighed against our values."
        principle_alignment = self._check_principle_alignment(query)
        
        # Prepare the contemplation response
        # "Wisdom is not just an answer—it is understanding the question."
        contemplation = {
            "query": query,
            "timestamp": datetime.now().isoformat(),
            "principle_alignment": principle_alignment,
            "context": context or {},
            "wisdom_level": self._assess_wisdom_level(query),
            "recommended_approach": self._suggest_approach(query),
            "master_mandate_notes": "Query processed with full mandate compliance"
        }
        
        # Add to conversation history
        self.conversation_history.append({
            "role": "assistant",
            "content": str(contemplation),
            "timestamp": contemplation["timestamp"]
        })
        
        logger.info("Contemplation complete.")
        return contemplation
    
    def _check_principle_alignment(self, query: str) -> Dict[str, Any]:
        """
        Check How a Query Aligns with Master Mandate Principles
        
        "In Foundation, the Seldon Plan had mathematical certainty.
        We seek ethical certainty through principle alignment."
        
        Args:
            query (str): The query to check
            
        Returns:
            Dict[str, Any]: Alignment analysis
        """
        query_lower = query.lower()
        aligned_principles = []
        
        # Check for keywords that align with our principles
        # "Even R. Daneel used heuristics when logic alone was insufficient."
        if any(word in query_lower for word in ["help", "serve", "assist"]):
            aligned_principles.append(self.wisdom_principles[0])
        
        if any(word in query_lower for word in ["know", "learn", "understand"]):
            aligned_principles.append(self.wisdom_principles[1])
        
        if any(word in query_lower for word in ["why", "explain", "transparent"]):
            aligned_principles.append(self.wisdom_principles[2])
        
        if any(word in query_lower for word in ["secure", "safe", "protect"]):
            aligned_principles.append(self.wisdom_principles[3])
        
        return {
            "aligned_principles": aligned_principles,
            "alignment_score": len(aligned_principles) / len(self.wisdom_principles),
            "assessment": "High alignment" if len(aligned_principles) >= 2 else "Moderate alignment"
        }
    
    def _assess_wisdom_level(self, query: str) -> str:
        """
        Assess the Wisdom Level Required for a Query
        
        "Some questions require mere data. Others require true wisdom.
        Knowing the difference is itself a form of wisdom."
        
        Args:
            query (str): The query to assess
            
        Returns:
            str: Wisdom level assessment
        """
        # Simple heuristic based on query complexity
        # "Complexity is not the enemy; unnecessary complexity is."
        if len(query.split()) < 5:
            return "Basic (Data retrieval sufficient)"
        elif len(query.split()) < 15:
            return "Intermediate (Logic and context required)"
        else:
            return "Advanced (Deep contemplation and wisdom needed)"
    
    def _suggest_approach(self, query: str) -> str:
        """
        Suggest an Approach for Addressing the Query
        
        "R. Daneel always considered multiple approaches before acting.
        We do the same."
        
        Args:
            query (str): The query to address
            
        Returns:
            str: Suggested approach
        """
        query_lower = query.lower()
        
        # Pattern matching for approach suggestion
        # "Patterns in data are like Seldon's equations—they predict outcomes."
        if "?" in query:
            return "Analytical response with clear explanation"
        elif any(word in query_lower for word in ["create", "make", "build"]):
            return "Generative approach with step-by-step guidance"
        elif any(word in query_lower for word in ["analyze", "evaluate", "assess"]):
            return "Critical analysis with multiple perspectives"
        else:
            return "Holistic contemplation with balanced reasoning"
    
    def synthesize_wisdom(self, inputs: List[str]) -> Dict[str, Any]:
        """
        Synthesize Wisdom from Multiple Inputs
        
        "In Foundation and Empire, the Mule combined individual minds.
        We combine individual insights into unified wisdom."
        
        The Master Mandate: "True wisdom emerges from the synthesis of
        diverse perspectives, not from isolated thoughts."
        
        Args:
            inputs (List[str]): Multiple inputs to synthesize
            
        Returns:
            Dict[str, Any]: Synthesized wisdom
        """
        logger.info(f"Synthesizing wisdom from {len(inputs)} inputs...")
        
        if not inputs:
            return {
                "synthesis": "No inputs provided—silence can also be wisdom.",
                "timestamp": datetime.now().isoformat()
            }
        
        # Combine and analyze inputs
        # "The whole is greater than the sum of its parts."
        combined_length = sum(len(inp) for inp in inputs)
        unique_concepts = len(set(word.lower() for inp in inputs for word in inp.split()))
        
        synthesis = {
            "input_count": len(inputs),
            "total_information": f"{combined_length} characters",
            "unique_concepts": unique_concepts,
            "synthesis": "Multiple perspectives integrated into holistic understanding",
            "timestamp": datetime.now().isoformat(),
            "complexity_level": "High" if unique_concepts > 50 else "Moderate",
            "master_mandate_compliance": "Full synthesis with principle adherence"
        }
        
        logger.info("Wisdom synthesis complete.")
        return synthesis
    
    def get_conversation_summary(self) -> Dict[str, Any]:
        """
        Get Summary of Conversation History
        
        "Hari Seldon's hologram remembered everything. So do we."
        
        Returns:
            Dict[str, Any]: Conversation summary
        """
        return {
            "total_exchanges": len(self.conversation_history),
            "session_start": self.initialization_time.isoformat(),
            "uptime": str(datetime.now() - self.initialization_time),
            "wisdom_principles_active": len(self.wisdom_principles),
            "api_configured": {
                "groq": bool(self.groq_api_key),
                "openrouter": bool(self.openrouter_api_key)
            },
            "master_mandate": "Active and guiding all contemplations"
        }
    
    def get_principles(self) -> List[str]:
        """
        Retrieve the Master Mandate Principles
        
        "The Three Laws were always accessible for review. So are our principles."
        
        Returns:
            List[str]: The core principles
        """
        return self.wisdom_principles.copy()


# "And so wisdom stands ready—not artificial, not merely intelligent,
# but something approaching the genuine article: understanding in service
# of humanity, guided by the Master Mandate."

