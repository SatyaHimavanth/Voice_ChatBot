from langchain.chat_models import init_chat_model
from langchain.agents import create_agent
from langgraph.checkpoint.memory import InMemorySaver
import logging
from typing import Optional, Any
from app.config import Config

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class LLMService:
    """LLM service using LangChain create_agent with InMemorySaver checkpointer."""

    def __init__(self):
        self.model = None
        self.agent = None
        self.checkpointer = None
        self._initialize()

    def _initialize(self) -> None:
        """Initialize the LLM and agent with checkpointer."""
        logger.info("Initializing Azure OpenAI LLM service with create_agent")

        try:
            # Initialize Azure OpenAI LLM using init_chat_model (as per llms.py)
            self.model = init_chat_model(
                model=Config.CHAT_MODEL,
                azure_deployment=Config.CHAT_DEPLOYMENT_NAME,
                temperature=0.7,
            )

            # Create InMemorySaver checkpointer for conversation state persistence
            self.checkpointer = InMemorySaver()

            # System prompt for the agent
            system_prompt = """You are a helpful AI assistant having a conversation via voice.
The user is speaking to you, so keep responses concise and natural for speech."""

            # Create agent with checkpointer for conversation memory
            self.agent = create_agent(
                model=self.model,
                tools=[],  # No tools needed for simple conversation
                system_prompt=system_prompt,
                checkpointer=self.checkpointer,
            )

            logger.info("LLM service initialized successfully with create_agent and InMemorySaver")

        except Exception as e:
            logger.error(f"Failed to initialize LLM service: {e}")
            raise

    def chat(self, message: str, thread_id: str = "default") -> str:
        """
        Process a message and get a response using the agent with checkpointer.

        Args:
            message: User input message
            thread_id: Thread/conversation ID for checkpointer

        Returns:
            Assistant response
        """
        if not message:
            return "I didn't catch that. Could you please repeat?"

        try:
            logger.info(f"Processing message: {message}")

            # Create config with thread_id for checkpointer
            config = {"configurable": {"thread_id": thread_id}}

            # Invoke the agent with the message
            result = self.agent.invoke(
                {"messages": [("user", message)]},
                config=config
            )

            # Extract the last assistant message
            response = ""
            if result.get("messages"):
                for msg in result["messages"]:
                    # Check for assistant/human message types
                    if hasattr(msg, "type") and msg.type == "ai":
                        response = msg.content
                    elif hasattr(msg, "type") and msg.type == " AIMessage":  # Alternative check
                        response = msg.content

            # Fallback: get the last message content
            if not response and result.get("messages"):
                last_msg = result["messages"][-1]
                response = last_msg.content if hasattr(last_msg, "content") else str(last_msg)

            logger.info(f"LLM response: {response}")
            return response

        except Exception as e:
            logger.error(f"LLM error: {e}")
            return "I'm sorry, I encountered an error processing your request."

    def clear_history(self, thread_id: str = "default") -> None:
        """
        Clear conversation history for a thread.

        Note: With InMemorySaver, we create a new checkpointer instance
        to effectively clear the memory.
        """
        try:
            # Create new checkpointer to clear memory
            self.checkpointer = InMemorySaver()
            # Recreate agent with new checkpointer
            system_prompt = """You are a helpful AI assistant having a conversation via voice.
The user is speaking to you, so keep responses concise and natural for speech."""

            self.agent = create_agent(
                model=self.model,
                tools=[],
                system_prompt=system_prompt,
                checkpointer=self.checkpointer,
            )
            logger.info(f"Conversation history cleared for thread: {thread_id}")
        except Exception as e:
            logger.error(f"Failed to clear history: {e}")


# Singleton instance
_llm_service: Optional[LLMService] = None


def get_llm_service() -> LLMService:
    """Get the singleton LLM service instance."""
    global _llm_service
    if _llm_service is None:
        _llm_service = LLMService()
    return _llm_service