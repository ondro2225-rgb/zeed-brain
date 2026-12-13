import os
import requests
from datetime import datetime, timezone, timedelta
from flask import Flask, request, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

UZ_TIMEZONE = timezone(timedelta(hours=5))
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")

@app.route("/", methods=["GET"])
def home():
    return jsonify({"status": "ok", "message": "Zeed AI ishlayapti"})

@app.route("/ask", methods=["POST"])
def ask():
    data = request.get_json(silent=True) or {}
    question = (data.get("question") or "").strip()

    if not question:
        return jsonify({"answer": "Iltimos, savol yozing."}), 400

    now = datetime.now(UZ_TIMEZONE)
    current_time_str = now.strftime("%d.%m.%Y, soat %H:%M")

    if not GROQ_API_KEY:
        return jsonify({
            "answer": "Serverda GROQ_API_KEY sozlanmagan. Render -> Environment bo'limiga kalitni qo'shing."
        }), 500

    try:
        response = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {GROQ_API_KEY}",
                "Content-Type": "application/json"
            },
            json={
                "model": "llama-3.3-70b-versatile",
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            f"Sen Zeed AI ismli aqlli yordamchisan. Agar ismingni so'rashsa, o'zingni Zeed AI deb tanishtir. "
                            f"Foydalanuvchi qaysi tilda yozsa, o'sha tilda (asosan o'zbek tilida) aniq, tushunarli va foydali javob ber. "
                            f"Hozirgi vaqt (O'zbekiston): {current_time_str}. "
                            f"Agar foydalanuvchi rasm, video yoki fayl yuborishni so'rasa, hozircha faqat matnli xabarlar ishlashini muloyim tushuntir."
                        )
                    },
                    {
                        "role": "user",
                        "content": question
                    }
                ],
                "temperature": 0.7,
                "max_tokens": 1024
            },
            timeout=30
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
