import os
import requests
from datetime import datetime, timezone, timedelta
from flask import Flask, request, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

UZ_TIMEZONE = timezone(timedelta(hours=5))
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")

PREFERRED_TEXT_MODELS = [
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant",
    "gemma2-9b-it",
    "qwen/qwen3-32b",
    "deepseek-r1-distill-llama-70b",
]

PREFERRED_VISION_MODELS = [
    "meta-llama/llama-4-scout-17b-16e-instruct",
    "meta-llama/llama-4-maverick-17b-128e-instruct",
    "llama-3.2-11b-vision-preview",
    "llama-3.2-90b-vision-preview",
]


def get_available_groq_models():
    if not GROQ_API_KEY:
        return []
    try:
        r = requests.get(
            "https://api.groq.com/openai/v1/models",
            headers={"Authorization": f"Bearer {GROQ_API_KEY}"},
            timeout=15,
        )
        if r.status_code == 200:
            data = r.json().get("data") or []
            return [m.get("id") for m in data if m.get("id")]
    except Exception:
        pass
    return []


def pick_models(has_image: bool):
    available = get_available_groq_models()
    candidates = []

    if has_image:
        for m in PREFERRED_VISION_MODELS:
            if not available or m in available:
                candidates.append(m)
        for m in available:
            if ("vision" in m.lower() or "scout" in m.lower() or "maverick" in m.lower()) and m not in candidates:
                candidates.append(m)
        if not candidates:
            candidates = PREFERRED_VISION_MODELS[:]
    else:
        for m in PREFERRED_TEXT_MODELS:
            if not available or m in available:
                candidates.append(m)
        for m in available:
            if m not in candidates:
                candidates.append(m)
        if not candidates:
            candidates = PREFERRED_TEXT_MODELS[:]

    return candidates


@app.route("/", methods=["GET"])
def home():
    return jsonify({"status": "ok", "message": "Zeed AI ishlayapti"})


@app.route("/ask", methods=["POST"])
def ask():
    data = request.get_json(silent=True) or {}
    question = (data.get("question") or "").strip()
    image_data = data.get("image")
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

    for item in history[-6:]:
        role = "user" if item.get("role") == "user" else "assistant"
        txt = (item.get("text") or "").strip()
        if txt:
            messages.append({"role": role, "content": txt})

    full_question = question
    if file_text:
        trimmed_file = file_text[:12000]
        header = f"[Biriktirilgan fayl: {file_name}]\n```\n{trimmed_file}\n```\n\n"
        full_question = header + (question or "Ushbu faylni tahlil qilib tushuntirib ber.")

    if image_data:
        messages.append({
            "role": "user",
            "content": [
                {
                    "type": "text",
                    "text": full_question or "Ushbu rasmni batafsil tahlil qil va nima tasvirlanganini tushuntir."
                },
                {
                    "type": "image_url",
                    "image_url": {"url": image_data}
                }
            ]
        })
    else:
        messages.append({"role": "user", "content": full_question})

    model_candidates = pick_models(bool(image_data))
    last_error = "AI server xatosi"

    for model_name in model_candidates:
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
                    "temperature": 0.7,
                    "max_tokens": 1500
                },
                timeout=45
            )
            result = response.json()
            if response.status_code == 200 and result.get("choices"):
                answer = result["choices"][0]["message"]["content"].strip()
                return jsonify({"answer": answer})
            last_error = result.get("error", {}).get("message", f"Xato ({model_name})")
        except Exception as e:
            last_error = str(e)

    return jsonify({"answer": f"Xatolik: {last_error}"}), 500


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
