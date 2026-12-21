"""Metrics, structured logs and traces (in-memory, exportable)."""
from __future__ import annotations
import time, collections, statistics
class Metrics:
    def __init__(self):
        self.counters=collections.Counter(); self.gauges={}; self.histograms=collections.defaultdict(list)
    def inc(self,name,amount=1,labels=None):
        self.counters[self._key(name,labels)]+=amount; return self.counters[self._key(name,labels)]
    def set_gauge(self,name,value,labels=None): self.gauges[self._key(name,labels)]=value; return value
    def observe(self,name,value,labels=None):
        self.histograms[self._key(name,labels)].append(float(value)); return value
    def _key(self,name,labels):
        if not labels: return name
        return name+"{"+",".join(f"{k}={v}" for k,v in sorted(labels.items()))+"}"
    def summary(self,name,labels=None):
        vals=self.histograms.get(self._key(name,labels),[])
        if not vals: return {"count":0}
        s=sorted(vals)
        def pct(p): return s[min(len(s)-1,int(p*len(s)))]
        return {"count":len(vals),"min":s[0],"max":s[-1],"mean":round(statistics.fmean(vals),4),
                "p50":pct(0.5),"p95":pct(0.95),"p99":pct(0.99)}
    def snapshot(self):
        return {"counters":dict(self.counters),"gauges":dict(self.gauges),
                "histograms":{k:self.summary(k) for k in self.histograms}}
    def prometheus_text(self):
        lines=[]
        for k,v in sorted(self.counters.items()): lines.append(f"{k.replace('{','_').replace('}','').replace('=','_').replace(',','_')} {v}")
        for k,v in sorted(self.gauges.items()): lines.append(f"{k} {v}")
        return "\n".join(lines)+"\n" if lines else ""
class LogStore:
    LEVELS=("debug","info","warning","error","critical")
    def __init__(self,limit=5000): self.entries=[]; self.limit=limit
    def log(self,level,message,service=None,**fields):
        if level not in self.LEVELS: level="info"
        e={"at":time.time(),"level":level,"message":str(message),"service":service,"fields":fields}
        self.entries.append(e); self.entries=self.entries[-self.limit:]; return e
    def query(self,level=None,service=None,contains=None,limit=100):
        out=self.entries
        if level: out=[e for e in out if e["level"]==level]
        if service: out=[e for e in out if e["service"]==service]
        if contains: out=[e for e in out if contains.lower() in e["message"].lower()]
        return out[-limit:]
    def error_rate(self,window=None):
        items=self.entries[-window:] if window else self.entries
        if not items: return 0.0
        return round(sum(1 for e in items if e["level"] in ("error","critical"))/len(items),4)
class Tracer:
    def __init__(self): self.spans=[]
    def span(self,trace_id,name,service,duration_ms,status="ok"):
        s={"trace_id":trace_id,"name":name,"service":service,"duration_ms":float(duration_ms),"status":status,"at":time.time()}
        self.spans.append(s); return s
    def trace(self,trace_id): return [s for s in self.spans if s["trace_id"]==trace_id]
    def slowest(self,limit=10): return sorted(self.spans,key=lambda s:-s["duration_ms"])[:limit]
    def service_latency(self,service):
        vals=[s["duration_ms"] for s in self.spans if s["service"]==service]
        return {"count":len(vals),"mean_ms":round(statistics.fmean(vals),3) if vals else 0.0,"max_ms":max(vals) if vals else 0.0}
class Observability:
    def __init__(self): self.metrics=Metrics(); self.logs=LogStore(); self.tracer=Tracer()
    def record_request(self,service,latency_ms,status=200):
        self.metrics.inc("http_requests_total",labels={"service":service,"status":str(status)})
        self.metrics.observe("http_latency_ms",latency_ms,labels={"service":service})
        if status>=500: self.logs.log("error",f"request failed status={status}",service=service)
    def dashboard(self):
        return {"metrics":self.metrics.snapshot(),"error_rate":self.logs.error_rate(),
                "slowest_spans":self.tracer.slowest(5),"recent_logs":self.logs.query(limit=10)}
