import uuid
import httpx
from a2a.client import ClientConfig, ClientFactory
from a2a.types import (
    Message,
    AgentCard,
    TextPart,
    Role,
    Part
)
from dotenv import load_dotenv

load_dotenv()

class RemoteAgentConnections:
    """A class to hold the connections to the remote agent."""

    def __init__(self, agent_card: AgentCard, agent_url: str):
        # ... (keep existing init code) ...
        print(f"agent_card: {agent_card}")
        print(f"agent_url: {agent_url}")
        self._httpx_client = httpx.AsyncClient(timeout=30)
        factory = ClientFactory(ClientConfig(httpx_client=self._httpx_client))
        self.agent_client = factory.create(agent_card)
        self.card = agent_card
        self.conversation_name = None
        self.conversation = None
        self.pending_tasks = set()
    
    def get_card(self) -> AgentCard:
        return self.card

    async def send_message(self, message_payload: Message) -> Message | None:
        final_task = None
        
        async for response in self.agent_client.send_message(message_payload):
            task = None
            event = None

            # ROBUST HANDLING: Check if response is a tuple (runtime behavior) 
            # or a direct object (static type definition).
            if isinstance(response, tuple):
                task = response[0]
                event = response[1]
                final_task = task # Track the latest task state
            else:
                event = response
            
            # If the event is a direct Chat Message, return it
            if isinstance(event, Message):
                return event
        
        # FALLBACK: If no Chat Message was received, check the Task Artifacts.
        # This handles agents that return results via "artifacts" (like your scheduling agents)
        if final_task and final_task.artifacts:
            result_text = []
            for artifact in final_task.artifacts:
                if artifact.parts:
                    for part in artifact.parts:
                        # Ensure we are reading TextParts
                        if isinstance(part.root, TextPart):
                            result_text.append(part.root.text)
            
            # Construct a Message object from the artifact text
            if result_text:
                return Message(
                    message_id=str(uuid.uuid4()), # Generates the required ID
                    role=Role.agent,
                    parts=[Part(root=TextPart(text="\n".join(result_text)))],
                    context_id=message_payload.context_id,
                    task_id=final_task.id
                )

        return None