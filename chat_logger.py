"""
Twitch chat logger – snima chat kanala (anonimno, bez logina) u .jsonl datoteku.
Chat aktivnost je najbolji signal za "zanimljiv trenutak" (KEKW spam, "CLIP IT", itd.).

Upotreba:
    python chat_logger.py xqc
    python chat_logger.py xqc --out chat_xqc.jsonl

Pokreni ga U ISTO VRIJEME kad počneš snimati tab. Zaustavi s Ctrl+C.
"""
import argparse
import json
import random
import socket
import sys
import time

HOST, PORT = "irc.chat.twitch.tv", 6667


def run(channel: str, out_path: str, quiet: bool = False) -> None:
    channel = channel.lower().lstrip("#")
    count = 0
    last_flush = time.time()
    with open(out_path, "a", encoding="utf-8") as out:
        while True:
            try:
                sock = socket.create_connection((HOST, PORT), timeout=300)
                nick = f"justinfan{random.randint(10000, 99999)}"  # anonimni read-only login
                sock.sendall(f"NICK {nick}\r\nJOIN #{channel}\r\n".encode())
                print(f"[chat] spojen na #{channel} → {out_path}")
                buf = ""
                while True:
                    data = sock.recv(65536)
                    if not data:
                        raise ConnectionError("veza prekinuta")
                    buf += data.decode("utf-8", "ignore")
                    *lines, buf = buf.split("\r\n")
                    for line in lines:
                        if line.startswith("PING"):
                            sock.sendall(b"PONG :tmi.twitch.tv\r\n")
                        elif " PRIVMSG " in line:
                            prefix, _, msg = line.partition(" PRIVMSG ")
                            user = prefix[1:].split("!")[0]
                            text = msg.partition(" :")[2]
                            out.write(json.dumps({"t": round(time.time(), 2), "u": user, "m": text}, ensure_ascii=False) + "\n")
                            count += 1
                    if time.time() - last_flush > 2:  # live.py čita datoteku dok traje stream
                        out.flush()
                        last_flush = time.time()
                        if not quiet:
                            print(f"[chat] {count} poruka", end="\r")
            except KeyboardInterrupt:
                print(f"\n[chat] stop. Ukupno {count} poruka.")
                return
            except Exception as e:  # mreža pukne → reconnect
                print(f"\n[chat] {e} – reconnect za 5s")
                time.sleep(5)


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description="Twitch chat logger")
    ap.add_argument("channel", help="ime kanala, npr. xqc")
    ap.add_argument("--out", help="izlazna .jsonl datoteka")
    a = ap.parse_args()
    run(a.channel, a.out or f"chat_{a.channel.lower()}_{int(time.time())}.jsonl")
    sys.exit(0)
