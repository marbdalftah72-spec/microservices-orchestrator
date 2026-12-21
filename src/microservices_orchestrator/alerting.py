"""Alert rules evaluated against metric snapshots."""
from __future__ import annotations
import time
from .validation import require
class AlertManager:
    def __init__(self,events=None): self.rules=[]; self.active={}; self.events=events
    def add_rule(self,name,metric,threshold,operator=">",severity="warning",service=None):
        require(operator in (">",">=","<","<=","=="),f"bad operator {operator}")
        require(severity in ("info","warning","critical"),f"bad severity {severity}")
        rule={"name":name,"metric":metric,"threshold":float(threshold),"operator":operator,"severity":severity,"service":service}
        self.rules.append(rule); return rule
    def _fires(self,rule,value):
        t=rule["threshold"]; op=rule["operator"]
        return {">":value>t,">=":value>=t,"<":value<t,"<=":value<=t,"==":value==t}[op]
    def evaluate(self,values):
        """values: {metric: number}. Returns list of firing alerts."""
        firing=[]
        for rule in self.rules:
            if rule["metric"] not in values: continue
            value=values[rule["metric"]]
            if self._fires(rule,value):
                alert={"rule":rule["name"],"metric":rule["metric"],"value":value,"threshold":rule["threshold"],
                       "severity":rule["severity"],"service":rule["service"],"at":time.time(),"state":"firing"}
                firing.append(alert); self.active[rule["name"]]=alert
                if self.events: self.events.publish("alert.firing",alert)
            elif rule["name"] in self.active:
                del self.active[rule["name"]]
                if self.events: self.events.publish("alert.resolved",{"rule":rule["name"]})
        return firing
    def list_active(self): return list(self.active.values())
    def acknowledge(self,rule_name):
        if rule_name in self.active: self.active[rule_name]["state"]="acknowledged"; return True
        return False
