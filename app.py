import os
import requests
from datetime import datetime, timezone, timedelta
from flask import Flask, request, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

UZ_TIMEZONE = timezone(timedelta(hours=5))
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
TAVILY_API_KEY = os.environ.get("TAVILY_API_KEY", "")

TEXT_MODELS = [
    "llama-3.3-70b-versatile",
    "meta-llama/llama-4-scout-17b-16e-instruct",
    "llama-3.1-8b-instant",
]

VISION_MODELS = [
    "meta-llama/llama-4-scout-17b-16e-instruct",
]


def web_search(query):
    if not TAVILY_API_KEY or not query:
        return ""
    try:
        res = requests.post(
            "https://api.tavily.com/search",
            json={
                "api_key": TAVILY_API_KEY,
                "query": query,
                "search_depth": "basic",
                "max_results": 4
            },
            timeout=10
        )
        if res.status_code != 200:
            return ""
        data = res.json()
        results = data.get("results") or []
        if not results:
            return ""
        snippets = []
        for r in results:
            title = r.get("title", "")
            content = r.get("content", "")
            url = r.get("url", "")
            snippets.append(f"- {title}: {content} ({url})")
        return "\n".join(snippets)
    except Exception:
        return ""


@app.route("/", methods=["GET"])
def home():
    return jsonify({
        "status": "ok",
        "service": "Zeed AI",
        "search_enabled": bool(TAVILY_API_KEY),
        "message": "Zeed AI ishlayapti"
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
        return jsonify({"answer": "Savol yozing yoki rasm, video yoki fayl biriktiring."}), 400

    if not GROQ_API_KEY:
        return jsonify({
            "answer": "Render -> Environment bo'limida GROQ_API_KEY sozlanmagan."
        }), 500

    now = datetime.now(UZ_TIMEZONE)
    weekdays_uz = ["Dushanba", "Seshanba", "Chorshanba", "Payshanba", "Juma", "Shanba", "Yakshanba"]
    weekday = weekdays_uz[now.weekday()]
    current_time_str = f"{now.strftime('%d.%m.%Y')} ({weekday}), soat {now.strftime('%H:%M')}"

    system_prompt = (
        f"Sen Zeed AI ismli aqlli, aniq va samimiy yordamchisan.\n"
        f"ASOSIY QOIDALAR:\n"
        f"1. Har doim tabiiy, ravon va aniq o'zbek tilida (lotin alifbosida) javob ber.\n"
        f"2. Kirish va yakuniy shablon gaplarini ('Albatta', 'Mana', 'Yordam berishdan mamnunman', 'Xulosa qilib aytganda') ishlatma — darhol asosiy javobdan boshla.\n"
        f"3. Agar senga jonli qidiruv natijalari berilgan bo'lsa, javobni birinchi navbatda o'sha natijalarga asoslanib yoz. Fakt, shaxs, sana yoki ma'lumot to'qima. Ishonching komil bo'lmasa, ochiq ayt.\n"
        f"4. Kod so'ralsa — ishlaydigan, toza va tushunarli kod ber; rasm, video yoki fayl biriktirilsa — ko'rinib turgan/berilgan ma'lumotga tayangan holda aniq javob ber.\n"
        f"5. Hozirgi aniq vaqt (O'zbekiston): {current_time_str}."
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
        header = f"[Fayl nomi: {file_name}]\n```\n{trimmed_file}\n```\n\n"
        full_question = header + (question or "Ushbu fayldagi mazmunni tahlil qilib, asosiy nuqtalarini tushuntir.")

    # Jonli web qidiruv (faqat matnli savollar uchun)
    if not image_data and question and len(question) >= 3:
        search_context = web_search(question)
        if search_context:
            full_question = (
                f"Quyidagi jonli internet qidiruv natijalariga asoslanib, savolga aniq javob ber:\n"
                f"{search_context}\n\n"
                f"Savol: {full_question}"
            )

    if image_data:
        messages.append({
            "role": "user",
            "content": [
                {
                    "type": "text",
                    "text": (full_question or "Ushbu tasvirda nima ko'rinib turganini aniq va batafsil ayt.") + "\n(Faqat o'zbek tilida, ortiqcha kirishsiz javob ber)"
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
            "content": f"{full_question}\n(Faqat o'zbek tilida, ortiqcha kirishsiz javob ber)"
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
                    "temperature": 0.25,
                    "max_tokens": 1500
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
