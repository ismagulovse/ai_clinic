"""Keep unit tests independent of any live database."""

import os
from pathlib import Path

if "DATABASE_URL" not in os.environ and not Path(".env").exists():
    os.environ["DATABASE_URL"] = (
        "mysql+pymysql://unit_example:unit_example@127.0.0.1:3306/unit_example"
    )
