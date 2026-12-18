"""Local Windows dashboard and durable SQLite job history."""
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import re
import sqlite3
import threading
from uuid import uuid4

from dotenv import dotenv_values
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel
from starlette.middleware.trustedhost import TrustedHostMiddleware

from agents import local_script, script_agent, topic_agent
from renderer import FONT, production_agent, review_agent, voice_exe

ROOT = Path(__file__).resolve().parent
LOG = logging.getLogger("reels")
ASSETS = {"reel.mp4": "video/mp4", "reel.srt": "application/x-subrip",
          "script.txt": "text/plain; charset=utf-8", "poster.png": "image/png",
          **{f"scene{i}.png": "image/png" for i in range(1, 7)}}


def now():
    return datetime.now(timezone.utc).isoformat()


class Factory:
    def __init__(self, data, env):
        self.data = data.resolve()
        self.env = env
        self.wake = threading.Event()
        self.stop = threading.Event()

    def settings(self):
        return {k: v or "" for k, v in dotenv_values(self.env, interpolate=False).items()}

    @contextmanager
    def db(self):
        db = sqlite3.connect(self.data / "jobs.sqlite3", timeout=10)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def initialize(self):
        self.data.mkdir(parents=True, exist_ok=True)
        with self.db() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("""CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY, topic TEXT NOT NULL, created_at TEXT NOT NULL,
                state TEXT NOT NULL, progress INTEGER NOT NULL, stage TEXT NOT NULL,
                message TEXT NOT NULL, result TEXT)""")
            db.execute("""UPDATE jobs SET state='failed', stage='งานหยุดกลางทาง',
                message='โปรแกรมปิดก่อนงานเสร็จ กรุณาสร้างงานใหม่' WHERE state='running'""")

    def add(self, topic):
        job_id = uuid4().hex
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            pending = db.execute("SELECT count(*) FROM jobs WHERE state IN ('queued','running')").fetchone()[0]
            if pending >= 20:
                raise HTTPException(429, "คิวเต็ม กรุณารอให้งานเสร็จก่อน")
            db.execute("INSERT INTO jobs VALUES (?,?,?,'queued',0,'รอคิว','รอคิวผลิตวิดีโอ',NULL)",
                       (job_id, topic, now()))
        self.wake.set()
        return self.get(job_id)

    @staticmethod
    def unpack(row):
        job = dict(row)
        job["result"] = json.loads(job["result"]) if job["result"] else None
        return job

    def get(self, job_id):
        with self.db() as db:
            row = db.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "ไม่พบงาน")
        return self.unpack(row)

    def list(self, before=None):
        with self.db() as db:
            if before:
                anchor = db.execute("SELECT created_at,id FROM jobs WHERE id=?", (before,)).fetchone()
                if anchor is None:
                    raise HTTPException(404, "ไม่พบหน้าประวัติ")
                rows = db.execute("SELECT * FROM jobs WHERE (created_at,id)<(?,?) "
                                  "ORDER BY created_at DESC,id DESC LIMIT 51", tuple(anchor)).fetchall()
            else:
                rows = db.execute("SELECT * FROM jobs ORDER BY created_at DESC,id DESC LIMIT 51").fetchall()
        return {"jobs": [self.unpack(row) for row in rows[:50]],
                "next": rows[49]["id"] if len(rows) > 50 else None}

    def update(self, job_id, progress, stage, message, state="running", result=None):
        with self.db() as db:
            db.execute("UPDATE jobs SET state=?,progress=?,stage=?,message=?,result=? WHERE id=?",
                       (state, progress, stage, message,
                        json.dumps(result, ensure_ascii=False) if result else None, job_id))

    def worker(self):
        while not self.stop.is_set():
            with self.db() as db:
                db.execute("BEGIN IMMEDIATE")
                row = db.execute("SELECT id,topic FROM jobs WHERE state='queued' "
                                 "ORDER BY created_at,id LIMIT 1").fetchone()
                if row:
                    db.execute("UPDATE jobs SET state='running' WHERE id=?", (row["id"],))
            if row:
                self.process(row["id"], row["topic"])
            else:
                self.wake.wait(timeout=1)
                self.wake.clear()

    def process(self, job_id, topic):
        folder = self.data / "renders" / job_id
        progress, stage = 5, "นักคิดหัวข้อ"

        def advance(value, name, message):
            nonlocal progress, stage
            progress, stage = value, name
            self.update(job_id, progress, stage, message)

        try:
            settings = self.settings()
            folder.mkdir(parents=True)
            advance(progress, stage, "กำลังเลือกมุมเล่า")
            idea, ideation_note = topic_agent(topic, settings)
            progress, stage = 20, "นักเขียนบท"
            advance(progress, stage, "กำลังเขียนบทภาษาไทย 6 ฉาก")
            # Missing key, quota, and failures use local scripts without further API calls.
            if ideation_note:
                scenes, script_note = local_script(topic), ideation_note
            else:
                scenes, script_note = script_agent(topic, idea, settings)
            (folder / "script.txt").write_text(
                idea["title"] + "\n" + idea["angle"] + "\n\n" +
                "\n\n".join(f"{i}. {s['heading']}\n{s['line']}" for i, s in enumerate(scenes, 1)),
                encoding="utf-8-sig",
            )
            progress, stage = 35, "ผลิตวิดีโอ"
            advance(progress, stage, "กำลังเตรียมกราฟิก ซับ และเสียงพากย์")
            lengths, voice_note = production_agent(folder, idea["title"], scenes, settings, advance)
            progress, stage = 90, "ตรวจงาน"
            advance(progress, stage, "กำลังถอดรหัส MP4 และตรวจภาพ เสียง และเวลาซับ")
            duration = review_agent(folder, scenes, lengths, voice_note is None)
            result = {"title": idea["title"], "angle": idea["angle"], "scenes": scenes,
                      "duration": duration, "voiced": voice_note is None,
                      "script_source": "local" if script_note else "gemini",
                      "warnings": list(dict.fromkeys(
                          [f"ใช้บทแบบเทมเพลต: {script_note}"] if script_note else []
                      )) + ([voice_note] if voice_note else [])}
            self.update(job_id, 100, "พร้อมดาวน์โหลด", "วิดีโอผ่านการตรวจสเปก", "completed", result)
        except Exception as exc:
            # Avoid logging request bodies or API credentials.
            LOG.error("Job %s failed at %s (%s)", job_id, stage, type(exc).__name__)
            message = f"งานไม่สำเร็จในขั้น {stage} กรุณาตรวจการติดตั้งและลองใหม่"
            self.update(job_id, progress, stage, message, "failed")


