# Kütahya Sofrası — Restaurant Management System

Visual Programming · Development report

The application aims to help restaurant staff manage tables, menu items, orders and payments for a restaurant serving traditional Kütahya dishes. Daily revenue will be calculated from completed payments.

## 1. Login screen

![Qt Designer preview of the login form with a blue floral tile panel and two input fields](screenshots/login-preview.webp)

*Figure 1. Login screen in Qt Designer. The turquoise outline marks the active username field.*

The panel on the left uses an AI-generated illustration inspired by Kütahya ceramics. On the right, staff enter a username and password. The password field masks the characters as the user types.

### Form behavior

The application loads [login.ui](../ui/login.ui) using PyQt5. The [LoginWindow class](../views/login.py) connects two signals to the same login method.

| User action | Signal | Result |
| --- | --- | --- |
| Click **Giriş Yap** | `btnLogin.clicked` | Check both fields |
| Press Enter in the password field | `txtPassword.returnPressed` | Run the same check |

If either field is empty or contains only spaces, a warning asks the user to fill in both fields. When both fields contain text, the current version displays a confirmation that the fields are complete. Checking the credentials against a stored user account is the next development step.

## 2. Database connection

The [Database class](../database/connection.py) uses PyMongo to connect to a local MongoDB server and selects `restaurant_db`. It provides access to users, tables, products, orders and payments.

The local connection test returned `{'ok': 1.0}` for the `ping` command. This confirms that the server responded.
