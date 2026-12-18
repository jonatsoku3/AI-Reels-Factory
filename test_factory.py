import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
import wave

from fastapi.testclient import TestClient

from agents import gemini, GeminiUnavailable, script_agent, topic_agent
from app import create_app
from renderer import speech


class GeminiTests(unittest.TestCase):
    def test_does_not_contact_network_without_free_tier_confirmation(self):
        with patch("agents.request.urlopen") as call:
            with self.assertRaises(GeminiUnavailable):
                gemini("prompt", {"GEMINI_API_KEY": "test"})
            call.assert_not_called()

    def test_both_agents_use_gemini_and_preserve_thai(self):
        scenes = [{"heading": "เริ่มต้น", "line": "เริ่มด้วยการลองปรับโต๊ะทำงานและสังเกตว่ามีสมาธิมากขึ้นหรือไม่"}] * 6
        settings = {"GEMINI_API_KEY": "test", "GEMINI_FREE_TIER_CONFIRMED": "true"}

        def response(data):
            return json.dumps({"candidates": [{"finishReason": "STOP", "content": {
                "parts": [{"text": json.dumps(data, ensure_ascii=False)}]}}]}).encode()

        with patch("agents.request.urlopen") as call:
            read = call.return_value.__enter__.return_value.read
            read.side_effect = [response({"title": "จัดโต๊ะ", "angle": "จัดโต๊ะให้น่าทำงาน"}),
                                response({"scenes": scenes})]
            idea, note = topic_agent("โต๊ะทำงาน", settings)
            self.assertIsNone(note)
            self.assertEqual(script_agent("โต๊ะทำงาน", idea, settings), (scenes, None))
            sent = call.call_args.args[0]
            self.assertEqual(sent.get_header("X-goog-api-key"), "test")
            self.assertNotIn("key=", sent.full_url)

    def test_quota_and_malformed_script_fall_back(self):
        settings = {"GEMINI_API_KEY": "test", "GEMINI_FREE_TIER_CONFIRMED": "true"}
        with patch("agents.request.urlopen", side_effect=HTTPError("https://example.com", 429, "", {}, None)):
            idea, note = topic_agent("ชาไทย", settings)
            self.assertEqual(idea["title"], "ชาไทย")
            self.assertIn("429", note)
        with patch("agents.gemini", return_value={"scenes": []}):
            scenes, note = script_agent("ชาไทย", idea, settings)
            self.assertEqual(len(scenes), 6)
            self.assertIn("ชาไทย", scenes[0]["line"])
            self.assertIsNotNone(note)


class PipelineTests(unittest.TestCase):
    @staticmethod
    def fake_espeak(args, cwd, timeout):
        assert args[1:3] == ["-v", "th"]
        target = cwd / args[args.index("-w") + 1]
        with wave.open(str(target), "wb") as output:
            output.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
            output.writeframes((b"\x40\x10\x00\x00\xbf\xef\x00\x00") * 24000)

    def test_voice_failure_falls_back(self):
        with TemporaryDirectory() as temp, patch("renderer.voice_exe", return_value="fake"), \
                patch("renderer.run", side_effect=FileNotFoundError):
            frames, note = speech(Path(temp), [{"line": "ทดสอบเสียง"}] * 6, {})
            self.assertEqual(sum(frames), 1080)
            self.assertIn("ไม่สำเร็จ", note)

    def test_real_mp4_with_and_without_optional_audio(self):
        for voiced in (False, True):
            with self.subTest(voiced=voiced), TemporaryDirectory() as temp:
                self.run_pipeline(Path(temp), voiced)

    def run_pipeline(self, root, voiced):
        env = root / ".env"
        env.write_text("ESPEAK_EXE=disabled\n", encoding="utf-8")
        app = create_app(root / "data", env)
        from renderer import run as real_run
        events = []
        update = app.state.factory.update

        def record(_id, progress, stage, message, *args, **kwargs):
            events.append(progress)
            return update(_id, progress, stage, message, *args, **kwargs)

        def run(args, cwd, timeout=120):
            if str(args[0]) == "mock-espeak":
                return self.fake_espeak(args, cwd, timeout)
            return real_run(args, cwd, timeout)

        with patch.object(app.state.factory, "update", side_effect=record), \
                patch("renderer.voice_exe", return_value="mock-espeak" if voiced else None), \
                patch("renderer.run", side_effect=run), TestClient(app, base_url="http://127.0.0.1") as client:
            self.assertEqual(client.get("/").status_code, 200)
            self.assertEqual(client.get("/font.ttf").status_code, 200)
            self.assertEqual(client.post("/api/jobs", json={"topic": " "}).status_code, 422)
            response = client.post("/api/jobs", json={"topic": "จัดโต๊ะทำงานให้มีสมาธิ"})
            self.assertEqual(response.status_code, 202)
            url = "/api/jobs/" + response.json()["id"]
            for _ in range(150):
                job = client.get(url).json()
                if job["state"] in {"completed", "failed"}:
                    break
                time.sleep(0.25)
            self.assertEqual(job["state"], "completed", job)
            self.assertTrue({5, 20, 35, 90, 100}.issubset(events))
            result = job["result"]
            self.assertEqual(result["voiced"], voiced)
            self.assertEqual(result["script_source"], "local")
            self.assertTrue(30 <= result["duration"] <= 45)
            if not voiced:
                self.assertTrue(any("ไม่มีเสียงพากย์" in note for note in result["warnings"]))
            base = url + "/files/"
            mp4 = client.get(base + "reel.mp4", headers={"Range": "bytes=0-31"})
            self.assertEqual(mp4.status_code, 206)
            self.assertIn(b"ftyp", mp4.content)
            self.assertIn("attachment", client.get(base + "reel.mp4?download=true").headers["content-disposition"])
            self.assertIn("00:00:00,000", client.get(base + "reel.srt").content.decode("utf-8-sig"))
            self.assertIn("จัดโต๊ะ", client.get(base + "script.txt").content.decode("utf-8-sig"))
            self.assertTrue(client.get(base + "scene6.png").content.startswith(b"\x89PNG"))
            self.assertEqual(client.get(base + ".env").status_code, 404)
        with TestClient(create_app(root / "data", env), base_url="http://127.0.0.1") as client:
            self.assertEqual(client.get("/api/jobs").json()["jobs"][0]["state"], "completed")


if __name__ == "__main__":
    unittest.main()
