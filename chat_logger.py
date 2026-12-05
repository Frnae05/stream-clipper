"""
Twitch chat logger – logs a channel's chat (anonymously, no login) to a .jsonl file.
Chat activity is the best signal for an "interesting moment" (KEKW spam, "CLIP IT", etc.).

Usage:
    python chat_logger.py xqc
    python chat_logger.py xqc --out chat_xqc.jsonl

Start it AT THE SAME TIME as the recording. Stop with Ctrl+C.
(live.py runs it for you.)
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
                nick = f"justinfan{random.randint(10000, 99999)}"  # anonymous read-only login
                sock.sendall(f"NICK {nick}\r\nJOIN #{channel}\r\n".encode())
                print(f"[chat] connected to #{channel} → {out_path}")
                buf = ""
                while True:
                    data = sock.recv(65536)
                    if not data:
                        raise ConnectionError("connection lost")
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
                    if time.time() - last_flush > 2:  # live.py reads the file while the stream is running
                        out.flush()
                        last_flush = time.time()
                        if not quiet:
                            print(f"[chat] {count} messages", end="\r")
            except KeyboardInterrupt:
                print(f"\n[chat] stopped. {count} messages in total.")
                return
            except Exception as e:  # network drops → reconnect
                print(f"\n[chat] {e} – reconnecting in 5 s")
                time.sleep(5)


if __name__ == "__main__":
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description="Twitch chat logger")
    ap.add_argument("channel", help="channel name, e.g. xqc")
    ap.add_argument("--out", help="output .jsonl file")
    a = ap.parse_args()
    run(a.channel, a.out or f"chat_{a.channel.lower()}_{int(time.time())}.jsonl")
    sys.exit(0)
