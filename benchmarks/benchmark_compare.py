import json
import re
import time
import urllib.request
import urllib.error

OLLAMA_URL = "http://localhost:11434/api/generate"
MODELS = ["qwen3.5:4b", "qwen3-5b-coder"]

TESTS = [
    {
        "title": "ข้อที่ 1: SQL ซับซ้อน (JOIN 3 ตาราง + GROUP BY + HAVING)",
        "check": "เช็กว่าใช้ JOIN ครบ 3 ตาราง, กรอง tier='Pro' และ status='completed', ใช้ HAVING SUM(...) > 15000 และ LIMIT 5",
        "prompt": """มี 3 ตารางดังนี้:
- users(user_id, full_name, tier)
- orders(order_id, user_id, total_amount, status)
- order_items(item_id, order_id, category, quantity, unit_price)

จงเขียนคำสั่ง SQL หาชื่อลูกค้า (full_name) ที่อยู่ระดับ 'Pro' ซึ่งมียอดสั่งซื้อที่สถานะเป็น 'completed' รวมกันเกิน 15,000 บาท เฉพาะสินค้าในหมวด 'Electronics' และ 'Accessories' แสดงยอดซื้อรวมของแต่ละคน เรียงจากมากไปน้อย 5 อันดับแรก ตอบเฉพาะโค้ด SQL และคำอธิบายสั้นๆ"""
    },
    {
        "title": "ข้อที่ 2: Python ตรรกะและการเรียงลำดับ (แก้จุดพลาดรอบก่อน)",
        "check": "เช็กว่าดัก None/ติดลบได้ครบ, หารค่าเฉลี่ย latency ก่อนเรียงลำดับ และคืนค่าทั้ง avg_latency กับ count",
        "prompt": """เขียนฟังก์ชัน Python ชื่อ summarize_logs(logs) รับ list ของ dict เช่น [{"endpoint": "/api/login", "latency_ms": 120}, {"endpoint": "/api/data", "latency_ms": -5}, {"endpoint": "/api/login", "latency_ms": None}]
เงื่อนไข:
1. ข้ามรายการที่ latency_ms เป็น None, ติดลบ หรือไม่ใช่ตัวเลข
2. คำนวณค่าเฉลี่ย latency_ms (ทศนิยม 2 ตำแหน่ง) และนับจำนวน request แยกตาม endpoint
3. คืนค่าเป็น dict โดยเรียงลำดับตาม 'ค่าเฉลี่ย latency' จากมากไปน้อย"""
    },
    {
        "title": "ข้อที่ 3: คณิตศาสตร์และตรรกะหลายขั้นตอน (หักภาษี 3%)",
        "check": "เฉลยที่ถูก: ค่าเช่า 4 สัปดาห์ = 7,440 บาท -> หักภาษี 3% (223.20) จ่ายจริง 7,216.80 บาท -> เหลืองบ 4,783.20 บาท",
        "prompt": """เช่าเซิร์ฟเวอร์ GPU 2 เครื่อง เครื่องแรกชั่วโมงละ 18 บาท เครื่องที่สองชั่วโมงละ 32 บาท
ใน 1 สัปดาห์ รันงาน 5 วัน วันละ 6 ชั่วโมงพร้อมกันทั้ง 2 เครื่อง และวันเสาร์-อาทิตย์ (2 วัน) รันเฉพาะเครื่องแรกวันละ 10 ชั่วโมง
หากมีงบประมาณต่อเดือน (4 สัปดาห์) 12,000 บาท และต้องหักภาษี ณ ที่จ่าย 3% ออกจากยอดค่าเช่าก่อนจ่ายจริง ถามว่าเงินงบประมาณจะเหลือหรือขาดเท่าไหร่ แสดงวิธีคิดทีละขั้นตอน"""
    },
    {
        "title": "ข้อที่ 4: ตรวจสอบความปลอดภัยและบั๊กในโค้ด Python + SQLite",
        "check": "เช็กว่าจับจุดได้ครบไหม: (1) SQL Injection จาก f-string (2) ลืม conn.commit() (3) ลืมปิด connection (4) ไม่ดัก row is None",
        "prompt": """ระบุจุดผิดพลาดและช่องโหว่ทั้งหมดของโค้ด Python ด้านล่างนี้เป็นข้อๆ พร้อมเขียนโค้ดฉบับแก้ไข:

import sqlite3
def add_balance(db_path, user_id, amount_str):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute(f"SELECT balance FROM accounts WHERE id = '{user_id}'")
    row = cur.fetchone()
    new_bal = row[0] + float(amount_str)
    cur.execute(f"UPDATE accounts SET balance = {new_bal} WHERE id = '{user_id}'")
    return new_bal"""
    },
    {
        "title": "ข้อที่ 5: คุมรูปแบบ JSON เข้มงวด + ภาษาไทยลื่นไหล",
        "check": "เช็กว่าตอบเป็น Valid JSON ล้วนไม่มีข้อความเกริ่นนำปนออกมา และภาษาไทยอ่านเป็นธรรมชาติไม่วนลูป",
        "prompt": """เปรียบเทียบข้อดี-ข้อเสียของการรัน LLM บนเครื่อง Local กับ Cloud API ตอบกลับเป็น JSON เท่านั้น ห้ามมีข้อความเกริ่นนำหรือคำอธิบายนอก JSON โดยใช้โครงสร้างนี้:
{
  "topic": "Local LLM vs Cloud API",
  "local": {"pros": ["..."], "cons": ["..."]},
  "cloud": {"pros": ["..."], "cons": ["..."]}
}"""
    }
]

