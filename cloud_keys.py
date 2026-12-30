"""Run privately once per new database. Do not commit or share the generated output."""
from cryptography.fernet import Fernet
import secrets

if __name__ == "__main__":
    print(f'VAULT_KEY = "{Fernet.generate_key().decode()}"')
    print(f'ADMIN_CODE = "{secrets.token_urlsafe(32)}"')
