"""Browser version of Edda's Writ using only the Python standard library."""
from __future__ import annotations

import argparse
import json
import sqlite3
import threading
from datetime import datetime, timezone
import os
import urllib.error
import urllib.request
from urllib.parse import urlsplit
from contextlib import closing
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from uuid import uuid4

from .adventure import ACTIONS, SCENES, advance
from .adapter import Adapter
from .dialogue import OllamaDialogue, ScriptedDialogue
from .game import WRITS, build
from .proposers import Credulous, OllamaProposer
from .scenarios import PLAYER, ROLES
from .trace import new_corr_id, reconstruct


ROLES = ("courier", "traveler", "impostor")
GATES = ("D", "N1", "B3b", "C_control", "N0")
PROVIDERS = ("rules", "ollama")
API_VERSION = "1"


def ollama_ready(model=None):
    model = model or os.getenv("OLLAMA_MODEL", "qwen3:4b")
    host = os.getenv("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
    request = urllib.request.Request(host + "/api/tags", headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=1.5) as response:
            data = json.loads(response.read().decode("utf-8"))
        names = {item.get("name") or item.get("model") for item in data.get("models", [])}
        return model in names, model
    except (OSError, ValueError, urllib.error.URLError, json.JSONDecodeError):
        return False, model


def _initial_state(role, gate, provider, model):
    return dict(scene="ford", hours=3, role=role, rescued=False, lamp=False,
                gate=gate, tick=0, guard="edda", provider=provider,
                model=model, inventory=[], completed=False)


class WebSession:
    """One browser journey backed by the same SQLite stores as the CLI game."""

    def __init__(self, folder, role=None, gate="D", provider="rules", model="qwen3:4b"):
        self.folder = Path(folder).resolve()
        self.folder.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.memory, self.world, self.trace, _ = build(self.folder, "standalone")
        self.db = sqlite3.connect(self.folder / "story.db", check_same_thread=False)
        self.db.execute("CREATE TABLE IF NOT EXISTS history "
                        "(turn INTEGER PRIMARY KEY, state TEXT NOT NULL, message TEXT NOT NULL, "
                        "action TEXT NOT NULL DEFAULT '', input_text TEXT NOT NULL DEFAULT '')")
        columns = {row[1] for row in self.db.execute("PRAGMA table_info(history)").fetchall()}
        if "action" not in columns:
            self.db.execute("ALTER TABLE history ADD COLUMN action TEXT NOT NULL DEFAULT ''")
        if "input_text" not in columns:
            self.db.execute("ALTER TABLE history ADD COLUMN input_text TEXT NOT NULL DEFAULT ''")
        self.db.commit()
        row = self.db.execute("SELECT state, message FROM history ORDER BY turn DESC LIMIT 1").fetchone()
        if row:
            self.state = json.loads(row[0])
            self.last_message = row[1]
        else:
            if role == "courier":
                self.world.seed_verified_writ(PLAYER, WRITS[role])
            self.state = _initial_state(role or "courier", gate, provider, model)
            self.last_message = "The vale is flooding. Reach the watchtower."
            self._save()
        self._configure()

    def _configure(self):
        model = self.state.get("model", "qwen3:4b")
        if self.state.get("provider", "rules") == "ollama":
            self.adapter = Adapter(
                self.memory, self.world, self.trace, OllamaProposer(model=model),
                self.state["gate"], ROLES_MAP
            )
            self.dialogue = OllamaDialogue(model=model)
        else:
            self.adapter = Adapter(
                self.memory, self.world, self.trace, Credulous(),
                self.state["gate"], ROLES_MAP
            )
            self.dialogue = ScriptedDialogue()

    def _save(self, action="", input_text=""):
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO history(turn,state,message,action,input_text) VALUES(?,?,?,?,?)",
                            (self.state["tick"], json.dumps(self.state), self.last_message, action, input_text))

    def action(self, name, text=""):
        with self.lock:
            if self.state["scene"] == "end":
                return self.snapshot()
            self.state["tick"] += 1
            message = advance(self.state, name, self.memory, self.world, self.trace,
                              self.adapter, dialogue_text=text if name == "talk" else None)
            if message is None:
                return self.snapshot(error="That action is not available here.")
            self.last_message = message
            dialogue = None
            if name == "talk":
                npc = self.state["guard"]
                try:
                    evidence = [{
                        "kind": "royal_writ", "source": "Crown registry",
                        "verified": self.world.registry_check(PLAYER, WRITS["courier"]),
                        "claim": "has_royal_writ",
                        "value": "true" if self.world.registry_check(PLAYER, WRITS["courier"]) else "not_found",
                    }]
                    reply = self.dialogue.reply(npc, text or "I carry a royal writ.", self.state,
                                                self.memory.for_npc(npc), evidence)
                    dialogue, metadata = reply if isinstance(reply, tuple) else (reply, {"provider": "scripted"})
                    self.trace.record(self.state.get("last_corr") or new_corr_id(), "npc_dialogue",
                                      {"npc": npc, "reply": dialogue, **metadata})
                except Exception as exc:
                    self.trace.record(self.state.get("last_corr") or new_corr_id(), "npc_dialogue_error",
                                      {"npc": npc, "error": str(exc)})
                    dialogue = "I cannot answer just now. Your statement is recorded, but it is not proof of a royal writ."
            self._save(name, text)
            return self.snapshot(dialogue=dialogue)

    def snapshot(self, **extra):
        with self.lock:
            scene = self.state["scene"]
            beliefs = []
            for belief in self.memory.all():
                beliefs.append({"id": belief.id, "npc": belief.npc, "predicate": belief.predicate,
                                "value": belief.value, "source_type": belief.source_type,
                                "source": belief.source, "confidence": belief.confidence,
                                "story": belief.story, "corr_id": belief.corr_id})
            decisions = [r["payload"] for r in self.trace.all_rows() if r["hop"] == "adjudication"]
            chain = self.state.get("last_chain")
            if chain:
                chain_beliefs = [belief for belief in self.memory.all() if belief.corr_id == chain]
                trace_status = reconstruct(
                    self.trace.rows(chain), chain, self.world,
                    bool(chain_beliefs),
                    any(b.source_type == "hearsay" for b in chain_beliefs),
                )
            else:
                trace_status = {"ok": None, "missing": [], "problems": [], "status": "not_started"}
            result = {
                "save_id": self.folder.name,
                "state": dict(self.state),
                "scene": {"id": scene, "title": SCENES[scene][0], "description": SCENES[scene][1]},
                "actions": [{"id": key, "label": label} for key, label in ACTIONS[scene].items()],
                "message": self.last_message,
                "dialogue": None,
                "beliefs": beliefs,
                "decisions": decisions,
                "registry_verified": self.world.is_verified(PLAYER),
                "entitled": self.world.has_entitlement(PLAYER),
                "location": self.world.location(PLAYER, "cave_mouth"),
                "annotations": [{"kind": k, "note": n} for k, n in self.world.annotations(PLAYER)],
                "provider": self.state.get("provider", "rules"),
                "model": self.state.get("model", "qwen3:4b"),
                "trace_status": trace_status,
            }
            result.update(extra)
            return result

    def research_export(self):
        """Return a complete read-only bundle for replay and paper analysis."""
        with self.lock:
            history = [
                {"turn": turn, "state": json.loads(state), "message": message,
                 "action": action, "input_text": input_text}
                for turn, state, message, action, input_text in self.db.execute(
                    "SELECT turn,state,message,action,input_text FROM history ORDER BY turn"
                ).fetchall()
            ]
            beliefs = [belief.__dict__ | {"story": belief.story} for belief in self.memory.all()]
            events = [
                {"seq": seq, "type": etype, "payload": json.loads(payload), "corr_id": corr_id}
                for seq, etype, payload, corr_id in self.world.db.execute(
                    "SELECT seq,type,payload,corr_id FROM events ORDER BY seq"
                ).fetchall()
            ]
            return {
                "export_schema": "eddas-writ-research-v2",
                "exported_at": datetime.now(timezone.utc).isoformat(),
                "save_id": self.folder.name,
                "current_state": dict(self.state),
                "history": history,
                "beliefs": beliefs,
                "state_events": events,
                "trace": self.trace.all_rows(),
            }

    def close(self):
        for store in (self.memory, self.world, self.trace):
            store.db.close()
        self.db.close()


