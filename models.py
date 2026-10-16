import uuid
import enum
from sqlalchemy import Column, Enum, String, DateTime, Index, ForeignKey, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship, DeclarativeBase

class Base(DeclarativeBase):
    pass


class ProjectRoleEnum(str, enum.Enum):
    admin = "admin"
    manager = "manager"
    member = "member"

# enum for user roles
class UserRoleEnum(str, enum.Enum):
    admin = "admin"
    not_admin = "not_admin"

class InvitationStatusEnum(str, enum.Enum):
    pending = "pending"
    accepted = "accepted"
    expired = "expired"
    revoked = "revoked"

from datetime import datetime, timezone

class Tenant(Base):
    __tablename__ = 'tenants'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    subdomain = Column(String(63), unique=True, nullable=False)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow)

    users = relationship("User", back_populates="tenant", cascade="all, delete-orphan")
    projects = relationship("Project", back_populates="tenant", cascade="all, delete-orphan")


class User(Base):
    __tablename__ = 'users'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), nullable=False)
    hashed_password = Column(String(255), nullable=False)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False)
    tenant_role = Column(Enum(UserRoleEnum), nullable=False, default=UserRoleEnum.not_admin)
    tenant_name = Column(String(255), nullable=True)

    tenant = relationship("Tenant", back_populates="users")
    project_memberships = relationship("ProjectMember", back_populates="user", cascade="all, delete-orphan")
    assigned_tasks = relationship("Task", back_populates="assignee")

    __table_args__ = (
        UniqueConstraint("email", "tenant_id", name="uq_users_email_tenant"),
        Index("idx_users_email", "email"),
        Index("idx_users_tenant_id", "tenant_id"),
    )

class Project(Base):
    __tablename__ = 'projects'

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False)
    name = Column(String(255), nullable=False)

    tenant = relationship("Tenant", back_populates="projects")
    tasks = relationship("Task", back_populates="project", cascade="all, delete-orphan")
    members = relationship("ProjectMember", back_populates="project", cascade="all, delete-orphan")

    __table_args__ = (
        Index("idx_projects_tenant_id", "tenant_id"),
    )

class ProjectMember(Base):
    __tablename__ = "project_members"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id = Column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id = Column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    tenant_id = Column(UUID(as_uuid=True))
    role = Column(
        Enum(ProjectRoleEnum), nullable=False, default=ProjectRoleEnum.member
    )

    project = relationship("Project", back_populates="members")
    user = relationship("User", back_populates="project_memberships")

    __table_args__ = (
        UniqueConstraint("user_id", "project_id", name="uq_project_members_user_project"),
        Index("idx_project_members_user_project", "user_id", "project_id"),
    )

class Task(Base):
    __tablename__ = "tasks"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), nullable=False)
    project_id = Column(UUID(as_uuid=True), ForeignKey("projects.id"), nullable=False )
    title = Column(String(255), nullable=False)
    status = Column(String(50), nullable=False, default="pending")
    assignee_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)

    project = relationship("Project", back_populates="tasks")
    assignee = relationship("User", back_populates="assigned_tasks")

    __table_args__ = (
        Index("idx_tasks_tenant_id", "tenant_id", "project_id"),
        Index("idx_tasks_project_id","tenant_id", "project_id")
    )


class Invitation(Base):
    __tablename__ = "invitations"

    id = Column(UUID(as_uuid=True), primary_key = True, default=uuid.uuid4)
    tenant_id = Column(UUID(as_uuid=True), nullable=False)
    email = Column(String(255), nullable=False)
    tenant_role = Column(Enum(UserRoleEnum), nullable=False, default=UserRoleEnum.not_admin)

    invited_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False  )
    token_hash = Column(String(255), nullable=False)
    status = Column(Enum(InvitationStatusEnum), nullable=False, default=InvitationStatusEnum.pending)
    expires_at = Column(DateTime, nullable=False)
    accepted_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False)

    inviter = relationship("User", foreign_keys=[invited_by])

    __table_args__ = (
        UniqueConstraint("tenant_id", "email", name="uq_invitations_tenant_email"),
        Index("idx_invitations_tenant_id", "tenant_id"),
        Index("idx_invitations_email", "email"),
    )