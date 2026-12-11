# Qwen3-5B-Coder (v1.0-alpha): Layer Upcycling & Local Fine-Tuning on 6GB VRAM

โปรเจกต์ทดลองขยายขนาดโมเดลภาษา (Layer Upcycling) จาก **Qwen3-4B** ให้เป็น **5.07B (46 Layers)** และทำ Fine-Tuning 2 รอบ เพื่อใช้งานด้านการเขียนโค้ด Python, SQL และตรรกะพื้นฐานแบบ Local บนโน้ตบุ๊กการ์ดจอระดับผู้บริโภค (**NVIDIA RTX 4050 6GB VRAM**) ผ่าน Ollama

---

## 1. เป้าหมายและแนวคิดการทดลอง (Experiment Objectives)
* **Hardware Constraint:** รันโมเดลขนาด ~5B แบบ `100% GPU` บนการ์ดจอ VRAM 6GB โดยไม่ล้นไปใช้ RAM เครื่อง และรองรับ Context Window ขนาด `8192` tokens
* **Two-Stage Fine-Tuning:**
  1. **Round 1 (Layer Healing & Alignment):** ปรับจูนรอยต่อหลังเพิ่มชั้นประมวลผลจาก 36 Layers เป็น 46 Layers เพื่อลดอาการตอบวนซ้ำ
  2. **Round 2 (Domain Specialization):** เทรนเฉพาะทางด้าน Code, SQL และ Logic จำนวน 1,500 ตัวอย่าง ด้วยเทคนิค QLoRA (Rank 32) ผ่าน Unsloth บน Google Colab (Training Loss ลดลงจาก `1.19` เหลือ `0.62`)
* **Deployment:** แปลงเป็นรูปแบบ GGUF (`Q4_K_M`, ขนาดไฟล์ 2.9 GB) และรันผ่าน Ollama

---

## 2. สเปกและการกินทรัพยากรเครื่อง (Local Hardware & Inference)
ทดสอบบน Windows 11 / NVIDIA RTX 4050 Laptop GPU (6GB VRAM):

| พารามิเตอร์ / ตัวชี้วัด | ค่าที่วัดได้จริง (`ollama ps` / `--verbose`) |
| :--- | :--- |
| **Base Architecture** | Qwen3 (Upcycled 36 $\rightarrow$ 46 Layers, ~5.07B params) |
| **Quantization** | `Q4_K_M` (ขนาดไฟล์บนดิสก์ 2.9 GB) |
| **Context Window (`num_ctx`)** | `8192` tokens |
| **VRAM Allocation** | **4.0 GB / 6.0 GB (`100% GPU`)** |
| **Generation Speed** | **~37.3 – 41.5 tokens/sec** |
| **Prompt Evaluation Speed** | **~468 – 777 tokens/sec** (เมื่อเปิดใช้ Prompt Cache) |

---

## 3. ผลการทดสอบเปรียบเทียบ (Benchmark: `qwen3-5b-coder` v1 vs `qwen3.5:4b`)
ทดสอบด้วยชุดโจทย์เดียวกัน (`temperature: 0.2`, ปิดโหมดคิดยาว `<think>` เพื่อวัดการตอบตรงประเด็น):

| หัวข้อทดสอบ | `qwen3.5:4b` (Baseline) | `qwen3-5b-coder` (v1) | ผลการวิเคราะห์ |
| :--- | :---: | :---: | :--- |
| **1. Complex SQL** (JOIN 3 ตาราง + HAVING) | 46.69 tok/s (5.14 วิ) — **ผ่าน** | 41.30 tok/s (2.66 วิ) — **ไม่ผ่าน** | ตัว 5B ตอบไวกว่าเกือบเท่าตัว แต่ลืมเงื่อนไข `HAVING` และสลับ Alias ตาราง |
| **2. Python Logic** (กรองข้อมูล + หาค่าเฉลี่ย + เรียงลำดับ) | 45.99 tok/s (15.72 วิ) — **เกือบสมบูรณ์** | 37.31 tok/s (3.51 วิ) — **ไม่ผ่าน** | ตัว 5B รีบสรุปโค้ดสั้นเกินไปจนหาร `count` ผิดและลืม `reverse=True` |
| **3. Multi-Step Math** (คำนวณค่าเช่า GPU + หักภาษี 3%) | 44.07 tok/s (19.27 วิ) — **ถูกต้อง 100%** | ติด Repetition Loop (หากไม่ใส่ `repeat_penalty`) | ตัว 5B มีอาการพ่นซ้ำในโจทย์คณิตศาสตร์ภาษาไทยหลายขั้นตอน |

---

## 4. วิเคราะห์สาเหตุของบั๊กและแผนพัฒนา v2 (Root Cause Analysis & Roadmap)

### สิ่งที่ทำได้ดีใน v1
* รอยต่อ 46 Layers ทำงานเสถียรในงานเขียนโค้ดสั้น ไม่เกิดอาการพ่นคำขยะ และควบคุมการใช้ VRAM ได้แม่นยำ (`4.0 GB` ที่ `8192` context)
* ตอบคำถามตรงประเด็นโดยไม่เสียเวลาพ่นข้อความเกริ่นนำยืดยาว เหมาะสำหรับงาน CLI / Automation สั้นๆ

### สาเหตุของข้อผิดพลาดใน v1 (Root Cause)
1. **Dataset Bias:** ชุดข้อมูล Round 2 เน้นโจทย์สั้นบรรทัดเดียว ทำให้โมเดลมีพฤติกรรม "รีบสรุปโค้ดให้สั้นที่สุด" จนตกหล่นเงื่อนไขท้ายโจทย์เมื่อเจอคำสั่งซับซ้อนหลายข้อ
2. **Base Model Generation Gap:** ตัวฐาน `Qwen3-4B` รุ่นแรกมีความสามารถด้าน Instruction Following และตรรกะหลายขั้นตอนน้อยกว่า `Qwen3.5-4B`

---

## 5. วิธีติดตั้งและรันใช้งานบนเครื่อง (Quick Start)

1. ดาวน์โหลดไฟล์โมเดล `qwen3-5b-coder.gguf` (2.9 GB) จาก [[Google Drive]](https://drive.google.com/drive/folders/1U2F6KdlQHdn6qdnsG_rd9aoISLWP23Ty?usp=sharing) มาวางไว้ในโฟลเดอร์เดียวกับ `Modelfile`
2. สร้างและรันโมเดลผ่าน Ollama:
   ```bash
   ollama create qwen3-5b-coder -f Modelfile
   ollama run qwen3-5b-coder --verbose
