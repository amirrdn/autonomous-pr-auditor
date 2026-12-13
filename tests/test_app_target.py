import os
import sys
import sqlite3
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../samples")))
from app_target import get_user_by_email, calculate_discount


def test_sql_injection_protection(tmp_path):
    db = tmp_path / "test.db"
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE users (id INT, email TEXT, role TEXT)")
    conn.execute("INSERT INTO users VALUES (1, 'admin@mail.com', 'superadmin')")
    conn.commit()
    conn.close()

    result = get_user_by_email(str(db), "' OR '1'='1")
    assert result is None, "Query breached via SQL Injection!"


def test_calculate_discount_edge_cases():
    assert calculate_discount(100000, 20) == 80000
    with pytest.raises(ValueError):
        calculate_discount(100000, 150)
    with pytest.raises(ValueError):
        calculate_discount(100000, -10)