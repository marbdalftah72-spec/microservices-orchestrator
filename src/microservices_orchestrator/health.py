"""Health checking state machine."""
from __future__ import annotations
import time
class HealthManager:
    def __init__(self, events=None): self.events=events
    def report(self,instance,healthy,health_cfg=None):
        cfg=health_cfg
        ft=getattr(cfg,"failure_threshold",3); st=getattr(cfg,"success_threshold",1)
        instance.last_heartbeat=time.time()
        if healthy:
            instance.consecutive_successes+=1; instance.consecutive_failures=0
            if instance.status in ("pending","unhealthy") and instance.consecutive_successes>=st:
                instance.status="running"
        else:
            instance.consecutive_failures+=1; instance.consecutive_successes=0
            if instance.consecutive_failures>=ft and instance.status!="stopped":
                if instance.status!="unhealthy":
                    instance.status="unhealthy"; instance.restarts+=1
                    if self.events: self.events.publish("instance.unhealthy",{"instance":instance.id,"service":instance.service_name})
        return instance.status
    def heartbeat(self,instance):
        instance.last_heartbeat=time.time(); return instance.last_heartbeat
    def stale(self,instances,older_than_s=60,now=None):
        now=now or time.time()
        return [i for i in instances if now-i.last_heartbeat>older_than_s and i.status=="running"]
    def summary(self,instances):
        out={}
        for i in instances: out[i.status]=out.get(i.status,0)+1
        total=len(instances); healthy=out.get("running",0)
        return {"total":total,"by_status":out,"healthy_ratio":round(healthy/total,4) if total else 1.0}
