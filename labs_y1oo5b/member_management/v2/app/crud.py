def create_user(conn, name: str, phone: str, hashed_pw: str) -> int:
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO user (name, phone, password) VALUES (%s, %s, %s)",
            (name, phone, hashed_pw),
        )
        new_id = cur.lastrowid    # AUTO_INCREMENT로 받은 새 회원 id
    conn.commit()
    return new_id

def get_users(conn) -> list:
    with conn.cursor() as cur:
        cur.execute("SELECT id, name, phone, created_at FROM user ORDER BY id DESC")
        return cur.fetchall()

def get_user(conn, user_id: int):
    with conn.cursor() as cur:
        cur.execute("SELECT id, name, phone, created_at FROM user WHERE id = %s", (user_id,))
        return cur.fetchone()

def get_password_hash(conn, user_id: int):
    with conn.cursor() as cur:
        cur.execute("SELECT password FROM user WHERE id = %s", (user_id,))
        row = cur.fetchone()
        return row["password"] if row else None

def update_password(conn, user_id: int, hashed_pw: str) -> None:
    with conn.cursor() as cur:
        cur.execute("UPDATE user SET password = %s WHERE id = %s", (hashed_pw, user_id))
    conn.commit()

def delete_user(conn, user_id: int) -> None:
    with conn.cursor() as cur:
        cur.execute("DELETE FROM user WHERE id = %s", (user_id,))
    conn.commit()

# ---- [실습 과제 5] v2에 1·3·4번 추가 — SQL 함수 -------------------------
def update_name(conn, user_id: int, new_name: str) -> None:            # 과제 1
    with conn.cursor() as cur:
        cur.execute("UPDATE user SET name = %s WHERE id = %s", (new_name, user_id))
    conn.commit()

def get_user_by_phone(conn, phone: str):                               # 과제 3
    with conn.cursor() as cur:
        cur.execute("SELECT id, name, phone, created_at FROM user WHERE phone = %s", (phone,))
        return cur.fetchone()

def get_login_info(conn, phone: str):                                  # 과제 4
    with conn.cursor() as cur:
        cur.execute("SELECT id, password FROM user WHERE phone = %s", (phone,))
        return cur.fetchone()
