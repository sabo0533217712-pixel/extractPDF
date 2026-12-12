import tempfile
import os
import urllib.request
from flask import Flask, request, jsonify
from pdf_to_json import extract_tables, extract_checks, _is_checks_pdf
import pymupdf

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
        raw = request.get_data()
        # try JSON first, then raw URL string
        body = request.get_json(silent=True) or {}
        url = body.get("url") or body.get("data")
        if not url:
            raw_str = raw.decode("utf-8", errors="ignore").strip()
            if raw_str.startswith("http"):
                url = raw_str
        if url:
            with urllib.request.urlopen(url) as r:
                data = r.read()
            filename = url.split("/")[-1].split("?")[0]
        else:
            data = raw
            filename = request.headers.get("X-Filename", "file.pdf")

    if not data:
        return jsonify({"error": "No file provided"}), 400
    if data[:4] != b"%PDF":
        return jsonify({"error": "File is not a valid PDF", "received": filename, "header": list(data[:4])}), 400

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        tmp.write(data)
        tmp_name = tmp.name
    try:
        doc = pymupdf.open(tmp_name)
        first_words = doc[0].get_text("words") if doc.page_count else []
        doc.close()
        if _is_checks_pdf(first_words):
            records = extract_checks(tmp_name)
            return jsonify({"file": filename, "type": "שיקים", "count": len(records), "records": records})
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
