from database import get_db

try:

    connection = get_db()

    cursor = connection.cursor()

    cursor.execute("SELECT DATABASE()")

    result = cursor.fetchone()

    print("Database connected successfully!")

    print("Connected database:", result[0])

    cursor.close()

    connection.close()

except Exception as error:

    print("Connection failed:", error)