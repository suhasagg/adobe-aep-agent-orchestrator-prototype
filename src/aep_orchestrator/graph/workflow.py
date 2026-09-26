from langgraph.graph import StateGraph, START, END
from .state import OrchestratorState
from .nodes import nodes

def build_graph(llm,memory,registry,policy,checkpointer=None):
    retrieve,plan,authorize,execute,synthesize=nodes(llm,memory,registry,policy)
    g=StateGraph(OrchestratorState)
    for n,f in [('memory',retrieve),('plan',plan),('authorize',authorize),('execute',execute),('synthesize',synthesize)]: g.add_node(n,f)
    g.add_edge(START,'memory'); g.add_edge('memory','plan'); g.add_edge('plan','authorize')
    g.add_conditional_edges('authorize',lambda s:'approval' if s.get('approval_required') and not s.get('approved') else 'execute',{'approval':END,'execute':'execute'})
    g.add_edge('execute','synthesize'); g.add_edge('synthesize',END)
    return g.compile(checkpointer=checkpointer)
