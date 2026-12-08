import os
from flask import Flask, request, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

@app.route("/", methods=["GET"])
def home():
    return jsonify({"status": "ok", "message": "Zeed Brain ishlayapti"})

@app.route("/ask", methods=["POST"])
def ask():
    data = request.get_json(silent=True) or {}
    question = (data.get("question") or "").strip()

    if not question:
        return jsonify({"answer": "Iltimos, savol yozing."}), 400

    q = question.lower()

    if "salom" in q or "assalom" in q:
        answer = "Va alaykum assalom! Men Zeed Brain. Qanday yordam bera olaman?"
    elif "isming" in q or "kimsan" in q:
        answer = "Mening ismim Zeed Brain — siz yaratgan sun'iy intellekt yordamchiman."
    elif "qalaysan" in q or "qandaysan" in q or "yaxshimisan" in q:
        answer = "Rahmat, zo'rman! O'zingiz qalaysiz?"
    else:
        answer = f"Siz so'radingiz: «{question}». Hozircha men bazaviy rejimdaman, lekin tez orada yanada aqlliroq bo'laman!"

    return jsonify({"answer": answer})

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
