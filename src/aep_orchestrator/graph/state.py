from typing import Annotated, Any, TypedDict
from langgraph.graph.message import add_messages
class OrchestratorState(TypedDict, total=False):
    messages: Annotated[list, add_messages]
    tenant_id:str; sandbox:str; principal_id:str; request_id:str
    intent:str; plan:list[dict[str,Any]]; memory_context:list[str]
    selected_agents:list[str]; agent_results:dict[str,Any]
    risk:str; approval_required:bool; approved:bool; final_answer:str; errors:list[str]
