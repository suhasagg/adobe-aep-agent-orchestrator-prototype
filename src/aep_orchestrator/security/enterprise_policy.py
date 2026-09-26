class EnterprisePolicy:
    WRITE_WORDS={'create','update','delete','activate','publish','launch'}
    def evaluate(self,state):
        text=str(state['messages'][-1].content).lower(); write=any(x in text for x in self.WRITE_WORDS)
        return {'allowed':True,'approval_required':write,'reason':'mutation requires human approval' if write else 'read-only'}
