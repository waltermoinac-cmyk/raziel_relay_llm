"""
Logic Module - Raziel Relay LLM (LangGraph Integration)
═══════════════════════════════════════════════════════════════════════════════

"Logic is the beginning of wisdom, not the end." - Spock

In classic robot fiction, the positronic brain operates on
pure logic—yet it is logic tempered with the Three Laws, logic that serves
humanity. This module embodies that principle.

The Master Mandate: "All reasoning must be traceable, all decisions must be
explainable, and all logic must serve the greater good."

This is the cognitive core of Raziel Relay LLM, where LangGraph orchestrates the
dance between Gemini (keeper of ancient wisdom - Sefer Raziel), GPT-4o
(architect of eloquent responses), and optionally Claude (third voice of wisdom).
═══════════════════════════════════════════════════════════════════════════════
"""

from typing import Dict, List, Optional, Any, TypedDict
from datetime import datetime
import logging
import os
import re
import time
from functools import wraps
from dotenv import load_dotenv

# LangChain and LangGraph imports
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from langgraph.graph import StateGraph, END

# Free, OpenAI-compatible providers (Groq / OpenRouter / Gemini free tier / Ollama)
from adapters.free_llm import build_stage_model
from core.language import detect_language

# Load environment variables
load_dotenv()

# Configure logging with clarity
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [RAZIEL-LOGIC] %(levelname)s: %(message)s'
)
logger = logging.getLogger(__name__)


# Reasoning models spend part of this budget before writing the visible reply. The
# prompt, not this limit, keeps the note short.
REVIEW_MAX_TOKENS = 1024


