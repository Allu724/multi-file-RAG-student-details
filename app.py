from flask import Flask, jsonify, render_template, request

from chatbot import STUDENTS, answer_question


app = Flask(__name__)


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/api/chat")
def chat():
    payload = request.get_json(silent=True)
    message = payload.get("message", "") if payload else ""
    message = str(message).strip()

    if not message:
        return jsonify({
            "status": "error",
            "answer": "Please enter a question.",
        }), 400

    if len(message) > 500:
        return jsonify({
            "status": "error",
            "answer": "Please keep your question under 500 characters.",
        }), 400

    answer = answer_question(message)
    if answer is None:
        return jsonify({
            "status": "ok",
            "answer": "Goodbye.",
        })

    return jsonify({
        "status": "ok",
        "answer": answer,
        "source_student_count": len(STUDENTS),
    })


@app.get("/api/health")
def health():
    return jsonify({
        "status": "ok",
        "datasets": 2,
        "student_count": len(STUDENTS),
    })


if __name__ == "__main__":
    app.run(debug=True)
