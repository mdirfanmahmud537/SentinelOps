import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, field_validator


def iso(dt):
    if dt is None: return None
    if isinstance(dt, datetime):
        return dt.isoformat().replace("+00:00","Z")
    return dt
def _pw_bytes(v):
    # bcrypt truncates at 72 *bytes*; 72 multibyte chars would silently
    # collide with any password sharing the first 72 bytes.
    if len(v.encode()) > 72: raise ValueError("password must be at most 72 bytes")
    return v
class RegisterIn(BaseModel):
    email: EmailStr; password: str=Field(min_length=8, max_length=72); full_name: str=Field(min_length=1, max_length=255)
    _pw = field_validator("password")(_pw_bytes)
class LoginIn(BaseModel):
    email: EmailStr; password: str
class RefreshIn(BaseModel):
    refresh_token: str
class ForgotIn(BaseModel):
    email: EmailStr
class ResetIn(BaseModel):
    token: str; new_password: str=Field(min_length=8, max_length=72)
    _pw = field_validator("new_password")(_pw_bytes)
class VerifyIn(BaseModel):
    token: str
class ChangePwIn(BaseModel):
    current_password: str; new_password: str=Field(min_length=8, max_length=72)
    _pw = field_validator("new_password")(_pw_bytes)
class MePatch(BaseModel):
    full_name: str | None=Field(default=None, max_length=255); timezone: str | None=Field(default=None, max_length=64); language: str | None=Field(default=None, max_length=10)
class WorkspaceIn(BaseModel):
    name: str=Field(min_length=1, max_length=255)
class InviteIn(BaseModel):
    email: EmailStr; role: str="viewer"
class MemberRoleIn(BaseModel):
    role: str
class ServiceIn(BaseModel):
    name: str=Field(min_length=1, max_length=255); type: str="website"
    url: str | None=Field(default=None, max_length=2048); host: str | None=Field(default=None, max_length=255)
    port: int | None=Field(default=None, ge=1, le=65535)
    method: str | None="GET"; interval_seconds: int=Field(default=60, ge=30, le=3600)
    timeout_seconds: int=Field(default=10, ge=1, le=30)
    expected_status: int=Field(default=200, ge=100, le=599); headers: dict | None=None
    auth_header: str | None=Field(default=None, max_length=4096)
    allow_write_methods: bool=False
    expected_json_path: str | None=Field(default=None, max_length=512)
    expected_json_value: str | None=Field(default=None, max_length=512)
    check_ssl: bool=False; is_public: bool=False; allow_private: bool=False
class ServicePatch(BaseModel):
    name: str | None=Field(default=None, min_length=1, max_length=255)
    url: str | None=Field(default=None, max_length=2048); host: str | None=Field(default=None, max_length=255)
    port: int | None=Field(default=None, ge=1, le=65535)
    method: str | None=None; interval_seconds: int | None=Field(default=None, ge=30, le=3600)
    timeout_seconds: int | None=Field(default=None, ge=1, le=30)
    expected_status: int | None=Field(default=None, ge=100, le=599); headers: dict | None=None
    auth_header: str | None=Field(default=None, max_length=4096)
    allow_write_methods: bool | None=None
    expected_json_path: str | None=Field(default=None, max_length=512)
    expected_json_value: str | None=Field(default=None, max_length=512)
    check_ssl: bool | None=None; is_public: bool | None=None; allow_private: bool | None=None
class AlertRuleIn(BaseModel):
    name: str=Field(min_length=1, max_length=255); metric: str=Field(max_length=64)
    operator: str="gt"; threshold: float; duration_seconds: int=Field(default=0, ge=0, le=86400)
    severity: str="high"; service_id: uuid.UUID | None=None; enabled: bool=True
    cooldown_seconds: int=Field(default=3600, ge=0, le=604800)
class AlertRulePatch(BaseModel):
    name: str | None=Field(default=None, min_length=1, max_length=255)
    metric: str | None=Field(default=None, max_length=64); operator: str | None=None
    threshold: float | None=None; duration_seconds: int | None=Field(default=None, ge=0, le=86400)
    severity: str | None=None; service_id: uuid.UUID | None=None; enabled: bool | None=None
    cooldown_seconds: int | None=Field(default=None, ge=0, le=604800)
class ChannelIn(BaseModel):
    type: str; config: dict={}
class StatusPageIn(BaseModel):
    slug: str=Field(min_length=1, max_length=255); title: str=Field(min_length=1, max_length=255)
    service_ids: list[str]=Field(default=[], max_length=100)
class MaintenanceIn(BaseModel):
    title: str=Field(min_length=1, max_length=255); message: str=Field(default="", max_length=5000); starts_at: datetime; ends_at: datetime
class ApiKeyIn(BaseModel):
    name: str=Field(min_length=1, max_length=255); scopes: list[str]=Field(default=["read"], max_length=10)
class RecoveryIn(BaseModel):
    dry_run: bool=False; confirm: bool=False; service_id: uuid.UUID | None=None; agent_id: uuid.UUID | None=None
class ResolveIn(BaseModel):
    resolution_notes: str | None=Field(default=None, max_length=10000); root_cause: str | None=Field(default=None, max_length=10000)
class AssignIn(BaseModel):
    user_id: uuid.UUID
class CommentIn(BaseModel):
    body: str=Field(min_length=1, max_length=10000)
class SettingsIn(BaseModel):
    monitoring_defaults: dict | None=None; thresholds: dict | None=None; retention_days: int | None=Field(default=None, ge=1, le=3650); timezone: str | None=None; language: str | None=None; notification_prefs: dict | None=None
