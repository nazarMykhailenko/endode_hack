# Just Cancel It

An agent that cancels your subscriptions for you, getting past the dark patterns.

Say "cancel my gym membership". The agent logs in, gets past the hidden links, retention offers, guilt-trip surveys and "Are you sure?" traps, cancels, and returns a reference number with a screenshot as proof.

Built solo at the **Computer Use Agents Hackathon, London** (H Company × Encode Club), 28 Nov 2026, using [H Company's Agents API](https://hub.hcompany.ai).

## How it works

- **Agent:** H Agents API (`h/web-surfer-pro`) drives a cloud browser.
- **Demo target:** a mock gym site full of deliberate dark patterns, deployed publicly so H's cloud browser can reach it.
- **Output:** a cancellation reference (`CXL-XXXXXX`) and screenshot proof.

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install hai-agents python-dotenv
echo "HAI_API_KEY=your_key_here" > .env   # never commit this
python hello.py
```

## Roadmap

- [ ] First agent call working (`hello.py`)
- [ ] Mock gym site with dark patterns, deployed publicly
- [ ] Agent cancels end to end from a script
- [ ] Minimal UI: request, live view or screenshot, reference
- [ ] Stretch: spoken confirmation (ElevenLabs)

> In a real product, user logins would be stored in H Vaults, never in plain text.
