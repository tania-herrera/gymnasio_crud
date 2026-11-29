__version__ = "0.1.0"

import os

if os.getenv("DB_HOST"):
    import pymysql

    pymysql.install_as_MySQLdb()
