import tempfile
import os
import urllib.request
from flask import Flask, request, jsonify
from pdf_to_json import extract_tables

app = Flask(__name__)


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"status": "ok"})

@app.route("/extract", methods=["POST"])
def extract():
    # multipart form (curl)
    if request.files:
        file_obj = request.files.get("file") or next(iter(request.files.values()))
        data = file_obj.read()
        filename = file_obj.filename
    else:
        body = request.get_json(silent=True) or {}
        url = body.get("url") or body.get("data")
        if url and url.startswith("http"):
            # Make "Get a File" returns a URL
            with urllib.request.urlopen(url) as r:
                data = r.read()
            filename = url.split("/")[-1]
        else:
            data = request.get_data()
            filename = request.headers.get("X-Filename", "file.pdf")

    if not data:
        return jsonify({"error": "No file provided"}), 400
    if data[:4] != b"%PDF":
        return jsonify({"error": "File is not a valid PDF", "received": filename, "header": list(data[:4])}), 400

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        tmp.write(data)
        tmp_name = tmp.name
    try:
        tables = extract_tables(tmp_name)
    finally:
        os.unlink(tmp_name)

    if not tables:
        return jsonify({"error": "No tables found"}), 404

    all_records = [record for table in tables for record in table]
    return jsonify({"file": filename, "count": len(all_records), "records": all_records})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, threaded=True)
