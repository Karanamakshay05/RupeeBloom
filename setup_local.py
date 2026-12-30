"""Create the private settings file once. Never commit it."""
import secrets
from pathlib import Path
from cryptography.fernet import Fernet

if __name__ == "__main__":
    path = Path(".streamlit/secrets.toml")
    path.parent.mkdir(exist_ok=True)
    if path.exists():
        print("Keeping your existing private settings.")
    else:
        with path.open("x") as file:
            path.chmod(0o600)
            file.write('# Private. Keep the same key for the life of the database.\n')
            file.write(f'VAULT_KEY = "{Fernet.generate_key().decode()}"\n')
            file.write(f'ADMIN_CODE = "{secrets.token_urlsafe(32)}"\n')
            file.write('DATABASE_URL = "local"\n')
        print("Created .streamlit/secrets.toml. Keep it private.")
