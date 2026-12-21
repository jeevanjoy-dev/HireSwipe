
from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class RecruiterProfile(Base):
    """Represent the recruiter-specific profile of a HireSwipe user."""

    __tablename__ = "recruiter_profiles"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        index=True,
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        unique=True,
        nullable=False,
    )

    company_id: Mapped[int | None] = mapped_column(
        ForeignKey("companies.id"),
        nullable=True,
    )

    designation: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    # Cloudflare R2 profile photo storage key
    profile_photo: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
    )

    user = relationship(
        "User",
        back_populates="recruiter_profile",
    )

    company = relationship(
        "Company",
        back_populates="recruiters",
    )

    jobs = relationship(
        "Job",
        back_populates="recruiter",
    )

    reapproval_requests = relationship(
        "JobReapprovalRequest",
        back_populates="recruiter",
        cascade="all, delete-orphan",
    )
