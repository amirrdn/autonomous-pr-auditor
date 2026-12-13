import sqlite3
from typing import Optional, Tuple


def get_user_by_email(db_path: str, email: str) -> Optional[Tuple[int, str, str]]:
    """
    Retrieve a user record by email using a parameterised query to prevent SQL injection.

    Returns a tuple (id, email, role) if a matching user exists, otherwise None.
    """
    query = "SELECT id, email, role FROM users WHERE email = ?"
    with sqlite3.connect(db_path) as conn:
        cursor = conn.execute(query, (email,))
        return cursor.fetchone()


def calculate_discount(price: float, discount_percent: float) -> float:
    """
    Calculate the discounted price.

    Raises:
        ValueError: If discount_percent is not between 0 and 100 inclusive.
    """
    if not 0 <= discount_percent <= 100:
        raise ValueError("discount_percent must be between 0 and 100")
    return price - (price * discount_percent / 100)
