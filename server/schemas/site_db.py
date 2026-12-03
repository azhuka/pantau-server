"""Pydantic schemas for Sites, Web Server Vhost Config, and Database (HeidiSQL) APIs."""

from typing import Optional, Any
from pydantic import BaseModel, Field


class SiteCreateRequest(BaseModel):
    app_name: str = Field(..., min_length=1, max_length=128)
    site_url: str = Field(..., min_length=1, max_length=255)
    web_server: str = Field(default="nginx", max_length=48)
    root_path: str = Field(..., min_length=1, max_length=512)
    config_path: Optional[str] = Field(default=None, max_length=512)
    upstream_target: Optional[str] = Field(default=None, max_length=255)
    notes: Optional[str] = None


class SiteUpdateRequest(BaseModel):
    app_name: Optional[str] = Field(default=None, min_length=1, max_length=128)
    site_url: Optional[str] = Field(default=None, min_length=1, max_length=255)
    web_server: Optional[str] = Field(default=None, max_length=48)
    root_path: Optional[str] = Field(default=None, min_length=1, max_length=512)
    config_path: Optional[str] = Field(default=None, max_length=512)
    upstream_target: Optional[str] = Field(default=None, max_length=255)
    notes: Optional[str] = None


class VhostSaveRequest(BaseModel):
    config_path: str = Field(..., min_length=1, max_length=512)
    content: str = Field(...)
    web_server: str = Field(default="nginx", max_length=48)
    make_backup: bool = True


class WebServerTestRequest(BaseModel):
    web_server: str = Field(..., min_length=1, max_length=64)


class WebServerReloadRequest(BaseModel):
    web_server: str = Field(..., min_length=1, max_length=64)
    action: str = Field(default="reload", pattern="^(reload|restart)$")


class DbProfileCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    engine: str = Field(default="mysql", pattern="^(mysql)$")
    host: str = Field(default="127.0.0.1", min_length=1, max_length=128)
    port: int = Field(default=3306, ge=1, le=65535)
    socket_path: Optional[str] = Field(default=None, max_length=255)
    username: str = Field(default="root", min_length=1, max_length=100)
    password: Optional[str] = Field(default=None, max_length=255)
    default_database: Optional[str] = Field(default=None, max_length=128)


class DbProfileUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    host: Optional[str] = Field(default=None, min_length=1, max_length=128)
    port: Optional[int] = Field(default=None, ge=1, le=65535)
    socket_path: Optional[str] = Field(default=None, max_length=255)
    username: Optional[str] = Field(default=None, min_length=1, max_length=100)
    password: Optional[str] = Field(default=None, max_length=255)
    default_database: Optional[str] = Field(default=None, max_length=128)


class DbQueryRequest(BaseModel):
    profile_id: int
    database: Optional[str] = Field(default=None, max_length=128)
    sql: str = Field(..., min_length=1, max_length=200000)


class DbCreateDatabaseRequest(BaseModel):
    profile_id: int
    database: str = Field(..., min_length=1, max_length=64)
    charset: str = Field(default="utf8mb4", max_length=32)
    collation: str = Field(default="utf8mb4_unicode_ci", max_length=64)


class DbUserActionRequest(BaseModel):
    profile_id: int
    action: str = Field(..., pattern="^(create|grant|drop)$")
    db_user: str = Field(..., min_length=1, max_length=64)
    db_host: str = Field(default="localhost", min_length=1, max_length=64)
    password: Optional[str] = Field(default=None, max_length=128)
    database: Optional[str] = Field(default="*", max_length=64)
    privileges: str = Field(default="ALL PRIVILEGES", max_length=255)


class DbImportSqlRequest(BaseModel):
    profile_id: int
    database: str = Field(..., min_length=1, max_length=128)
    sql_content: str = Field(..., min_length=1, max_length=5_000_000)


class DbRowUpdateRequest(BaseModel):
    profile_id: int
    database: str = Field(..., min_length=1, max_length=128)
    table: str = Field(..., min_length=1, max_length=128)
    action: str = Field(..., pattern="^(insert|update|delete)$")
    values: dict[str, Any] = Field(default_factory=dict)
    where: dict[str, Any] = Field(default_factory=dict)
