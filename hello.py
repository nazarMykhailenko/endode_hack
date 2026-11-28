"""Step 1: prove the key, region and credits work with one tiny agent run."""
import time

from dotenv import load_dotenv
from hai_agents import Client

load_dotenv()  # reads HAI_API_KEY from .env into the environment

client = Client()  # EU region is the default, which matches our account

start = time.time()
result = client.run_session(
    agent="h/web-surfer-flash",  # cheap and fast, good for a smoke test
    messages="Go to https://example.com and tell me the main heading on the page.",
)

print("status:", result.status)
print("answer:", result.answer)
print(f"took {time.time() - start:.0f}s")
