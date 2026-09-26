class SpecialistAgent:
    def __init__(self,name,llm,tools,prompt): self.name=name; self.llm=llm; self.tools=tools; self.prompt=prompt
    async def run(self,state):
        model=self.llm.bind_tools(self.tools) if self.tools else self.llm
        msg=f"{self.prompt}\nMemory:{state.get('memory_context',[])}\nRequest:{state['messages'][-1].content}"
        out=await model.ainvoke(msg); return {'agent':self.name,'output':out.content}
