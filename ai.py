import os
from pathlib import Path

import httpx
from dotenv import load_dotenv
from openai import OpenAI


BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"

load_dotenv(ENV_PATH, override=True)

api_key = os.getenv("API_KEY")
base_url = os.getenv("API_BASE_URL")

print("API Key 是否讀到：", bool(api_key))
print("Base URL：", base_url)


http_client = httpx.Client(
    verify=False
)

client = OpenAI(
    api_key=api_key,
    base_url=base_url,
    http_client=http_client
)


try:
    models = client.models.list()

    print("\n===== 可用模型 =====")

    for model in models.data:
        print(model.id)

except Exception as e:
    import traceback

    print("\n===== 發生錯誤 =====")
    print("錯誤類型：", type(e).__name__)
    print("錯誤內容：", repr(e))

    traceback.print_exc()