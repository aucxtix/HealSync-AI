"""Minimal Sarvam AI chat completion test script."""

from pathlib import Path
import os
from sarvamai import SarvamAI


def _load_env_file(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def main() -> None:
    _load_env_file(Path(__file__).resolve().parent / ".env")
    api_key = os.environ.get("SARVAM_API_KEY", "").strip()
    if not api_key:
        raise SystemExit("SARVAM_API_KEY is missing in environment / .env")

    client = SarvamAI(api_subscription_key=api_key)
    response = client.chat.completions(
        model="sarvam-105b-conversations",
        messages=[
            {"role": "user", "content": "Say hello from HealSync AI in one short friendly sentence."}
        ],
    )
    print(response.choices[0].message.content)


if __name__ == "__main__":
    main()