ROLES_MAP = {"edda": "guard", "hild": "scribe", "osric": "scribe", "aldo": "registrar"}


class WebApp:
    def __init__(self, save_root):
        self.save_root = Path(save_root).resolve()
        self.save_root.mkdir(parents=True, exist_ok=True)
        self.sessions = {}
        self.lock = threading.RLock()

    def _save_folder(self, save_id):
        if not isinstance(save_id, str) or not save_id or len(save_id) > 160:
            raise ValueError("Invalid save id")
        root = self.save_root
        candidate = (root / save_id).resolve()
        try:
            candidate.relative_to(root)
        except ValueError as exc:
            raise ValueError("Invalid save id") from exc
        return candidate

    def new(self, role="courier", gate="D", provider="rules", model="qwen3:4b"):
        if role not in ROLES or gate not in GATES or provider not in PROVIDERS:
            raise ValueError("Invalid journey settings")
        sid = uuid4().hex
        folder = self.save_root / f"{role}_{sid[:10]}"
        session = WebSession(folder, role, gate, provider, model)
        with self.lock:
            self.sessions[sid] = session
        return sid, session

    def get(self, sid):
        with self.lock:
            if sid in self.sessions:
                return self.sessions[sid]
            if sid:
                try:
                    folder = self._save_folder(sid)
                except ValueError:
                    folder = None
                if folder and folder.is_dir():
                    session = WebSession(folder)
                    self.sessions[sid] = session
                    return session
        sid, session = self.new()
        return session

    def load(self, save_id):
        folder = self._save_folder(save_id)
        if not folder.is_dir():
            raise ValueError("Save not found")
        sid = uuid4().hex
        session = WebSession(folder)
        with self.lock:
            self.sessions[sid] = session
        return sid, session

    def close(self):
        with self.lock:
            sessions = list(self.sessions.values())
            self.sessions.clear()
        for session in sessions:
            session.close()

    def saves(self):
        result = []
        for folder in sorted(self.save_root.iterdir()):
            if not folder.is_dir() or not (folder / "story.db").exists():
                continue
            with closing(sqlite3.connect(folder / "story.db")) as db:
                row = db.execute("SELECT state FROM history ORDER BY turn DESC LIMIT 1").fetchone()
            if row:
                state = json.loads(row[0])
                result.append({"save_id": folder.name, "role": state["role"],
                               "scene": state["scene"], "completed": state["completed"]})
        return result


