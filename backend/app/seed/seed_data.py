"""Idempotent seed: one workspace, one demo user per role, one demo repository.

Safe to run on every container start (checks for existing rows first) so the
Compose entrypoint can call it unconditionally.
"""

import logging

from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.repository import Repository
from app.models.user import User, UserRole
from app.models.workspace import Workspace
from app.security import hash_password

logger = logging.getLogger(__name__)

DEMO_WORKSPACE_NAME = "ReleaseOps Demo"
DEMO_PASSWORD = "demo-password-123"
DEMO_REPO_EXTERNAL_ID = "demo-org/demo-service"

SEED_USERS = [
    ("developer@releasops.demo", UserRole.DEVELOPER),
    ("sre@releasops.demo", UserRole.DEVOPS_SRE),
    ("lead@releasops.demo", UserRole.ENG_LEAD),
    ("admin@releasops.demo", UserRole.ADMINISTRATOR),
]


def seed(db: Session) -> Workspace:
    workspace = db.query(Workspace).filter_by(name=DEMO_WORKSPACE_NAME).first()
    if workspace is None:
        workspace = Workspace(name=DEMO_WORKSPACE_NAME, settings={})
        db.add(workspace)
        db.flush()
        logger.info("Seeded workspace %s", workspace.id)

    for email, role in SEED_USERS:
        existing = db.query(User).filter_by(email=email).first()
        if existing is None:
            db.add(
                User(
                    workspace_id=workspace.id,
                    email=email,
                    hashed_password=hash_password(DEMO_PASSWORD),
                    role=role,
                )
            )
            logger.info("Seeded user %s (%s)", email, role.value)

    repo = (
        db.query(Repository)
        .filter_by(provider="github", external_repo_id=DEMO_REPO_EXTERNAL_ID)
        .first()
    )
    if repo is None:
        db.add(
            Repository(
                workspace_id=workspace.id,
                provider="github",
                external_repo_id=DEMO_REPO_EXTERNAL_ID,
                name=DEMO_REPO_EXTERNAL_ID,
                configuration={},
                enabled=True,
            )
        )
        logger.info("Seeded demo repository %s", DEMO_REPO_EXTERNAL_ID)

    db.commit()
    return workspace


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    db = SessionLocal()
    try:
        seed(db)
    finally:
        db.close()


if __name__ == "__main__":
    main()
