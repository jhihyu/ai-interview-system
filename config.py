import os
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = (
    Path(__file__)
    .resolve()
    .parent
)


load_dotenv(
    BASE_DIR / ".env",
    override=False,
)


def get_config(
    name,
    default=None,
):

    # Streamlit Cloud Secrets
    try:
        import streamlit as st

        if name in st.secrets:
            value = st.secrets[name]

            if value is not None:
                return str(value)

    except Exception:
        pass

    # 本機 .env
    value = os.getenv(name)

    if value is not None:
        return value

    return default