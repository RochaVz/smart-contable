"""Prepara la base de datos antes de iniciar la API.

SQLite nueva: crea el esquema actual y marca Alembic en head, porque la
migracion inicial ya crea todas las tablas y las siguientes asumen MySQL.
Cualquier otro caso: aplica las migraciones normalmente.
"""
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

import app.models  # noqa: F401
from app.core.database import Base, engine


def main() -> None:
    config = Config("alembic.ini")
    is_new_sqlite = engine.dialect.name == "sqlite" and not inspect(engine).has_table(
        "alembic_version"
    )
    if is_new_sqlite:
        Base.metadata.create_all(bind=engine)
        command.stamp(config, "head")
    else:
        command.upgrade(config, "head")


if __name__ == "__main__":
    main()
