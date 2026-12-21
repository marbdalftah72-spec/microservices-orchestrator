"""Horizontal autoscaling decisions."""
from __future__ import annotations
import math
from .validation import require
class Autoscaler:
    def __init__(self,min_replicas=1,max_replicas=50,target_cpu=0.7,target_memory=0.8,cooldown_s=60):
        require(0<=min_replicas<=max_replicas,"invalid replica bounds")
        require(0<target_cpu<=1 and 0<target_memory<=1,"targets must be in (0,1]")
        self.min_replicas=min_replicas; self.max_replicas=max_replicas
        self.target_cpu=target_cpu; self.target_memory=target_memory; self.cooldown_s=cooldown_s
        self._last_action={}
    def desired(self,current,cpu_util,memory_util=None):
        require(current>=0,"current replicas cannot be negative")
        ratios=[cpu_util/self.target_cpu]
        if memory_util is not None: ratios.append(memory_util/self.target_memory)
        raw=math.ceil(current*max(ratios)) if current else self.min_replicas
        # scale-to-zero only when explicitly allowed by min=0 and no load
        if current==0 and cpu_util==0 and self.min_replicas==0: raw=0
        return max(self.min_replicas,min(self.max_replicas,raw))
    def evaluate(self,service_key,current,cpu_util,memory_util=None,now=None,last_action_at=None):
        want=self.desired(current,cpu_util,memory_util)
        if want==current: return {"action":"none","from":current,"to":current,"reason":"within target"}
        if now is not None and last_action_at is not None and now-last_action_at<self.cooldown_s and want<current:
            return {"action":"cooldown","from":current,"to":current,"reason":"scale-down cooldown"}
        return {"action":"scale_up" if want>current else "scale_down","from":current,"to":want,
                "reason":f"cpu={cpu_util:.2f} target={self.target_cpu}"}
    def forecast(self,current,samples):
        """samples: list of cpu utils; returns peak-based recommendation."""
        if not samples: return current
        return self.desired(current,max(samples))
