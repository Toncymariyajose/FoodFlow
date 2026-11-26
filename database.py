import mysql.connector
from config import Config


def get_db():

    try:

        connection = mysql.connector.connect(
            **Config.DB_CONFIG
        )

        return connection

    except mysql.connector.Error as error:

        print("Database connection error:", error)

        raise