def query_ollama(model, prompt):
    payload = {
        "model": model,
        "prompt": prompt,
        "stream": False,
        "think": False,
        "keep_alive": 0,
        "options": {
            "temperature": 0.2,
            "num_ctx": 4096
        }
    }
    req = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )
    start = time.time()
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.URLError as e:
        return {"error": f"เชื่อมต่อ Ollama ไม่ได้: {e}"}

    wall_time = time.time() - start
    raw_text = data.get("response", "")
    clean_text = re.sub(r"<think>.*?</think>", "", raw_text, flags=re.DOTALL).strip()

    eval_count = data.get("eval_count", 0)
    eval_dur = data.get("eval_duration", 1) / 1e9
    prompt_count = data.get("prompt_eval_count", 0)
    prompt_dur = data.get("prompt_eval_duration", 1) / 1e9

    return {
        "response": clean_text,
        "tokens": eval_count,
        "tps": eval_count / eval_dur if eval_dur > 0 else 0,
        "prompt_tps": prompt_count / prompt_dur if prompt_dur > 0 else 0,
        "gen_sec": eval_dur,
        "wall_sec": wall_time
    }

def main():
    print("=" * 70)
    print(f"เริ่มการทดสอบเปรียบเทียบทีละข้อ: {MODELS[0]}  VS  {MODELS[1]}")
    print("=" * 70)

    report_lines = []
    summary_stats = {m: [] for m in MODELS}

    for idx, test in enumerate(TESTS, 1):
        print(f"\n\n{'#' * 70}")
        print(f"{test['title']}")
        print(f"เกณฑ์ตรวจ: {test['check']}")
        print(f"{'#' * 70}")

        report_lines.append(f"\n{'='*70}\n{test['title']}\nเกณฑ์ตรวจ: {test['check']}\n{'='*70}")
        step_results = {}

        for m in MODELS:
            print(f"\n>>> กำลังรัน {m} (โหลดเข้า GPU และประมวลผล)...")
            res = query_ollama(m, test["prompt"])
            if "error" in res:
                print(res["error"])
                return
            step_results[m] = res
            summary_stats[m].append(res["tps"])

            header = f"[{m}] ความเร็ว: {res['tps']:.2f} tok/s | สร้าง {res['tokens']} tokens ใน {res['gen_sec']:.2f} วินาที"
            print("-" * 70)
            print(header)
            print("-" * 70)
            print(res["response"])
            report_lines.append(f"\n{header}\n{'-'*50}\n{res['response']}\n")

        print("\n" + "=" * 70)
        print(f"สรุปความเร็วข้อที่ {idx}:")
        for m in MODELS:
            r = step_results[m]
            print(f"  - {m:<18}: {r['tps']:>6.2f} tokens/s (ใช้เวลาตอบ {r['gen_sec']:.2f} วิ, {r['tokens']} tokens)")
        print("=" * 70)

        if idx < len(TESTS):
            choice = input("\nกด [Enter] เพื่อไปทดสอบข้อถัดไป (หรือพิมพ์ q แล้ว Enter เพื่อหยุด): ").strip().lower()
            if choice == "q":
                break

    print("\n\n" + "*" * 70)
    print("สรุปค่าเฉลี่ยความเร็วตลอดการทดสอบ:")
    for m in MODELS:
        scores = summary_stats[m]
        avg_tps = sum(scores) / len(scores) if scores else 0
        print(f"  - {m:<18}: เฉลี่ย {avg_tps:.2f} tokens/s (ทดสอบไป {len(scores)} ข้อ)")
    print("*" * 70)

    with open("benchmark_report.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(report_lines))
    print("\nบันทึกคำตอบทั้งหมดไว้ที่: C:\\AI_model_diamondv\\benchmark_report.txt เรียบร้อยแล้ว")

if __name__ == "__main__":
    main()