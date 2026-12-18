from alembic import context
from sqlalchemy import engine_from_config, pool
from app.models import Base
config=context.config
target_metadata=Base.metadata
if context.is_offline_mode():
    context.configure(url=config.get_main_option('sqlalchemy.url'),target_metadata=target_metadata,literal_binds=True,dialect_opts={'paramstyle':'named'})
    with context.begin_transaction(): context.run_migrations()
else:
    import os
    section=dict(config.get_section(config.config_ini_section))
    if os.getenv('DATABASE_URL'):
        section['sqlalchemy.url']=os.environ['DATABASE_URL']
    engine=engine_from_config(section,prefix='sqlalchemy.',poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection,target_metadata=target_metadata)
        with context.begin_transaction(): context.run_migrations()
