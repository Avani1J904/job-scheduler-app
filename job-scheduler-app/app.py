"""
app.py
-------
Flask REST API for the Job Scheduler.

Endpoints:
    GET    /api/health              -> {"status": "ok"}
    GET    /api/jobs                -> list of waiting jobs (priority order)
    GET    /api/jobs/next           -> peek at the next job (no removal)
    GET    /api/jobs/history        -> recently processed jobs
    POST   /api/jobs                -> add a job   {"name": str, "priority": int}
    POST   /api/jobs/process        -> process (pop) the next job
    PATCH  /api/jobs/<id>/priority  -> change priority  {"priority": int}

Run with:  python app.py   (serves on http://localhost:5000)
"""

from flask import Flask, jsonify, request

import database
from scheduler import JobScheduler, SchedulerError

app = Flask(__name__, static_folder=".", static_url_path="")

database.init_db()
scheduler = JobScheduler()


@app.after_request
def add_cors_headers(response):
    """
    Minimal hand-rolled CORS support (no flask-cors dependency needed).
    Lets the frontend, served from a different origin/port, call this API.
    """
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, PATCH, DELETE, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type"
    return response


@app.route("/api/<path:_any>", methods=["OPTIONS"])
def cors_preflight(_any):
    return "", 204


def error(message, status=400):
    return jsonify({"error": message}), status


@app.get("/")
def serve_frontend():
    return app.send_static_file("index.html")


@app.get("/api/health")
def health():
    return jsonify({"status": "ok"})


@app.get("/api/jobs")
def list_jobs():
    return jsonify(scheduler.waiting_jobs())


@app.get("/api/jobs/next")
def peek_job():
    try:
        return jsonify(scheduler.peek_next_job())
    except SchedulerError as e:
        return error(str(e), 404)


@app.get("/api/jobs/history")
def job_history():
    limit = request.args.get("limit", default=50, type=int)
    return jsonify(scheduler.history(limit))


@app.post("/api/jobs")
def add_job():
    data = request.get_json(silent=True) or {}
    name = data.get("name")
    priority = data.get("priority")
    try:
        priority = int(priority)
    except (TypeError, ValueError):
        return error("priority must be an integer between 1 and 10.")

    try:
        job = scheduler.add_job(name, priority)
    except SchedulerError as e:
        return error(str(e))
    return jsonify(job), 201


@app.post("/api/jobs/process")
def process_job():
    try:
        job = scheduler.process_next_job()
    except SchedulerError as e:
        return error(str(e), 404)
    return jsonify(job)


@app.patch("/api/jobs/<int:job_id>/priority")
def modify_priority(job_id):
    data = request.get_json(silent=True) or {}
    try:
        new_priority = int(data.get("priority"))
    except (TypeError, ValueError):
        return error("priority must be an integer between 1 and 10.")

    try:
        job = scheduler.modify_priority(job_id, new_priority)
    except SchedulerError as e:
        return error(str(e), 404)
    return jsonify(job)


if __name__ == "__main__":
    app.run(debug=True, port=5000, use_reloader=False)