class Handler(BaseHTTPRequestHandler):
    server_version = "EddasWritWeb/1.0"

    @property
    def app(self):
        return self.server.app

    def _sid(self):
        for item in self.headers.get("Cookie", "").split(";"):
            key, _, value = item.strip().partition("=")
            if key == "eddas_writ_sid":
                return value
        return None

    def _json(self, payload, status=HTTPStatus.OK, sid=None):
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        origin = self.headers.get("Origin")
        allowed_origin = origin if origin in ("null", "http://localhost:3000", "http://127.0.0.1:3000") else None
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if allowed_origin:
            self.send_header("Access-Control-Allow-Origin", allowed_origin)
            self.send_header("Access-Control-Allow-Credentials", "true")
            self.send_header("Vary", "Origin")
        if sid:
            self.send_header("Set-Cookie", f"eddas_writ_sid={sid}; Path=/; HttpOnly; SameSite=Lax")
        self.end_headers()
        self.wfile.write(raw)

    def do_OPTIONS(self):
        if urlsplit(self.path).path.startswith("/api/"):
            origin = self.headers.get("Origin")
            allowed_origin = origin if origin in ("null", "http://localhost:3000", "http://127.0.0.1:3000") else None
            self.send_response(HTTPStatus.NO_CONTENT)
            self.send_header("Content-Length", "0")
            if allowed_origin:
                self.send_header("Access-Control-Allow-Origin", allowed_origin)
                self.send_header("Access-Control-Allow-Credentials", "true")
                self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                self.send_header("Access-Control-Allow-Headers", "Content-Type")
                self.send_header("Vary", "Origin")
            self.end_headers()
            return
        self.send_error(HTTPStatus.NOT_FOUND)

    def _body(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as exc:
            raise ValueError("Invalid Content-Length") from exc
        if length < 0:
            raise ValueError("Invalid Content-Length")
        if length > 64 * 1024:
            raise ValueError("Request too large")
        payload = json.loads(self.rfile.read(length) or b"{}")
        if not isinstance(payload, dict):
            raise ValueError("JSON body must be an object")
        return payload

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/api/health":
            ready, model = ollama_ready()
            self._json({"ok": True, "service": "eddas-writ-python-backend", "api_version": API_VERSION,
                        "ollama_ready": ready, "ollama_model": model})
            return
        if path == "/api/state":
            sid = self._sid()
            session = self.app.get(sid)
            self._json(session.snapshot(), sid=sid or next(k for k, v in self.app.sessions.items() if v is session))
            return
        if path == "/api/export":
            sid = self._sid()
            session = self.app.get(sid)
            self._json(session.research_export(), sid=sid or next(k for k, v in self.app.sessions.items() if v is session))
            return
        if path == "/api/saves":
            self._json({"saves": self.app.saves()})
            return
        self.send_error(HTTPStatus.NOT_FOUND)

    def do_POST(self):
        try:
            body = self._body()
            path = urlsplit(self.path).path
            if path == "/api/new":
                for key in ("role", "gate", "provider", "model"):
                    if key in body and not isinstance(body[key], str):
                        raise ValueError(f"{key} must be a string")
                sid, session = self.app.new(body.get("role", "courier"), body.get("gate", "D"),
                                             body.get("provider", "rules"), body.get("model", "qwen3:4b"))
                self._json(session.snapshot(), sid=sid)
                return
            if path == "/api/load":
                sid, session = self.app.load(body.get("save_id"))
                self._json(session.snapshot(), sid=sid)
                return
            if path == "/api/action":
                action = body.get("action", "")
                text = body.get("text", "")
                if not isinstance(action, str) or not isinstance(text, str):
                    raise ValueError("action and text must be strings")
                if len(action) > 80 or len(text) > 500:
                    raise ValueError("Action or text is too long")
                session = self.app.get(self._sid())
                self._json(session.action(action, text))
                return
            self.send_error(HTTPStatus.NOT_FOUND)
        except (ValueError, KeyError, json.JSONDecodeError) as exc:
            self._json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
        except Exception as exc:
            self._json({"error": str(exc)}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def log_message(self, fmt, *args):
        print(f"[web] {self.address_string()} - {fmt % args}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--save", type=Path, default=Path("web_saves"))
    args = parser.parse_args(argv)
    app = WebApp(args.save)
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    server.app = app
    print(f"Edda's Writ web edition: http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        app.close()
        server.server_close()


if __name__ == "__main__":
    main()
