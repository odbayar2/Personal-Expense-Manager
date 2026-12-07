import sqlite3
from datetime import date

import bcrypt
import pandas as pd
import streamlit as st


# -------------------------------------------------
# 1. Page settings
# -------------------------------------------------
st.set_page_config(
    page_title="My Expense Manager",
    page_icon="💰",
    layout="wide"
)

DB_NAME = "expense.db"


# -------------------------------------------------
# 2. Database setup
# -------------------------------------------------
def get_connection():
    return sqlite3.connect(DB_NAME)


def setup_database():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            salt TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            type TEXT NOT NULL,
            category TEXT NOT NULL,
            amount INTEGER NOT NULL,
            memo TEXT,
            date TEXT NOT NULL
        )
    """)

    # Add user_id to an older transactions table, if it is missing.
    cursor.execute("PRAGMA table_info(transactions)")
    columns = [column[1] for column in cursor.fetchall()]

    if "user_id" not in columns:
        cursor.execute("""
            ALTER TABLE transactions
            ADD COLUMN user_id INTEGER
        """)

    conn.commit()
    conn.close()


setup_database()


# -------------------------------------------------
# 3. Account functions
# -------------------------------------------------
def register_user(username, email, password):
    username = username.strip()
    email = email.strip().lower()

    password_hash = bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt()
    ).decode("utf-8")

    conn = get_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            INSERT INTO users (username, email, password_hash, salt)
            VALUES (?, ?, ?, ?)
        """, (username, email, password_hash, ""))

        conn.commit()
        user_id = cursor.lastrowid
        return user_id
    except sqlite3.IntegrityError:
        return None
    finally:
        conn.close()


