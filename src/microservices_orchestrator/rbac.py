"""Role-based access control for control-plane operations."""
from __future__ import annotations
from .errors import PermissionDenied
ROLES={
 "viewer":{"read"},
 "operator":{"read","deploy","scale","configure"},
 "admin":{"read","deploy","scale","configure","delete","admin"},
}
class AccessControl:
    def __init__(self): self.assignments={}  # principal -> set(roles)
    def assign(self,principal,role):
        if role not in ROLES: raise PermissionDenied(f"unknown role: {role}")
        self.assignments.setdefault(principal,set()).add(role); return sorted(self.assignments[principal])
    def revoke(self,principal,role):
        self.assignments.get(principal,set()).discard(role); return sorted(self.assignments.get(principal,[]))
    def permissions(self,principal):
        out=set()
        for role in self.assignments.get(principal,[]): out|=ROLES[role]
        return sorted(out)
    def can(self,principal,action): return action in self.permissions(principal)
    def require(self,principal,action):
        if not self.can(principal,action):
            raise PermissionDenied(f"{principal} lacks permission: {action}")
        return True
