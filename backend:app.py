from flask import Flask, request, jsonify
from flask_cors import CORS
from pymongo import MongoClient
from bson import ObjectId
from datetime import datetime
import os

app = Flask(__name__)
CORS(app)

# MongoDB connection
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
client = MongoClient(MONGO_URI)
db = client["taskmanager"]
tasks_col = db["tasks"]

def serialize(doc):
    doc["_id"] = str(doc["_id"])
    return doc

# GET /tasks
@app.route("/tasks", methods=["GET"])
def get_tasks():
    status = request.args.get("status")
    query = {"status": status} if status else {}
    tasks = [serialize(t) for t in tasks_col.find(query).sort("created_at", -1)]
    return jsonify(tasks), 200

# POST /tasks
@app.route("/tasks", methods=["POST"])
def create_task():
    data = request.get_json()
    if not data or not data.get("title", "").strip():
        return jsonify({"error": "Title is required"}), 400
    task = {
        "title":       data["title"].strip(),
        "description": data.get("description", "").strip(),
        "status":      data.get("status", "pending"),
        "priority":    data.get("priority", "medium"),
        "due_date":    data.get("due_date"),
        "created_at":  datetime.utcnow().isoformat(),
        "updated_at":  datetime.utcnow().isoformat(),
    }
    result = tasks_col.insert_one(task)
    task["_id"] = str(result.inserted_id)
    return jsonify(task), 201

# GET /tasks/<id>
@app.route("/tasks/<task_id>", methods=["GET"])
def get_task(task_id):
    try:
        task = tasks_col.find_one({"_id": ObjectId(task_id)})
    except Exception:
        return jsonify({"error": "Invalid ID"}), 400
    if not task:
        return jsonify({"error": "Task not found"}), 404
    return jsonify(serialize(task)), 200

# PUT /tasks/<id>
@app.route("/tasks/<task_id>", methods=["PUT"])
def update_task(task_id):
    try:
        oid = ObjectId(task_id)
    except Exception:
        return jsonify({"error": "Invalid ID"}), 400
    data = request.get_json()
    allowed = {"title", "description", "status", "priority", "due_date"}
    updates = {k: v for k, v in data.items() if k in allowed}
    if not updates:
        return jsonify({"error": "Nothing to update"}), 400
    updates["updated_at"] = datetime.utcnow().isoformat()
    result = tasks_col.update_one({"_id": oid}, {"$set": updates})
    if result.matched_count == 0:
        return jsonify({"error": "Task not found"}), 404
    task = tasks_col.find_one({"_id": oid})
    return jsonify(serialize(task)), 200

# DELETE /tasks/<id>
@app.route("/tasks/<task_id>", methods=["DELETE"])
def delete_task(task_id):
    try:
        oid = ObjectId(task_id)
    except Exception:
        return jsonify({"error": "Invalid ID"}), 400
    result = tasks_col.delete_one({"_id": oid})
    if result.deleted_count == 0:
        return jsonify({"error": "Task not found"}), 404
    return jsonify({"message": "Task deleted"}), 200

# GET /stats
@app.route("/stats", methods=["GET"])
def get_stats():
    pipeline = [{"$group": {"_id": "$status", "count": {"$sum": 1}}}]
    counts = {r["_id"]: r["count"] for r in tasks_col.aggregate(pipeline)}
    return jsonify({
        "total":       tasks_col.count_documents({}),
        "pending":     counts.get("pending", 0),
        "in_progress": counts.get("in_progress", 0),
        "done":        counts.get("done", 0),
    }), 200

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001, debug=True)