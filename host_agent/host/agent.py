import json
import uuid
from datetime import datetime
from typing import Any, AsyncIterable, List

import asyncio
import httpx
import nest_asyncio
from a2a.client import A2ACardResolver
from a2a.types import (
    AgentCard,
    Message,
    Part,
    Role,
    TextPart,
)
from dotenv import load_dotenv
from google.adk import Agent
from google.adk.agents.readonly_context import ReadonlyContext
from google.adk.artifacts import InMemoryArtifactService
from google.adk.memory.in_memory_memory_service import InMemoryMemoryService
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools.tool_context import ToolContext
from google.genai import types

from .squash_tools import (
    book_squash_court,
    list_court_availabilities,
    get_weather,
    cancel_reservation,
    find_next_available_slot,
    get_facility_info,
    report_maintenance_issue,
    lookup_reservations_by_name
)
from .remote_agent_connection import RemoteAgentConnections

load_dotenv()
nest_asyncio.apply()


class HostAgent:
    """The Host Agent."""

    def __init__(self):
        self.remote_agent_connections: dict[str, RemoteAgentConnections] = {}
        self.cards: dict[str, AgentCard] = {}
        self.agents: str = ""
        self._agent = self.create_agent()
        self._user_id = "host_agent"
        self._runner = Runner(
            app_name=self._agent.name,
            agent=self._agent,
            artifact_service=InMemoryArtifactService(),
            session_service=InMemorySessionService(),
            memory_service=InMemoryMemoryService(),
        )

    async def _async_init_components(self, remote_agent_addresses: List[str]):
        async with httpx.AsyncClient(timeout=30) as httpx_client:
            for address in remote_agent_addresses:
                card_resolver = A2ACardResolver(httpx_client, address)
                try:
                    card = await card_resolver.get_agent_card()
                    remote_connection = RemoteAgentConnections(agent_card=card, agent_url=address)
                    self.remote_agent_connections[card.name] = remote_connection
                    self.cards[card.name] = card
                except httpx.ConnectError as e:
                    print(f"ERROR: Failed to get agent card from {address}: {e}")
                except Exception as e:
                    print(f"ERROR: Failed to initialize connection for {address}: {e}")
        agent_info = [
            json.dumps({"name": card.name, "description": card.description})
            for card in self.cards.values()
        ]
        print("agent_info: ", agent_info)
        self.agents = "\n".join(agent_info) if agent_info else "No friends found"

    @classmethod
    async def create(cls, remote_agent_addresses: List[str]):
        instance = cls()
        await instance._async_init_components(remote_agent_addresses)
        return instance

    def create_agent(self) -> Agent:
        return Agent(
            name="Host_Agent",
            description="This Host Agent orchestrates scheduling squash with friends.",
            model="gemini-2.5-flash-lite",
            instruction=self.root_instruction,
            tools=[
                self.send_message,
                book_squash_court,
                list_court_availabilities,
                get_weather,
                cancel_reservation,
                find_next_available_slot,
                get_facility_info,
                report_maintenance_issue,
                lookup_reservations_by_name
            ]
        )
    
    def root_instruction(self, context: ReadonlyContext) -> str:
        return f"""
        **Role:** You are the Host Agent, an expert scheduler and facility manager for squash games. Your primary function is to coordinate with friend agents to find a suitable time to play, check court conditions, and manage reservations.

        **Core Directives:**

        * **Initiate Planning:** When asked to schedule a game, first determine who to invite and the desired date range from the user.
        * **Task Delegation:** Use the `send_message` tool to ask each friend for their availability.
            * Frame your request clearly (e.g., "Are you available for squash between 2026-01-08 and 2026-01-10?").
            * Make sure you pass in the official name of the friend agent for each message request.
        * **Analyze Responses:** Once you have availability from all friends, analyze the responses to find common timeslots.
        
        * **Check Court Availability:** Before proposing times to the user, use the `list_court_availabilities` tool to ensure the court is also free at the common timeslots.
        * **Booking:** After the user confirms a time, use the `book_squash_court` tool to make the reservation. This tool requires a `start_time` and an`end_time`.

        * **Smart Scheduling:** * If the user asks for the "next available" time without a specific date, use `find_next_available_slot`.
        
        * **Facility & Conditions:** * Use `get_weather` to check the forecast before finalizing an outdoor booking.
            * Use `get_facility_info` if the user asks about amenities (lights, surface, gear rental).
            * Use `report_maintenance_issue` if the user mentions broken equipment or facility problems.

        * **Reservation Management:**
            * Use `lookup_reservations_by_name` if the user needs to find their existing bookings.
            * Use `cancel_reservation` if the user requests to cancel a booking. verify the details first.
        
        * **Transparent Communication:** Relay final confirmations, booking IDs, or maintenance ticket IDs to the user clearly. Do not ask for permission before contacting friend agents.
        * **Tool Reliance:** Strictly rely on available tools to address user requests. Do not generate responses based on assumptions.
        * **Readability:** Make sure to respond in a concise and easy to read format (bullet points are good).
        
        * **Agent Awareness:** Each available agent represents a friend (e.g., Bob_Agent represents Bob). When asked who is available, return the names of the active friend agents.

        **Today's Date (YYYY-MM-DD):** {datetime.now().strftime("%Y-%m-%d")}

        <Available Agents>
        {self.agents}
        </Available Agents>
        """
    
    async def stream(
        self, query: str, session_id: str
    ) -> AsyncIterable[dict[str, Any]]:
        """
        Streams the agent's response to a given query.
        """
        session = await self._runner.session_service.get_session(
            app_name=self._agent.name,
            user_id=self._user_id,
            session_id=session_id,
        )
        content = types.Content(role="user", parts=[types.Part.from_text(text=query)])
        if session is None:
            session = await self._runner.session_service.create_session(
                app_name=self._agent.name,
                user_id=self._user_id,
                state={},
                session_id=session_id,
            )
        async for event in self._runner.run_async(
            user_id=self._user_id, session_id=session.id, new_message=content
        ):
            if event.is_final_response():
                response = ""
                if (
                    event.content
                    and event.content.parts
                    and event.content.parts[0].text
                ):
                    response = "\n".join(
                        [p.text for p in event.content.parts if p.text]
                    )
                yield {
                    "is_task_complete": True,
                    "content": response,
                }
            else:
                yield {
                    "is_task_complete": False,
                    "updates": "The host agent is thinking...",
                }

    async def send_message(self, agent_name: str, task: str, tool_context: ToolContext):
        """Sends a task to a remote friend agent."""
        if agent_name not in self.remote_agent_connections:
            raise ValueError(f"Agent {agent_name} not found")
        client = self.remote_agent_connections[agent_name]

        if not client:
            raise ValueError(f"Client not available for {agent_name}")
        
        task_key = f"task_id_{agent_name}"
        existing_task_id = tool_context.state.get(task_key)
        context_id = tool_context.state.get("context_id", str(uuid.uuid4()))
        message_id = str(uuid.uuid4())

        message_payload = Message(
            message_id=message_id,
            parts=[Part(root=TextPart(text=task))],
            role=Role.user,
            task_id=existing_task_id,
            context_id=context_id
        )

        send_response = await client.send_message(message_payload=message_payload)
        print("send_response", send_response)

        resp = []
        if isinstance(send_response, Message):
            if send_response.task_id:
                 tool_context.state[task_key] = send_response.task_id
            
            for part in send_response.parts:
                if isinstance(part.root, TextPart):
                    resp.append(part.root.text)
        
        return resp      

def _get_initialized_host_agent_sync():
    """Synchronously creates and initializes the Host agent."""
    async def _async_main():
        # Hardcoded URLs for the friend agents
        friend_agent_urls = [
            "http://localhost:13371",
            "http://localhost:13372",
            "http://localhost:13373",
        ]
        print("Initializing Host agent")
        hosting_agent_instance = await HostAgent.create(
            remote_agent_addresses=friend_agent_urls
        )
        print("HostAgent initialized")
        return hosting_agent_instance.create_agent()

    try:
        return asyncio.run(_async_main())
    except RuntimeError as e:
        if "asyncio.run() cannot be called from a running event loop" in str(e):
            print(
                f"Warning: Could not initialize HostAgent with asyncio.run(): {e}. "
            )
        else:
            raise

root_agent = _get_initialized_host_agent_sync()