# dashboard/auth.py
import json
import os

USERS_FILE = "dashboard/users.json"

# Default users (loaded on first run)
DEFAULT_USERS = {
    "admin": {
        "name":     "Admin User",
        "password": "admin123",
        "role":     "admin"
    },
    "analyst": {
        "name":     "Data Analyst",
        "password": "analyst123",
        "role":     "analyst"
    },
    "viewer": {
        "name":     "Viewer",
        "password": "viewer123",
        "role":     "viewer"
    }
}

def load_users():
    """Load users from JSON file. Create file if not exists."""
    if not os.path.exists(USERS_FILE):
        save_users(DEFAULT_USERS)
        return DEFAULT_USERS
    with open(USERS_FILE, "r") as f:
        return json.load(f)

def save_users(users):
    """Save users to JSON file."""
    os.makedirs("dashboard", exist_ok=True)
    with open(USERS_FILE, "w") as f:
        json.dump(users, f, indent=4)

def check_login(username, password):
    users = load_users()
    if username in users:
        if users[username]["password"] == password:
            return True, users[username]
    return False, None

def register_user(username, name, password, role="viewer"):
    """
    Register a new user.
    Returns (success, message)
    """
    users = load_users()

    # Validations
    if not username or not name or not password:
        return False, "All fields are required"

    if len(username) < 3:
        return False, "Username must be at least 3 characters"

    if len(password) < 6:
        return False, "Password must be at least 6 characters"

    if username in users:
        return False, "Username already exists. Please choose another."

    if " " in username:
        return False, "Username cannot contain spaces"

    # Save new user
    users[username] = {
        "name":     name,
        "password": password,
        "role":     role
    }
    save_users(users)
    return True, f"Account created successfully! You can now log in."

def delete_user(username):
    users = load_users()
    if username == "admin":
        return False, "Cannot delete the admin account"
    if username not in users:
        return False, "User not found"
    del users[username]
    save_users(users)
    return True, f"User '{username}' deleted"

def change_password(username, old_password, new_password):
    users = load_users()
    if username not in users:
        return False, "User not found"
    if users[username]["password"] != old_password:
        return False, "Current password is incorrect"
    if len(new_password) < 6:
        return False, "New password must be at least 6 characters"
    users[username]["password"] = new_password
    save_users(users)
    return True, "Password changed successfully"

# Keep USERS for compatibility
USERS = load_users()