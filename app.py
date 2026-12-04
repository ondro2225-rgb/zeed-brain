from flask import Flask, request, jsonify
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

@app.route("/ask", methods=["POST"])
def ask():
    data = request.get_json(silent=True) or {}
    question = (data.get("question") or "").strip()

    if not question:
        return jsonify({"answer": "Savol yozmadingiz."}), 400

    return jsonify({
        "answer": f"Zeed Brain server javobi: '{question}' qabul qilindi."
    })

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
