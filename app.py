import os
import requests
from datetime import datetime, timezone, timedelta
from flask import Flask, request, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

UZ_TIMEZONE = timezone(timedelta(hours=5))
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")

# Asosiy va eng barqaror modellar
TEXT_MODELS = [
    "llama-3.1-8b-instant",
    "meta-llama/llama-4-scout-17b-16e-instruct",
    "meta-llama/llama-4-maverick-17b-128e-instruct",
]

VISION_MODELS = [
    "meta-llama/llama-4-scout-17b-16e-instruct",
    "meta-llama/llama-4-maverick-17b-128e-instruct",
]


@app.route("/", methods=["GET"])
def home():
    return jsonify({
        "status": "ok",
        "service": "Zeed AI Cloud",
        "message": "Zeed AI bulut serveri ishlayapti"
    })


@app.route("/ask", methods=["POST"])
def ask():
    data = request.get_json(silent=True) or {}
    question = (data.get("question") or "").strip()
    image_data = data.get("image")
    file_text = (data.get("file_text") or "").strip()
    file_name = (data.get("file_name") or "").strip()
    history = data.get("history") or []

    if not question and not image_data and not file_text:
        return jsonify({"answer": "Savol yozing yoki rasm/fayl biriktiring."}), 400

    if not GROQ_API_KEY:
        return jsonify({
            "answer": "Render -> Environment bo'limida GROQ_API_KEY topilmadi."
        }), 500

    now = datetime.now(UZ_TIMEZONE)
    weekdays_uz = ["Dushanba", "Seshanba", "Chorshanba", "Payshanba", "Juma", "Shanba", "Yakshanba"]
    weekday = weekdays_uz[now.weekday()]
    current_time_str = f"{now.strftime('%d.%m.%Y')} ({weekday}), soat {now.strftime('%H:%M')}"

    system_prompt = (
        f"Sen Zeed AI bulut yordamchisisan.\n"
        f"ASOSIY QOIDALAR:\n"
        f"1. Har doim tabiiy, ravon va aniq o'zbek tilida (lotin alifbosida) javob ber.\n"
        f"2. Kirish so'zlari ('Albatta', 'Mana', 'Sizga yordam berishdan mamnunman') ishlatma — darhol asosiy javobdan boshla.\n"
        f"3. Ma'lumot to'qima. Ishonching komil bo'lmasa, ochiq ayt. Javohir Sindarov — o'zbekistonlik shaxmatchi.\n"
        f"4. Qisqa savolga qisqa va aniq, kod yoki tahlil so'ralsa tartibli va tushunarli javob ber.\n"
        f"5. Hozirgi aniq vaqt (O'zbekiston): {current_time_str}."
    )

    messages = [{"role": "system", "content": system_prompt}]

    for item in history[-4:]:
        role = "user" if item.get("role") == "user" else "assistant"
        txt = (item.get("text") or "").strip()
        if txt:
            messages.append({"role": role, "content": txt})

    full_question = question
    if file_text:
        trimmed_file = file_text[:12000]
        header = f"[Fayl: {file_name}]\n```\n{trimmed_file}\n```\n\n"
        full_question = header + (question or "Ushbu faylni tahlil qilib ber.")

    if image_data:
        messages.append({
            "role": "user",
            "content": [
                {
                    "type": "text",
                    "text": (full_question or "Ushbu rasmda nima borligini aniq ayt.") + "\n(Javobni faqat o'zbek tilida yoz)"
                },
                {
                    "type": "image_url",
                    "image_url": {"url": image_data}
                }
            ]
        })
    else:
        messages.append({
            "role": "user",
            "content": f"{full_question}\n(Javobni faqat o'zbek tilida yoz)"
        })

    models_to_try = VISION_MODELS if image_data else TEXT_MODELS
    last_error = "Javob olib bo'lmadi."

    for model_name in models_to_try:
        try:
            response = requests.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {GROQ_API_KEY}",
                    "Content-Type": "application/json"
                },
                json={
                    "model": model_name,
                    "messages": messages,
                    "temperature": 0.35,
                    "max_tokens": 1200
                },
                timeout=45
            )
            result = response.json()
            if response.status_code == 200 and result.get("choices"):
                answer = result["choices"][0]["message"]["content"].strip()
                if "</think>" in answer:
                    answer = answer.split("</think>")[-1].strip()
                return jsonify({"answer": answer})
            last_error = result.get("error", {}).get("message", f"Xato ({model_name})")
        except Exception as e:
            last_error = str(e)

    return jsonify({"answer": f"Xatolik: {last_error}"}), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