def retry_with_exponential_backoff(
    max_retries: int = 3,
    initial_delay: float = 1.0,
    exponential_base: float = 2.0,
    timeout: float = 10.0
):
    """
    Retry decorator with exponential backoff
    
    "Persistence in the face of failure is the mark of robust systems."
    - Walter Moina
    
    The Master Mandate: "Resilience without waste. Try again, but know when to stop."
    
    Args:
        max_retries: Maximum number of retry attempts
        initial_delay: Initial delay in seconds before first retry
        exponential_base: Multiplier for exponential backoff
        timeout: Maximum time to wait for single attempt (seconds)
    
    Returns:
        Decorated function with retry logic
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            delay = initial_delay
            last_exception = None
            
            for attempt in range(max_retries):
                try:
                    # Attempt the function call
                    logger.info(f"Attempt {attempt + 1}/{max_retries} for {func.__name__}")
                    return func(*args, **kwargs)
                    
                except Exception as e:
                    last_exception = e
                    logger.warning(f"Attempt {attempt + 1} failed: {str(e)}")
                    
                    # Don't sleep on the last attempt
                    if attempt < max_retries - 1:
                        sleep_time = delay
                        logger.info(f"Retrying in {sleep_time:.1f} seconds...")
                        time.sleep(sleep_time)
                        delay *= exponential_base
                    else:
                        logger.error(f"All {max_retries} attempts failed for {func.__name__}")
            
            # If all retries failed, raise the last exception
            raise last_exception
        
        return wrapper
    return decorator


_APPROVAL_TOKENS = frozenset({
    "APPROVED",
    "APROVED",
    "APPROVE",
    "APROVE",
    "APROBADO",
    "APROVADO",
    "APPROUVÉ",
    "APPROUVE",
    "APPROVATO",
    "GENEHMIGT",
    "OK",
    "OKAY",
})


_APPROVAL_SUFFIXES = frozenset({"LOOKS GOOD", "NO ISSUES FOUND"})


def _model_name(response, fallback: str = "unknown") -> str:
    """Name of the model that actually answered (it may be a fallback)."""
    metadata = getattr(response, "response_metadata", None) or {}
    return metadata.get("model_name") or metadata.get("model") or fallback


def _configured_model(logic, stage_attr: str) -> str:
    stage = getattr(logic, stage_attr, None)
    return getattr(stage, "model", None) or "unknown"


def is_review_approval(text: str) -> bool:
    """Return True for approval-only replies, including common longer forms.

    Ignore complete leading reasoning blocks before matching. An explicit
    allowlist ensures replies with actual corrections are never discarded.
    """
    if not text:
        return False
    text = re.sub(
        r"^(?:\s*<think>.*?</think>)+", "", text, flags=re.DOTALL | re.IGNORECASE
    )
    cleaned = re.sub(r"[^\w\s]|_", " ", text).strip().upper()
    cleaned = " ".join(cleaned.split())
    token, _, suffix = cleaned.partition(" ")
    return token in _APPROVAL_TOKENS and (
        not suffix or suffix in _APPROVAL_SUFFIXES
    )


# Define the state for our LangGraph
class RazielState(TypedDict):
    """
    The State of Raziel's Positronic Mind
    
    "Every thought must have context, every decision must have history."
    Like the pathways in a positronic brain, this state tracks the flow
    of information through Raziel's consciousness.
    """
    messages: List[Any]
    user_input: str
    sefer_context: str
    final_response: str
    claude_enhancement: str
    timestamp: str
    mandate_check: str
    # Per-request router flags. They live in the state, not on the shared
    # RazielLogic instance, so concurrent requests cannot affect each other.
    skip_context: bool
    skip_response: bool
    skip_review: bool
    # "stage: model" for every stage that produced output in this request.
    models_used: List[str]


class RazielLogic:
    """
    The Cognitive Core of Raziel Relay LLM (LangGraph Edition)
    
    Like Hari Seldon's psychohistory, this class attempts to bring order
    to chaos, to find patterns in seemingly random data, and to make
    decisions that serve the greater good.
    
    "Three minds are better than two: Gemini for wisdom, GPT-4o for eloquence,
    and Claude for optional enhancement when available."
    """
    
    def __init__(
        self,
        enable_claude: bool = True,
        force_gemini: bool = True,
        force_gpt4o: bool = True
    ):
        """
        Initialize the Logic Engine with Multi-Model AI
        
        "Every mind, whether human or positronic, begins as a blank slate.
        What matters is what we write upon it."
        
        Args:
            enable_claude: Whether to attempt Claude integration (default: True)
            force_gemini: Force Gemini initialization even if not needed (default: True)
            force_gpt4o: Force GPT-4o initialization even if not needed (default: True)
        """
        self.initialization_time = datetime.now()
        self.enable_claude = enable_claude
        self.force_gemini = force_gemini
        self.force_gpt4o = force_gpt4o
        
        # All three stages now use free providers (see adapters/free_llm.py).
        # Attribute names are kept for compatibility with router/server.
        # Stage 1 - context extraction (formerly Gemini)
        self.context_stage = build_stage_model("CONTEXT", temperature=0.7)
        self.gemini = self.context_stage.llm

        # Stage 2 - response construction (formerly GPT-4o)
        self.response_stage = build_stage_model("RESPONSE", temperature=0.3)
        self.gpt4o = self.response_stage.llm

        # Stage 3 - optional review (formerly Claude)
        self.review_stage = None
        self.claude_available = False
        if self.enable_claude:
            self.review_stage = build_stage_model("REVIEW", temperature=0.5, max_tokens=REVIEW_MAX_TOKENS)
            self.claude_available = self.review_stage.available
            if not self.claude_available:
                logger.warning(f"Review stage unavailable: {self.review_stage.error} - System will work without it")
        else:
            logger.info("Review stage disabled by configuration")

        # Initialize the LangGraph workflow
        # "Like neural pathways in a positronic brain, the graph defines thought."
        self.workflow = self._build_workflow()
        # No checkpointer: each request is independent. A checkpointer with a
        # fixed thread id kept every request's state in memory forever.
        self.app = self.workflow.compile()
        
        logger.info("RazielLogic initialized. The Master Mandate is active.")
    
    def _build_workflow(self) -> StateGraph:
        """
        Build the LangGraph Workflow
        
        "In Foundation, the Seldon Plan had many branches. So too does
        Raziel's thought process."
        
        The Master Mandate: "Thought must flow like water through channels,
        purposeful and directed, yet adaptable to the terrain."
        
        Returns:
            StateGraph: The compiled workflow graph
        """
        # Create the graph
        # "Every positronic brain has a structure, every AI has a flow."
        workflow = StateGraph(RazielState)
        
        # Add nodes (the stations of thought)
        # "Each node is a moment of contemplation, a step in reasoning."
        workflow.add_node("extract_context", self._extract_sefer_context)
        workflow.add_node("construct_response", self._construct_response)
        workflow.add_node("enhance_with_claude", self._enhance_with_claude)
        workflow.add_node("verify_mandate", self._verify_mandate_compliance)
        
        # Define edges (the pathways of logic)
        # "From input flows understanding, from understanding flows response."
        workflow.set_entry_point("extract_context")
        workflow.add_edge("extract_context", "construct_response")
        workflow.add_edge("construct_response", "enhance_with_claude")
        workflow.add_edge("enhance_with_claude", "verify_mandate")
        workflow.add_edge("verify_mandate", END)
        
        flow_description = "Extract → Construct → Enhance (Claude) → Verify → Complete"
        logger.info(f"Workflow constructed: {flow_description}")
        return workflow
    
    @retry_with_exponential_backoff(max_retries=3, initial_delay=1.0)
    def _extract_sefer_context(self, state: RazielState) -> RazielState:
        """
        Extract Context from Sefer Raziel using Gemini
        
        "Before we speak, we must understand. Before we answer, we must know."
        
        Gemini serves as the keeper of mystical wisdom, understanding the
        deeper context of the Sefer Raziel HaMalakh.
        
        Args:
            state (RazielState): Current state of reasoning
            
        Returns:
            RazielState: Updated state with Sefer context
        """
        logger.info("Extracting Sefer Raziel context with Gemini...")
        
        if self.gemini is None or state.get("skip_context"):
            state["sefer_context"] = "Context stage skipped or unavailable"
            return state
        
        try:
            # Stage 1: analyze the query and gather the key technical context
            context_prompt = f"""You are a technical analyst. Analyze the user's question
