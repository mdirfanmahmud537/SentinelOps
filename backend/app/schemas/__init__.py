import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


def iso(dt):
    if dt is None: return None
    if isinstance(dt, datetime):
        return dt.isoformat().replace("+00:00","Z")
    return dt
class RegisterIn(BaseModel):
    email: EmailStr; password: str=Field(min_length=8, max_length=72); full_name: str
class LoginIn(BaseModel):
    email: EmailStr; password: str
class RefreshIn(BaseModel):
    refresh_token: str
class ForgotIn(BaseModel):
    email: EmailStr
class ResetIn(BaseModel):
    token: str; new_password: str=Field(min_length=8, max_length=72)
class VerifyIn(BaseModel):
    token: str
class ChangePwIn(BaseModel):
    current_password: str; new_password: str=Field(min_length=8, max_length=72)
class MePatch(BaseModel):
    full_name: str | None=None; timezone: str | None=None; language: str | None=None
class WorkspaceIn(BaseModel):
    name: str
class InviteIn(BaseModel):
    email: EmailStr; role: str="viewer"
class MemberRoleIn(BaseModel):
    role: str
class ServiceIn(BaseModel):
    name: str; type: str="website"; url: str | None=None; host: str | None=None; port: int | None=None
    method: str | None="GET"; interval_seconds: int=Field(default=60, ge=30, le=3600); timeout_seconds: int=Field(default=10, le=30)
    expected_status: int=200; headers: dict | None=None; auth_header: str | None=None
    allow_write_methods: bool=False; expected_json_path: str | None=None; expected_json_value: str | None=None
    check_ssl: bool=False; is_public: bool=False; allow_private: bool=False
class ServicePatch(BaseModel):
    name: str | None=None; url: str | None=None; host: str | None=None; port: int | None=None
    method: str | None=None; interval_seconds: int | None=None; timeout_seconds: int | None=None
    expected_status: int | None=None; headers: dict | None=None; auth_header: str | None=None
    allow_write_methods: bool | None=None; expected_json_path: str | None=None; expected_json_value: str | None=None
    check_ssl: bool | None=None; is_public: bool | None=None; allow_private: bool | None=None
class AlertRuleIn(BaseModel):
    name: str; metric: str; operator: str="gt"; threshold: float; duration_seconds: int=0; severity: str="high"; service_id: uuid.UUID | None=None; enabled: bool=True; cooldown_seconds: int=3600
class ChannelIn(BaseModel):
    type: str; config: dict={}
class StatusPageIn(BaseModel):
    slug: str; title: str; service_ids: list[str]=[]
class MaintenanceIn(BaseModel):
    title: str; message: str=""; starts_at: datetime; ends_at: datetime
class ApiKeyIn(BaseModel):
    name: str; scopes: list[str]=["read"]
class RecoveryIn(BaseModel):
    dry_run: bool=False; confirm: bool=False; service_id: uuid.UUID | None=None; agent_id: uuid.UUID | None=None
class ResolveIn(BaseModel):
    resolution_notes: str | None=None; root_cause: str | None=None
class AssignIn(BaseModel):
    user_id: uuid.UUID
class CommentIn(BaseModel):
    body: str
class SettingsIn(BaseModel):
    monitoring_defaults: dict | None=None; thresholds: dict | None=None; retention_days: int | None=None; timezone: str | None=None; language: str | None=None; notification_prefs: dict | None=None
