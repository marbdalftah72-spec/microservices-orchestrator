"""Load balancing strategies."""
from __future__ import annotations
import hashlib, itertools, random
from .errors import NotFoundError
class LoadBalancer:
    def __init__(self,strategy="round_robin",seed=42):
        self.strategy=strategy; self._counters={}; self._rng=random.Random(seed)
    def _healthy(self,instances): return [i for i in instances if i.status=="running"]
    def pick(self,service_key,instances,client_key=None):
        pool=self._healthy(instances)
        if not pool: raise NotFoundError(f"no healthy instances for {service_key}")
        if self.strategy=="least_connections":
            return min(pool,key=lambda i:(i.connections,i.id))
        if self.strategy=="weighted":
            bag=[]
            for i in pool: bag.extend([i]*max(1,i.weight))
            idx=self._counters.get(service_key,0); self._counters[service_key]=idx+1
            return bag[idx%len(bag)]
        if self.strategy=="consistent_hash":
            key=str(client_key or service_key)
            h=int(hashlib.sha256(key.encode()).hexdigest()[:12],16)
            return pool[h%len(pool)]
        if self.strategy=="random":
            return self._rng.choice(pool)
        # round robin default
        idx=self._counters.get(service_key,0); self._counters[service_key]=idx+1
        return pool[idx%len(pool)]
    def acquire(self,service_key,instances,client_key=None):
        inst=self.pick(service_key,instances,client_key); inst.connections+=1; return inst
    def release(self,instance):
        instance.connections=max(0,instance.connections-1); return instance.connections
    def distribution(self,service_key,instances,requests=100):
        counts={}
        for n in range(requests):
            inst=self.pick(service_key,instances,client_key=f"client-{n}")
            counts[inst.id]=counts.get(inst.id,0)+1
        return counts
