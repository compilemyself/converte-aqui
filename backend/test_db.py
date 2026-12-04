from sqlalchemy import create_engine, text
from app.core.config import settings

engine = create_engine(
    settings.database_url,
    connect_args={"connect_timeout": 10},
)

try:
    with engine.connect() as connection:
        result = connection.execute(text("SELECT 1"))
        print("Conexão estabelecida:", result.scalar())

except Exception as error:
    print("Falha na conexão:")
    print(repr(error))

finally:
    engine.dispose()