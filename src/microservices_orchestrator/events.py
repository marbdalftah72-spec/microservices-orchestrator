"""In-process event bus with history and wildcard subscribers."""
from __future__ import annotations
import time, collections
class EventBus:
    def __init__(self, history_limit=1000):
        self._subs=collections.defaultdict(list); self.history=[]; self.history_limit=history_limit
    def subscribe(self,topic,handler):
        self._subs[topic].append(handler); return handler
    def unsubscribe(self,topic,handler):
        if handler in self._subs.get(topic,[]): self._subs[topic].remove(handler); return True
        return False
    def publish(self,topic,payload=None):
        event={"topic":topic,"payload":payload or {},"at":time.time()}
        self.history.append(event); self.history=self.history[-self.history_limit:]
        delivered=0
        for key in (topic,"*"):
            for h in list(self._subs.get(key,[])):
                h(event); delivered+=1
        return delivered
    def recent(self,topic=None,limit=50):
        items=[e for e in self.history if topic is None or e["topic"]==topic]
        return items[-limit:]
    def clear(self): self.history.clear()