class NewJob(BaseModel):
    topic: str


def create_app(data=ROOT / "data", env=ROOT / ".env"):
    factory = Factory(Path(data), Path(env))

    @asynccontextmanager
    async def lifespan(_):
        factory.initialize()
        factory.stop.clear()
        thread = threading.Thread(target=factory.worker, name="reel-worker", daemon=True)
        thread.start()
        try:
            yield
        finally:
            factory.stop.set()
            factory.wake.set()
            thread.join(timeout=1)

    app = FastAPI(title="AI Reels Factory", lifespan=lifespan, docs_url=None, redoc_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    app.state.factory = factory

    @app.get("/")
    def dashboard():
        return FileResponse(ROOT / "web" / "index.html", headers={"Cache-Control": "no-store"})

    @app.get("/font.ttf")
    def dashboard_font():
        return FileResponse(FONT, media_type="font/ttf")

    @app.get("/api/config")
    def config():
        settings = factory.settings()
        return {"gemini": bool(settings.get("GEMINI_API_KEY")) and
                settings.get("GEMINI_FREE_TIER_CONFIRMED", "").strip().lower() == "true",
                "voice": bool(voice_exe(settings))}

    @app.post("/api/jobs", status_code=202)
    def create_job(body: NewJob, req: Request):
        if req.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
            raise HTTPException(415, "ต้องส่งข้อมูล JSON")
        topic = " ".join(body.topic.split())
        if not 2 <= len(topic) <= 62 or not any(c.isalnum() for c in topic):
            raise HTTPException(422, "กรุณากรอกหัวข้อ 2–62 ตัวอักษร")
        # The bundled font supports Thai and Latin; reject control and unsupported pictographs.
        if not re.fullmatch(r"[\u0e01-\u0e5bA-Za-z0-9 .,!?:;()&+'/%_#\-\u2013\u2014\u2018-\u201d]+", topic):
            raise HTTPException(422, "ใช้ตัวอักษรไทย อังกฤษ ตัวเลข และเครื่องหมายทั่วไป")
        return factory.add(topic)

    @app.get("/api/jobs")
    def history(before: str | None = None):
        return factory.list(before)

    @app.get("/api/jobs/{job_id}")
    def job(job_id: str):
        return factory.get(job_id)

    @app.get("/api/jobs/{job_id}/files/{name}")
    def asset(job_id: str, name: str, download: bool = False):
        if name not in ASSETS or not re.fullmatch("[0-9a-f]{32}", job_id):
            raise HTTPException(404, "ไม่พบไฟล์")
        if factory.get(job_id)["state"] != "completed":
            raise HTTPException(409, "งานยังไม่พร้อม")
        path = factory.data / "renders" / job_id / name
        if not path.is_file():
            raise HTTPException(404, "ไม่พบไฟล์")
        return FileResponse(path, media_type=ASSETS[name], filename=name if download else None)

    return app


app = create_app()
