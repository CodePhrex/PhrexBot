"""Bounded process-local conversation turns; never persisted or shared."""
from collections import deque

class Conversation:
    def __init__(self):
        self._turns=deque(maxlen=4)

    def clear(self):
        self._turns.clear()

    def remember(self,prompt,answer):
        if not isinstance(prompt,str) or not isinstance(answer,str) or not prompt.strip() or not answer.strip():
            return
        self._turns.append((prompt[:1000],answer[:1500]))

    def messages(self,prompt):
        # Retain whole recent turns within a conservative character budget.
        remaining=max(0,4000-len(prompt))
        selected=[]
        for question,answer in reversed(self._turns):
            cost=len(question)+len(answer)+64
            if cost>remaining:
                break
            selected.insert(0,(question,answer))
            remaining-=cost
        messages=[]
        for question,answer in selected:
            messages.extend(({"role":"user","content":question},{"role":"assistant","content":answer}))
        messages.append({"role":"user","content":prompt})
        return messages