def login_user(username_or_email, password):
    value = username_or_email.strip()
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, username, password_hash
        FROM users
        WHERE username = ? COLLATE NOCASE
           OR email = ? COLLATE NOCASE
    """, (value, value))

    user = cursor.fetchone()
    conn.close()

    if user is None:
        return None

    try:
        password_is_correct = bcrypt.checkpw(
            password.encode("utf-8"),
            user[2].encode("utf-8")
        )
    except (ValueError, TypeError):
        password_is_correct = False

    if password_is_correct:
        return {"id": user[0], "username": user[1]}

    return None


# -------------------------------------------------
# 4. CSS design
# -------------------------------------------------
st.markdown("""
<style>
.stApp {
    background-color: #f5f7fb;
}
[data-testid="stSidebar"] {
    background-color: #ffffff;
}
.block-container {
    padding-top: 2rem;
}
.metric-card {
    background: white;
    padding: 22px;
    border-radius: 14px;
    border: 1px solid #e8ebf2;
}
</style>
""", unsafe_allow_html=True)


# -------------------------------------------------
# 5. Login and Sign Up
# -------------------------------------------------
if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

if "user_id" not in st.session_state:
    st.session_state.user_id = None

if "username" not in st.session_state:
    st.session_state.username = ""


if not st.session_state.logged_in:
    st.title("💰 Personal Expense Manager")
    st.write("Manage your income and expenses in one place.")

    login_tab, signup_tab = st.tabs(["Login", "Sign Up"])

    with login_tab:
        st.subheader("Welcome back")

        with st.form("login_form"):
            login_name = st.text_input("Username or Email")
            login_password = st.text_input("Password", type="password")
            login_button = st.form_submit_button(
                "Login",
                use_container_width=True
            )

        if login_button:
            if not login_name or not login_password:
                st.error("Please enter your username/email and password.")
            else:
                user = login_user(login_name, login_password)

                if user:
                    st.session_state.logged_in = True
                    st.session_state.user_id = user["id"]
                    st.session_state.username = user["username"]
                    st.rerun()
                else:
                    st.error("Incorrect username/email or password.")

    with signup_tab:
        st.subheader("Create a new account")

        with st.form("signup_form"):
            new_username = st.text_input("Choose a username")
            new_email = st.text_input("Email address")
            new_password = st.text_input(
                "Create password",
                type="password"
            )
            confirm_password = st.text_input(
                "Confirm password",
                type="password"
            )
            signup_button = st.form_submit_button(
                "Create Account",
                use_container_width=True
            )

        if signup_button:
            if not new_username.strip() or not new_email.strip() or not new_password:
                st.error("Please fill in all fields.")
            elif "@" not in new_email or "." not in new_email.split("@")[-1]:
                st.error("Please enter a valid email address.")
            elif len(new_password) < 8:
                st.error("Password must be at least 8 characters.")
            elif new_password != confirm_password:
                st.error("Passwords do not match.")
            else:
                new_user_id = register_user(
                    new_username,
                    new_email,
                    new_password
                )

                if new_user_id:
                    st.session_state.logged_in = True
                    st.session_state.user_id = new_user_id
                    st.session_state.username = new_username.strip()
                    st.success("Account created successfully!")
                    st.rerun()
                else:
                    st.error("That username or email is already registered.")

    st.stop()


# -------------------------------------------------
# 6. Load only this user's transactions
# -------------------------------------------------
current_user_id = st.session_state.user_id

conn = get_connection()
df = pd.read_sql_query(
    """
    SELECT id, type, category, amount, memo, date
    FROM transactions
    WHERE user_id = ?
    ORDER BY date DESC, id DESC
    """,
    conn,
    params=(current_user_id,)
)
conn.close()

if not df.empty:
    income = int(df.loc[df["type"] == "Income", "amount"].sum())
    expense = int(df.loc[df["type"] == "Expense", "amount"].sum())
else:
    income = 0
    expense = 0

balance = income - expense


# -------------------------------------------------
# 7. Sidebar
# -------------------------------------------------
st.sidebar.title("💰 Finance Manager")
st.sidebar.write(f"Hello, **{st.session_state.username}**!")

page = st.sidebar.radio(
    "MENU",
    ["Dashboard", "Transactions", "Search", "Add Income", "Add Expense"]
)

st.sidebar.markdown("---")
st.sidebar.caption("Personal Finance Management System")

if st.sidebar.button("Log out", use_container_width=True):
    st.session_state.logged_in = False
    st.session_state.user_id = None
    st.session_state.username = ""
    st.rerun()


# -------------------------------------------------
# 8. Dashboard
# -------------------------------------------------
if page == "Dashboard":
    st.title("Dashboard")
    st.caption("Welcome to your personal finance dashboard.")

    col1, col2, col3 = st.columns(3)

    with col1:
        st.markdown('<div class="metric-card">', unsafe_allow_html=True)
        st.metric("💵 Total Balance", f"₩{balance:,}")
        st.markdown("</div>", unsafe_allow_html=True)

    with col2:
        st.markdown('<div class="metric-card">', unsafe_allow_html=True)
        st.metric("📈 Total Income", f"₩{income:,}")
        st.markdown("</div>", unsafe_allow_html=True)

    with col3:
        st.markdown('<div class="metric-card">', unsafe_allow_html=True)
        st.metric("📉 Total Expenses", f"₩{expense:,}")
        st.markdown("</div>", unsafe_allow_html=True)

    st.markdown("## Income & Expense Overview")
    st.bar_chart({"Income": [income], "Expense": [expense]})

    st.markdown("## Recent Transactions")
    if not df.empty:
        st.dataframe(df.head(10), use_container_width=True)
    else:
        st.info("No transactions yet. Add your first income or expense!")


# -------------------------------------------------
# 9. Transactions: view, edit, delete
# -------------------------------------------------
elif page == "Transactions":
    st.title("Transaction History")

    if not df.empty:
        st.dataframe(df, use_container_width=True)

        st.markdown("---")
        st.subheader("Edit or Delete Transaction")

        transaction_id = st.selectbox(
            "Select Transaction ID",
            df["id"].tolist()
        )
        selected = df[df["id"] == transaction_id].iloc[0]

        with st.form("edit_form"):
            category = st.text_input(
                "Category",
                value=str(selected["category"])
            )
            amount = st.number_input(
                "Amount (KRW)",
                min_value=1,
                value=max(1, int(selected["amount"]))
            )
            memo = st.text_input(
                "Memo",
                value=str(selected["memo"] or "")
            )
            transaction_date = st.text_input(
                "Date (YYYY-MM-DD)",
                value=str(selected["date"])
            )
            update_button = st.form_submit_button("Update Transaction")

        if update_button:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("""
                UPDATE transactions
                SET category = ?, amount = ?, memo = ?, date = ?
                WHERE id = ? AND user_id = ?
            """, (
                category,
                int(amount),
                memo,
                transaction_date,
                int(transaction_id),
                current_user_id
            ))
            conn.commit()
            conn.close()

            st.success("Transaction updated!")
            st.rerun()

        if st.button("Delete Selected Transaction"):
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("""
                DELETE FROM transactions
                WHERE id = ? AND user_id = ?
            """, (int(transaction_id), current_user_id))
            conn.commit()
            conn.close()

            st.success("Transaction deleted!")
            st.rerun()
    else:
        st.info("No transactions available yet.")


# -------------------------------------------------
# 10. Search
# -------------------------------------------------
elif page == "Search":
    st.title("Search Transactions")

    keyword = st.text_input(
        "Search by category or memo",
        placeholder="Example: Food, Salary, Rent"
    )

    if keyword:
        search_df = df[
            df["category"].str.contains(keyword, case=False, na=False)
            | df["memo"].fillna("").str.contains(
                keyword,
                case=False,
                na=False
            )
        ]

        st.subheader("Search Results")
        st.dataframe(search_df, use_container_width=True)
        st.write("Total results:", len(search_df))
    else:
        st.info("Enter a keyword to search transactions.")


# -------------------------------------------------
# 11. Add Income
# -------------------------------------------------
elif page == "Add Income":
    st.title("Add New Income")
    st.write("Enter your income information below.")

    with st.form("income_form"):
        category = st.selectbox(
            "Income Category",
            ["Salary", "Part-time Job", "Allowance", "Other"]
        )
        amount = st.number_input(
            "Amount (KRW)",
            min_value=1,
            step=1000
        )
        memo = st.text_input("Memo")
        transaction_date = st.date_input("Date", value=date.today())

        submitted = st.form_submit_button("Save Income")

    if submitted:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO transactions
                (type, category, amount, memo, date, user_id)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            "Income",
            category,
            int(amount),
            memo,
            str(transaction_date),
            current_user_id
        ))
        conn.commit()
        conn.close()

        st.success("Income added successfully!")
        st.rerun()


# -------------------------------------------------
# 12. Add Expense
# -------------------------------------------------
elif page == "Add Expense":
    st.title("Add New Expense")
    st.write("Enter your expense information below.")

    with st.form("expense_form"):
        category = st.selectbox(
            "Expense Category",
            ["Food", "Transport", "Shopping", "Rent", "Study", "Other"]
        )
        amount = st.number_input(
            "Amount (KRW)",
            min_value=1,
            step=1000
        )
        memo = st.text_input("Memo")
        transaction_date = st.date_input("Date", value=date.today())

        submitted = st.form_submit_button("Save Expense")

    if submitted:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO transactions
                (type, category, amount, memo, date, user_id)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            "Expense",
            category,
            int(amount),
            memo,
            str(transaction_date),
            current_user_id
        ))
        conn.commit()
        conn.close()

        st.success("Expense added successfully!")
        st.rerun()
