import os
import requests
from datetime import datetime, timezone, timedelta
from flask import Flask, request, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

UZ_TIMEZONE = timezone(timedelta(hours=5))
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")

TEXT_MODEL = "llama-3.3-70b-versatile"
VISION_MODEL = "meta-llama/llama-4-scout-17b-16e-instruct"

@app.route("/", methods=["GET"])
def home():
    return jsonify({"status": "ok", "message": "Zeed AI ishlayapti"})

@app.route("/ask", methods=["POST"])
def ask():
    data = request.get_json(silent=True) or {}
    question = (data.get("question") or "").strip()
    image_data = data.get("image")  # data:image/jpeg;base64,...
    file_text = (data.get("file_text") or "").strip()
    file_name = (data.get("file_name") or "").strip()
    history = data.get("history") or []

    if not question and not image_data and not file_text:
        return jsonify({"answer": "Iltimos, savol yozing yoki rasm/fayl biriktiring."}), 400

    if not GROQ_API_KEY:
        return jsonify({
            "answer": "Serverda GROQ_API_KEY sozlanmagan. Render -> Environment bo'limiga kalitni qo'shing."
        }), 500

    now = datetime.now(UZ_TIMEZONE)
    weekdays_uz = ["Dushanba", "Seshanba", "Chorshanba", "Payshanba", "Juma", "Shanba", "Yakshanba"]
    weekday = weekdays_uz[now.weekday()]
    current_time_str = f"{now.strftime('%d.%m.%Y')} ({weekday}), soat {now.strftime('%H:%M')}"

    system_prompt = (
        f"Sen Zeed AI ismli zamonaviy va aqlli sun'iy intellekt yordamchisan. "
        f"Agar ismingni so'rashsa, o'zingni Zeed AI deb tanishtir. "
        f"Foydalanuvchi qaysi tilda yozsa, o'sha tilda (asosan o'zbek tilida) aniq, chiroyli va foydali javob ber. "
        f"Hozirgi aniq vaqt (O'zbekiston): {current_time_str}. "
        f"Kod yozganda uni aniq va tushunarli tushuntir."
    )

    messages = [{"role": "system", "content": system_prompt}]

    # Oxirgi 6 ta xabarni kontekst sifatida qo'shamiz
    for item in history[-6:]:
        role = "user" if item.get("role") == "user" else "assistant"
        txt = (item.get("text") or "").strip()
        if txt:
            messages.append({"role": role, "content": txt})

    # Agar matnli fayl yuborilgan bo'lsa
    full_question = question
    if file_text:
        trimmed_file = file_text[:12000]
        header = f"[Biriktirilgan fayl: {file_name}]\n```\n{trimmed_file}\n```\n\n"
        full_question = header + (question or "Ushbu faylni tahlil qilib tushuntirib ber.")

    # Agar rasm (yoki video kadri) bo'lsa Vision model ishlatiladi
    if image_data:
        model_to_use = VISION_MODEL
        user_content = [
            {
                "type": "text",
                "text": full_question or "Ushbu rasmni batafsil tahlil qil va nima tasvirlanganini tushuntir."
            },
            {
                "type": "image_url",
                "image_url": {
                    "url": image_data
                }
            }
        ]
        messages.append({"role": "user", "content": user_content})
    else:
        model_to_use = TEXT_MODEL
        messages.append({"role": "user", "content": full_question})

    try:
        response = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {GROQ_API_KEY}",
                "Content-Type": "application/json"
            },
            json={
                "model": model_to_use,
                "messages": messages,
                "temperature": 0.7,
                "max_tokens": 1500
            },
            timeout=45
        )

        result = response.json()
        if response.status_code != 200:
            error_msg = result.get("error", {}).get("message", "AI server xatosi")
            return jsonify({"answer": f"Xatolik: {error_msg}"}), 500

        answer = result["choices"][0]["message"]["content"].strip()
        return jsonify({"answer": answer})

    except Exception as e:
        return jsonify({"answer": f"Ulanishda xatolik yuz berdi: {str(e)}"}), 500

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
