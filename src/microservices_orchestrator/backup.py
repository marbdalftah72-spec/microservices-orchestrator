"""Backup and restore helpers built on snapshots."""
from __future__ import annotations
import hashlib, json, time
from .persistence import SnapshotStore
def checksum(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()
def create_backup(orch,path):
    data=orch.snapshot()
    bundle={"created_at":time.time(),"checksum":checksum(data),"data":data}
    SnapshotStore(path).save(bundle)
    return {"path":str(path),"checksum":bundle["checksum"],
            "services":len(data["services"]),"nodes":len(data["nodes"]),"instances":len(data["instances"])}
def verify_backup(path):
    bundle=SnapshotStore(path).load()
    if not bundle: return {"valid":False,"reason":"missing"}
    ok=checksum(bundle.get("data",{}))==bundle.get("checksum")
    return {"valid":ok,"created_at":bundle.get("created_at"),"checksum":bundle.get("checksum")}
def restore_backup(path):
    from .orchestrator import Orchestrator
    bundle=SnapshotStore(path).load()
    if not bundle or checksum(bundle.get("data",{}))!=bundle.get("checksum"):
        raise ValueError("backup checksum mismatch")
    return Orchestrator.from_snapshot(bundle["data"])
