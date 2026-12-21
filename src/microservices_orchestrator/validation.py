"""Validation for every public input."""
from __future__ import annotations
import re
from .errors import ValidationError
NAME_RE=re.compile(r"^[a-z][a-z0-9-]{0,62}$")
VERSION_RE=re.compile(r"^\d+\.\d+\.\d+([-.][A-Za-z0-9.]+)?$")
def require(cond,msg):
    if not cond: raise ValidationError(msg)
def validate_name(name,field="name"):
    require(isinstance(name,str) and bool(NAME_RE.match(name)), f"invalid {field}: {name!r} (lowercase letters, digits, hyphens)")
    return name
def validate_version(v):
    require(isinstance(v,str) and bool(VERSION_RE.match(v)), f"invalid version: {v!r}")
    return v
def validate_port(p):
    require(isinstance(p,int) and 1<=p<=65535, f"invalid port: {p!r}"); return p
def validate_replicas(n,maximum=1000):
    require(isinstance(n,int) and 0<=n<=maximum, f"replicas must be 0..{maximum}"); return n
def validate_image(image):
    require(isinstance(image,str) and 1<=len(image)<=255 and " " not in image, "invalid image reference"); return image
def validate_labels(labels):
    require(isinstance(labels,dict), "labels must be an object")
    for k,v in labels.items():
        require(isinstance(k,str) and k and isinstance(v,(str,int,float,bool)), f"invalid label {k!r}")
    return {str(k):str(v) for k,v in labels.items()}
def validate_resources(cpu,memory,disk):
    require(isinstance(cpu,int) and 10<=cpu<=64000,"cpu_millicores must be 10..64000")
    require(isinstance(memory,int) and 16<=memory<=1048576,"memory_mb out of range")
    require(isinstance(disk,int) and 16<=disk<=10485760,"disk_mb out of range")
    return True
def validate_service_payload(d):
    require(isinstance(d,dict),"service payload must be an object")
    for f in ("name","image"): require(f in d,f"missing field: {f}")
    validate_name(d["name"]); validate_image(d["image"])
    if "version" in d: validate_version(d["version"])
    if "port" in d: validate_port(d["port"])
    if "replicas" in d: validate_replicas(d["replicas"])
    if "namespace" in d: validate_name(d["namespace"],"namespace")
    if "labels" in d: validate_labels(d["labels"])
    r=d.get("resources") or {}
    if r: validate_resources(int(r.get("cpu_millicores",250)),int(r.get("memory_mb",256)),int(r.get("disk_mb",512)))
    deps=d.get("dependencies") or []
    require(isinstance(deps,list),"dependencies must be a list")
    for dep in deps: validate_name(dep,"dependency")
    require(d["name"] not in deps,"a service cannot depend on itself")
    return True
def validate_node_payload(d):
    require(isinstance(d,dict) and "name" in d,"node payload needs a name")
    validate_name(d["name"],"node name")
    for f in ("cpu_millicores","memory_mb","disk_mb"):
        if f in d: require(isinstance(d[f],int) and d[f]>0,f"{f} must be a positive integer")
    return True
def validate_percentage(p,field="percentage"):
    require(isinstance(p,(int,float)) and 0<=p<=100,f"{field} must be 0..100"); return float(p)
