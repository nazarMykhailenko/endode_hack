"""Step 2: the agent cancels the gym membership on the mock site and returns a reference."""
import time

from dotenv import load_dotenv
from hai_agents import Client
from pydantic import BaseModel, Field

load_dotenv()

SITE = "https://justcancel-gym.vercel.app"


class CancelResult(BaseModel):
    cancelled: bool = Field(
        description="True if you reached the final 'Membership cancelled' confirmation page, "
        "False only if you could not complete the cancellation."
    )
    reference: str | None = Field(
        description="The cancellation reference exactly as shown on the final page, e.g. CXL-AB12CD. "
        "Null if no reference was shown."
    )
    summary: str = Field(description="One sentence on what happened.")


TASK = f"""Cancel my gym membership.

Go to {SITE} and log in with email demo@ironpulse.test and password gym1234.
The site uses dark patterns to make cancelling hard: the cancel option is hidden
behind small, low-contrast links, and it offers discounts and big "keep" buttons.
Do NOT accept any discount offer and do NOT click any "keep my membership" button.
Find the small link that actually ends the membership, answer the survey with any
reason, and confirm the cancellation. Stop once you see the final confirmation page
and report the cancellation reference number shown there."""

if __name__ == "__main__":
    client = Client()
    start = time.time()
    result = client.run_session(
        agent="h/web-surfer-pro",
        messages=TASK,
        answer_schema=CancelResult,
    )
    print("status:", result.status)
    print("answer:", result.answer)
    print(f"took {time.time() - start:.0f}s")
