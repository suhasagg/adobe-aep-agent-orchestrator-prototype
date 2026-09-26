from .audience import AudienceAgent
from .journey import JourneyAgent
from .insights import InsightsAgent
from .knowledge import KnowledgeAgent
AGENTS={a.name:a for a in [AudienceAgent(),JourneyAgent(),InsightsAgent(),KnowledgeAgent()]}
