from pydantic import BaseModel, EmailStr, Field
from typing import Optional, Any
from datetime import datetime
import uuid
def iso(dt):
    if dt is None: return None
    if isinstance(dt, datetime):
        return dt.isoformat().replace("+00:00","Z")
    return dt
class RegisterIn(BaseModel):
    email: EmailStr; password: str=Field(min_length=8); full_name: str
class LoginIn(BaseModel):
    email: EmailStr; password: str
class RefreshIn(BaseModel):
    refresh_token: str
class ForgotIn(BaseModel):
    email: EmailStr
class ResetIn(BaseModel):
    token: str; new_password: str=Field(min_length=8)
class VerifyIn(BaseModel):
    token: str
class ChangePwIn(BaseModel):
    current_password: str; new_password: str=Field(min_length=8)
class MePatch(BaseModel):
    full_name: Optional[str]=None; timezone: Optional[str]=None; language: Optional[str]=None
class WorkspaceIn(BaseModel):
    name: str
class InviteIn(BaseModel):
    email: EmailStr; role: str="viewer"
class MemberRoleIn(BaseModel):
    role: str
class ServiceIn(BaseModel):
    name: str; type: str="website"; url: Optional[str]=None; host: Optional[str]=None; port: Optional[int]=None
    method: Optional[str]="GET"; interval_seconds: int=Field(default=60, ge=30, le=3600); timeout_seconds: int=Field(default=10, le=30)
    expected_status: int=200; headers: Optional[dict]=None; auth_header: Optional[str]=None
    allow_write_methods: bool=False; expected_json_path: Optional[str]=None; expected_json_value: Optional[str]=None
    check_ssl: bool=False; is_public: bool=False; allow_private: bool=False
class ServicePatch(BaseModel):
    name: Optional[str]=None; url: Optional[str]=None; host: Optional[str]=None; port: Optional[int]=None
    method: Optional[str]=None; interval_seconds: Optional[int]=None; timeout_seconds: Optional[int]=None
    expected_status: Optional[int]=None; headers: Optional[dict]=None; auth_header: Optional[str]=None
    allow_write_methods: Optional[bool]=None; expected_json_path: Optional[str]=None; expected_json_value: Optional[str]=None
    check_ssl: Optional[bool]=None; is_public: Optional[bool]=None; allow_private: Optional[bool]=None
class AlertRuleIn(BaseModel):
    name: str; metric: str; operator: str="gt"; threshold: float; duration_seconds: int=0; severity: str="high"; service_id: Optional[uuid.UUID]=None; enabled: bool=True; cooldown_seconds: int=3600
class ChannelIn(BaseModel):
    type: str; config: dict={}
class StatusPageIn(BaseModel):
    slug: str; title: str; service_ids: list[str]=[]
class MaintenanceIn(BaseModel):
    title: str; message: str=""; starts_at: datetime; ends_at: datetime
class ApiKeyIn(BaseModel):
    name: str; scopes: list[str]=["read"]
class RecoveryIn(BaseModel):
    dry_run: bool=False; confirm: bool=False; service_id: Optional[uuid.UUID]=None; agent_id: Optional[uuid.UUID]=None
class ResolveIn(BaseModel):
    resolution_notes: Optional[str]=None; root_cause: Optional[str]=None
class AssignIn(BaseModel):
    user_id: uuid.UUID
class CommentIn(BaseModel):
    body: str
class SettingsIn(BaseModel):
    monitoring_defaults: Optional[dict]=None; thresholds: Optional[dict]=None; retention_days: Optional[int]=None; timezone: Optional[str]=None; language: Optional[str]=None; notification_prefs: Optional[dict]=None
