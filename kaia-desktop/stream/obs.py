"""A small OBS websocket (v5) client, to drive OBS from a script.

    ~/github/Kaiacord/venv/bin/python3 obs.py '[["GetSceneItemList", {"sceneName": "Main"}]]'

Runs each [requestType, requestData] in order and prints the replies; a screenshot reply is
saved to a file instead of printed. The password is read from OBS's own config (so a new one
from "Generate Password" needs no change here) and is never printed. Needs aiohttp."""
import asyncio, base64, hashlib, json, sys
from pathlib import Path
import aiohttp

CFG = Path.home() / ".var/app/com.obsproject.Studio/config/obs-studio/plugin_config/obs-websocket/config.json"
URL = "ws://127.0.0.1:4455"   # OBS listens on every address; this one never changes

def auth(pw, salt, challenge):
    secret = base64.b64encode(hashlib.sha256((pw + salt).encode()).digest()).decode()
    return base64.b64encode(hashlib.sha256((secret + challenge).encode()).digest()).decode()

async def main(reqs):
    pw = json.loads(CFG.read_text())["server_password"]
    async with aiohttp.ClientSession() as s:
        async with s.ws_connect(URL, protocols=("obswebsocket.json",)) as ws:
            hello = await ws.receive_json()
            ident = {"rpcVersion": 1}
            a = hello["d"].get("authentication")
            if a:
                ident["authentication"] = auth(pw, a["salt"], a["challenge"])
            await ws.send_json({"op": 1, "d": ident})
            ok = await ws.receive_json()
            assert ok["op"] == 2, ok
            out = []
            for i, (rtype, data) in enumerate(reqs):
                await ws.send_json({"op": 6, "d": {"requestType": rtype, "requestId": str(i), "requestData": data or {}}})
                while True:
                    m = await ws.receive_json()
                    if m["op"] == 7 and m["d"]["requestId"] == str(i):
                        break
                st = m["d"]["requestStatus"]
                out.append({"type": rtype, "ok": st["result"], "comment": st.get("comment"), "data": m["d"].get("responseData")})
            return out

if __name__ == "__main__":
    reqs = json.loads(sys.argv[1])
    res = asyncio.run(main(reqs))
    for r in res:
        d = r["data"] or {}
        if "imageData" in d:
            raw = base64.b64decode(d["imageData"].split(",", 1)[1])
            dest = "/tmp/obs_shot.png"
            Path(dest).write_bytes(raw); d = {"imageData": f"saved {dest} ({len(raw)} bytes)"}
        print(json.dumps({**r, "data": d}, indent=1)[:6000])
