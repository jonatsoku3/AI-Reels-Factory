# ![AI Reels Factory — Short videos with Thai captions](docs/neon/cover.svg?v=cinema1)

Turn a short topic into a vertical video with Thai captions. Preview the result in a local dashboard and download the MP4, subtitles or individual scene images.

[Script](agents.py) · [Thai typography](thai_text.py) · [Rendering](renderer.py) · [Portfolio](https://jonatsoku3.github.io/#project-reel)

<details>
<summary><strong>แนะนำโปรเจกต์ภาษาไทย</strong></summary>

สร้างวิดีโอแนวตั้งจากหัวข้อสั้น ๆ พร้อมคำบรรยายไทย ดูตัวอย่างและดาวน์โหลดวิดีโอ ไฟล์ซับ หรือภาพแต่ละฉากได้จากแดชบอร์ดบนเครื่อง

</details>

## From a topic to a vertical video

![Choose a topic → Write the script → Export MP4](docs/neon/flow.svg)

- **[Script](agents.py)** · Follow a topic as it becomes a script and a sequence of scenes.
- **[Thai typography](thai_text.py)** · Inspect the text layout for Thai captions.
- **[Rendering](renderer.py)** · Trace how images and optional narration become a video.

## Local setup

Review the original project notes below. Configure any optional provider credentials locally. The project contains no user configuration or generated videos.

On Windows, review [install.bat](install.bat) and [start.bat](start.bat). The [example settings](.env.example) and [tests](test_factory.py) show how the optional services fit together.

---

## AI Reels Factory — สำหรับ Windows

กรอกหัวข้อในแดชบอร์ด แล้วรับวิดีโอแนวตั้ง 1080 × 1920 ขนาด 30–45 วินาที เป็น MP4 (H.264 / 30 fps พร้อม AAC เมื่อมีเสียง) ทุกคลิปมีซับภาษาไทยฝังในภาพ และดาวน์โหลด SRT, บท TXT และ PNG ของแต่ละฉากได้ ระบบทำงานบนเครื่องด้วย Python, FastAPI, SQLite, Pillow และ FFmpeg ไม่มีเพลง ไม่มีคลิปสต็อก และไม่โพสต์ให้อัตโนมัติ

### เริ่มใช้งาน

1. แตก ZIP ให้ครบทุกไฟล์ ติดตั้ง [Python สำหรับ Windows](https://www.python.org/downloads/windows/) รุ่น 3.11–3.14 หากยังไม่มี แนะนำรุ่น 64 บิต แล้วเปิด `install.bat` ในโฟลเดอร์ที่คุณเขียนไฟล์ได้ ต้องใช้อินเทอร์เน็ตครั้งแรกเพื่อดาวน์โหลดแพ็กเกจจาก PyPI ซึ่งรวม FFmpeg สำหรับ Windows ไว้แล้ว ไม่ต้องลง FFmpeg แยก
2. เปิด `start.bat` แล้วไปที่ [http://127.0.0.1:8765](http://127.0.0.1:8765) ค้างหน้าต่างคำสั่งไว้ระหว่างทำงาน กด Ctrl+C เพื่อหยุด
3. พิมพ์หัวข้อ 2–62 ตัวอักษร เช่น “จัดโต๊ะทำงานให้มีสมาธิ” กด **สร้างคลิป** แล้วรอผ่านสี่ขั้น เลือกงานจากประวัติเพื่อเล่นพรีวิวหรือดาวน์โหลด

เริ่มทดสอบได้ทันทีโดยไม่ใส่ Key: ระบบใช้บทเทมเพลตภาษาไทยสำหรับลองขั้นตอนผลิตคลิป บทเทมเพลตเป็นแบบทั่วไป ส่วนบทที่เจาะจงหัวข้อใช้ Gemini

### เปิด Gemini แบบ Free Tier

1. ไปที่ [Google AI Studio — API Keys](https://aistudio.google.com/apikey) สร้าง Key ของโปรเจกต์ Free Tier ที่ **ยังไม่ได้เปิด Billing** ดูโควตาได้จาก [เอกสาร Rate limits](https://ai.google.dev/gemini-api/docs/rate-limits)
2. เปิดไฟล์ `.env` ในโฟลเดอร์แอปด้วย Notepad (ตัวติดตั้งสร้างจาก `.env.example`) ใส่ Key บนเครื่องเท่านั้น แล้วกำหนดค่าดังนี้:

   ```dotenv
   GEMINI_API_KEY=วางคีย์จริงที่นี่
   GEMINI_FREE_TIER_CONFIRMED=true
   ```

3. บันทึกไฟล์แล้วสร้างงานใหม่ ระบบอ่าน `.env` ทุกงาน อย่าแชร์ไฟล์นี้หรือส่ง Key ในแชต

ระบบเรียกเฉพาะ `gemini-2.5-flash-lite` สำหรับข้อความ ตาม [ตารางราคา Gemini](https://ai.google.dev/gemini-api/docs/pricing) และไม่ใช้ Grounding หรือสลับไปใช้บริการอื่น หากใช้โควตาหมด คีย์ใช้ไม่ได้ หรือได้ผลลัพธ์ที่อ่านไม่ได้ ระบบใช้เทมเพลตและแสดงเหตุผล แอปตรวจสถานะ Billing จริงจาก Key ไม่ได้ ค่า `GEMINI_FREE_TIER_CONFIRMED` จึงเป็นคำยืนยันของคุณ หากโปรเจกต์เปิด Billing ในภายหลัง ให้ตั้งกลับเป็น `false` ทันที Gemini ได้รับหัวข้อและข้อมูลที่จำเป็นต่อการเขียนบทเท่านั้น อ่าน [เงื่อนไข Gemini](https://ai.google.dev/gemini-api/terms) ก่อนใช้ข้อมูลส่วนตัวหรือข้อมูลลับ

### เปิดเสียงพากย์ภาษาไทยฟรี

ติดตั้ง [eSpeak NG สำหรับ Windows](https://github.com/espeak-ng/espeak-ng/releases) จากไฟล์ MSI ของโครงการ ถ้าแดชบอร์ดยังแสดงว่าไม่พร้อม ให้ใส่พาธเต็มของโปรแกรมลงใน `.env` เช่น

```dotenv
ESPEAK_EXE=C:/Program Files/eSpeak NG/espeak-ng.exe
```

[eSpeak NG](https://github.com/espeak-ng/espeak-ng) เป็นโปรแกรมสังเคราะห์เสียงโอเพนซอร์ส GPL-3.0-or-later ที่รองรับ [ภาษาไทย `th`](https://github.com/espeak-ng/espeak-ng/blob/master/docs/languages.md) และรันบนเครื่องได้ ใช้เสียงสังเคราะห์พื้นฐานโดยไม่มีการโคลนหรือดาวน์โหลดเสียงบุคคล เหมาะกับการใช้งานเชิงพาณิชย์ในแง่การอนุญาตของเครื่องมือ คุณภาพเสียงเป็นเสียงสังเคราะห์แบบอ่านออกเสียง ควรฟังก่อนนำไปเผยแพร่ ถ้าไม่มีโปรแกรม สร้างเสียงไม่ได้ หรือความยาวเสียงเกิน 45 วินาที ระบบสร้าง MP4 พร้อมซับและแสดงเหตุผลโดยอัตโนมัติ

กราฟิกประกอบสร้างจากรูปทรงและข้อความทุกครั้ง ฟอนต์ Noto Sans Thai ใช้สัญญาอนุญาต SIL OFL ที่แนบใน `assets/OFL.txt` และใช้ได้ในงานเชิงพาณิชย์ ผู้ใช้ควรตรวจบทและข้อเท็จจริงก่อนเผยแพร่ โดยเฉพาะงานที่มีคำอ้างเฉพาะทาง

### การทำงานและข้อมูล

| ฝ่าย | หน้าที่ |
| --- | --- |
| นักคิดหัวข้อ | ใช้ Gemini เลือกชื่อและมุมเล่าจากหัวข้อเดิม |
| นักเขียนบท | ใช้ Gemini เขียนประโยคภาษาไทยสำหรับ 6 ฉาก พร้อมหัวฉาก |
| ฝ่ายผลิตวิดีโอ | สร้างการ์ดกราฟิก ซับ และเสียงพากย์ รวมเป็น MP4 ด้วย FFmpeg |
| ฝ่ายตรวจงาน | ถอดรหัส MP4 ตรวจความละเอียด เฟรมเรต ความยาว จำนวนเฟรม เสียง และเวลาซับก่อนให้ดาวน์โหลด |

คิวรันทีละงาน ดูสถานะได้โดยไม่ต้องเปิดแท็บค้างไว้ ตราบใดที่เซิร์ฟเวอร์ยังรัน ประวัติอยู่ใน `data/jobs.sqlite3` และผลงานอยู่ใน `data/renders/` สำรองโดยปิดเซิร์ฟเวอร์ก่อนแล้วคัดลอกทั้งโฟลเดอร์ `data` งานที่รอคิวจะเดินต่อเมื่อเปิดใหม่ งานที่หยุดกลางทางจะขึ้นว่าไม่สำเร็จและต้องสร้างใหม่ เปิดเซิร์ฟเวอร์เพียงหนึ่งครั้งและใช้บนเครื่องตัวเอง

ถ้าเปิดหน้าเว็บไม่ได้ ให้ดูข้อความในหน้าต่าง `start.bat` และตรวจว่าพอร์ต 8765 ว่าง หากติดตั้งแพ็กเกจไม่ครบ ให้รัน `install.bat` อีกครั้ง หากเสียงขึ้นว่าไม่พร้อมให้ลองตรวจพาธ `ESPEAK_EXE` และสร้างงานใหม่

### ทดสอบ

จาก Command Prompt ในโฟลเดอร์แอป หลังรัน `install.bat`:

```bat
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m unittest -v
```

ชุดทดสอบไม่ใช้ Key หรือโควตาจริง ใช้คำตอบ Gemini และ WAV จำลองเพื่อทดสอบการต่อเสียง แต่เรนเดอร์และตรวจไฟล์ MP4 จริงทั้งแบบมีเสียงและแบบไม่มีเสียง รวมถึงดาวน์โหลดไฟล์และเปิดประวัติหลังรีสตาร์ต

---

[← jonatsoku3](https://github.com/jonatsoku3) &nbsp; · &nbsp; **08 / 13** &nbsp; · &nbsp; [All projects →](https://jonatsoku3.github.io/#work)