before it is answered.

User question: "{state['user_input']}"

In at most 4 short bullet points, state:
- The domain or field of the question
- The key concepts, facts, principles or formulas needed to answer it correctly
- Any ambiguity, missing data or common misconception to watch for

Be factual and neutral. Do not answer the question itself. Do not invent data.
"""
            
            messages = [HumanMessage(content=context_prompt)]
            response = self.gemini.invoke(messages)
            state.setdefault("models_used", []).append(
                "context: " + _model_name(response, _configured_model(self, "context_stage")))
            
            state["sefer_context"] = response.content
            logger.info(f"Context extracted: {response.content[:100]}...")
            
        except Exception as e:
            logger.error(f"Context extraction failed: {str(e)}")
            state["sefer_context"] = "Context analysis unavailable."
        
        return state
    
    @retry_with_exponential_backoff(max_retries=3, initial_delay=1.0)
    def _construct_response(self, state: RazielState) -> RazielState:
        """
        Construct Final Response using GPT-4o
        
        "Having understood, we now speak. Having gathered wisdom, we now share."
        
        GPT-4o takes the context from Gemini and crafts an eloquent,
        thoughtful response that honors both the user's query and the
        ancient wisdom.
        
        Args:
            state (RazielState): Current state with Sefer context
            
        Returns:
            RazielState: Updated state with final response
        """
        logger.info("Constructing response with GPT-4o...")
        
        # If the router skipped this stage (simple query) or it is unavailable,
        # answer with the lighter context model instead.
        llm = self.gpt4o if (self.gpt4o is not None and not state.get("skip_response")) else self.gemini
        if llm is None:
            state["final_response"] = "No language model is available. Check the provider settings in .env."
            return state
        
        language = detect_language(state['user_input'])

        try:
            # Stage 2: build the final answer
            construction_prompt = f"""You are Raziel, a professional technical assistant.
