import asyncio
import sys

sys.path.insert(0, "C:/Users/Me/Downloads/sefaStack/api")

from app.config import settings


async def main():
    if not settings.deepseek_api_key:
        print("NO_KEY")
        return
    import httpx
    url = settings.deepseek_base_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": settings.deepseek_model,
        "messages": [{"role": "user", "content": "Reply with exactly the word: pong"}],
        "max_tokens": 16,
        "stream": False,
    }
    headers = {
        "Authorization": "Bearer " + settings.deepseek_api_key,
        "Content-Type": "application/json",
    }
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            r = await client.post(url, json=payload, headers=headers)
        print("STATUS", r.status_code)
        if r.status_code == 200:
            data = r.json()
            print("MODEL", data.get("model"))
            print("REPLY", repr(data["choices"][0]["message"]["content"]))
        else:
            print("BODY", r.text[:600])
    except Exception as exc:
        print("ERROR", type(exc).__name__, str(exc)[:600])


asyncio.run(main())