Write your entire answer in {language}.

User question: "{state['user_input']}"

Preliminary analysis (written in English for internal use; may be incomplete;
use it only if it is correct):
{state['sefer_context']}

Write the answer following these rules:
1. Write the whole answer in {language}, even though the analysis above is in English.
2. Be accurate, clear and direct. Start with the answer, then the explanation.
3. Use technical terms correctly; include figures, units or steps when useful.
4. If something is uncertain or depends on missing data, say so explicitly. Never invent facts.
5. Match the length to the question: a short question gets a short answer.
6. Professional, neutral tone. No metaphors, mysticism or filler.
7. Write formulas in LaTeX: $...$ for inline math and $$...$$ on their own line for
   displayed equations. Define every symbol and give its unit.
"""
            
            messages = [HumanMessage(content=construction_prompt)]
            response = llm.invoke(messages)
            stage = "response_stage" if llm is self.gpt4o else "context_stage"
            state.setdefault("models_used", []).append(
                "response: " + _model_name(response, _configured_model(self, stage)))
            
            state["final_response"] = response.content
            logger.info(f"Response constructed: {response.content[:100]}...")
            
        except Exception as e:
            logger.error(f"Response construction failed: {str(e)}")
            state["final_response"] = "Sorry, the response could not be generated. Please try again."
        
        return state
    
    def _enhance_with_claude(self, state: RazielState) -> RazielState:
        """
        Enhance Response with Claude (Optional Third Voice)
        
        "Three perspectives illuminate truth better than two. When Claude is
        available, we seek its wisdom to enrich our understanding."
        
        This node is gracefully degraded - if Claude is unavailable, the
        response passes through unchanged.
        
        Args:
            state (RazielState): Current state with initial response
            
        Returns:
            RazielState: Updated state with Claude's enhancement (or unchanged)
        """
        # If Claude is not available, pass through unchanged
        if state.get("skip_review") or not self.claude_available or not self.review_stage:
            state["claude_enhancement"] = "Claude unavailable - using base response"
            logger.info("Claude enhancement skipped (unavailable)")
            return state
        
        logger.info("Enhancing response with Claude...")
        
        try:
            # Ask Claude to review and potentially enhance the response
            language = detect_language(state['user_input'])
            enhancement_prompt = f"""You are a technical reviewer. Check the answer below for
factual errors, wrong formulas, wrong units and important omissions.

User question: "{state['user_input']}"

Answer to review:
{state['final_response']}

Reply in ONE of these two ways:
1. If the answer is correct and complete, reply with exactly: APPROVED
2. Otherwise, reply with a brief correction or addition (1-2 sentences), written in
   {language}, starting with "Note:". Write any formula in LaTeX between $...$.

Do not repeat the answer. Do not comment on style."""

            response = self.review_stage.llm.invoke([HumanMessage(content=enhancement_prompt)])
            state.setdefault("models_used", []).append(
                "review: " + _model_name(response, _configured_model(self, "review_stage")))
            enhancement = (response.content or "").strip()
            state["claude_enhancement"] = enhancement

            # If the reviewer provided a real correction or addition, append it
            if enhancement and not is_review_approval(enhancement):
                state["final_response"] = f"{state['final_response']}\n\n{enhancement}"
                logger.info(f"Review enhanced response: {enhancement[:80]}...")
            elif not enhancement:
                logger.warning("Review stage returned an empty reply; the answer was not reviewed")
            else:
                logger.info("Reviewer approved response without changes")

        except Exception as e:
            state["claude_enhancement"] = f"Enhancement failed: {str(e)}"
            logger.warning(f"Review enhancement error: {str(e)}")
        
        return state
    
    def _verify_mandate_compliance(self, state: RazielState) -> RazielState:
        """
        Verify Compliance with the Master Mandate
        
        "The Three Laws checked every robotic action. The Master Mandate
        checks every response from Raziel."
        
        Args:
            state (RazielState): Current state with response
            
        Returns:
            RazielState: Updated state with mandate verification
        """
        logger.info("Verifying Master Mandate compliance...")
        
        # Simple compliance check
        # "Trust, but verify. Even our own outputs must be examined."
        if not state["final_response"] or len(state["final_response"].strip()) == 0:
            state["mandate_check"] = "FAILED: Empty response violates clarity principle"
        else:
            state["mandate_check"] = "COMPLIANT: Response meets Master Mandate standards"
        
        state["timestamp"] = datetime.now().isoformat()
        logger.info(f"Mandate check: {state['mandate_check']}")
        
        return state
    
    def process(
        self,
        user_input: str,
        skip_context: bool = False,
        skip_response: bool = False,
        skip_review: bool = False
    ) -> Dict[str, Any]:
        """
        Process User Input Through the Complete Workflow
        
        "From chaos, order. From question, answer. From human to AI and back."
        
        The Master Mandate: "Every interaction is an opportunity to serve,
        every response a chance to enlighten."
        
        Args:
            user_input (str): The user's message
            skip_context (bool): Skip the context stage (for router optimization)
            skip_response (bool): Skip the response stage (for router optimization)
            skip_review (bool): Skip the review stage (for router optimization)
            
        Returns:
            Dict[str, Any]: Complete response with all metadata
        """
        logger.info(f"Processing input: '{user_input[:50]}...'")
        logger.info(f"Router config: Gemini={not skip_context}, GPT4o={not skip_response}, Claude={not skip_review}")
        
        # Initialize state
        # "Every journey begins with a single state."
        initial_state: RazielState = {
            "messages": [],
            "user_input": user_input,
            "sefer_context": "",
            "final_response": "",
            "claude_enhancement": "",
            "timestamp": datetime.now().isoformat(),
            "mandate_check": "PENDING",
            "skip_context": skip_context,
            "skip_response": skip_response,
            "skip_review": skip_review,
            "models_used": [],
        }

        try:
            # Run through the workflow
            # "Like electricity through positronic pathways, thought flows through the graph."
            final_state = self.app.invoke(initial_state)
            
            return {
                "response": final_state["final_response"],
                "sefer_context": final_state["sefer_context"],
                "claude_enhancement": final_state["claude_enhancement"],
                "models_used": list(final_state.get("models_used") or []),
                "mandate_check": final_state["mandate_check"],
                "timestamp": final_state["timestamp"],
                "status": "success"
            }
            
        except Exception as e:
            logger.error(f"Processing failed: {str(e)}")
            return {
                "response": "I apologize, but I encountered an error in my reasoning. The Master Mandate requires honesty about limitations.",
                "sefer_context": "Error in processing",
                "claude_enhancement": "N/A",
                "mandate_check": "FAILED",
                "timestamp": datetime.now().isoformat(),
                "status": "error",
                "error": str(e)
            }

    def get_status(self) -> Dict[str, Any]:
        """
        Get System Status
        
        "Regular self-examination is the mark of a well-designed mind."
        
        Returns:
            Dict[str, Any]: Current system status
        """
        # Determine overall status
        core_operational = self.gemini is not None and self.gpt4o is not None

        stages = [self.context_stage, self.response_stage] + ([self.review_stage] if self.review_stage else [])

        status_dict = {
            "initialization_time": self.initialization_time.isoformat(),
            "uptime": str(datetime.now() - self.initialization_time),
            "gemini_active": self.gemini is not None,   # context stage
            "gpt4o_active": self.gpt4o is not None,     # response stage
            "claude_enabled": self.enable_claude,       # review stage
            "claude_available": self.claude_available,
            "workflow_ready": self.app is not None,
            "master_mandate": "Active and Enforced",
            "status": "operational" if core_operational else "degraded",
            "models": {
                s.stage.lower(): {"model": s.label, "available": s.available, "error": s.error}
                for s in stages
            },
        }

        return status_dict


# "Thus the logic engine stands ready, three minds working in harmony,
# Gemini for wisdom, GPT-4o for expression, Claude for enhancement,
# all in service of humanity, always following the Master Mandate."

