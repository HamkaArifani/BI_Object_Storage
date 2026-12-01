import os
from dotenv import load_dotenv
from flask import Flask, request, redirect, render_template_string
import boto3

load_dotenv()

app = Flask(__name__)

ENDPOINT_URL = os.getenv("RUSTFS_ENDPOINT")
ACCESS_KEY = os.getenv("RUSTFS_USER")
SECRET_KEY = os.getenv("RUSTFS_PASS")
BUCKET_NAME = os.getenv("RUSTFS_BUCKET")

s3 = boto3.client(
    "s3",
    endpoint_url=ENDPOINT_URL,
    aws_access_key_id=ACCESS_KEY,
    aws_secret_access_key=SECRET_KEY,
    region_name="us-east-1"
)

HTML_PAGE = """
<!DOCTYPE html>
<html>
<head>
    <title>Simple Image Storage</title>
</head>
<body style="font-family: sans-serif; padding: 20px;">
    <h2>Upload Gambar</h2>
    <form method="POST" action="/upload" enctype="multipart/form-data">
        <input type="file" name="file" accept="image/*" required><br>
        <button type="submit">Upload</button>
    </form>

    <hr style="margin: 24px 0;">

    <h2>Daftar Gambar</h2>
    {% if images %}
        <div style="display: flex; flex-wrap: wrap; gap: 16px;">
            {% for img in images %}
                <div style="border: 1px solid #ccc; padding: 8px;">
                    <img src="{{ img.url }}" style="max-width: 200px; display: block; margin-bottom: 6px;">
                    <small>{{ img.name }}</small>
                </div>
            {% endfor %}
        </div>
    {% else %}
        <p>Belum ada gambar.</p>
    {% endif %}
</body>
</html>
"""

@app.route("/")
def index():
    response = s3.list_objects_v2(Bucket=BUCKET_NAME)
    images = []

    if "Contents" in response:
        for item in response["Contents"]:
            key = item["Key"]
            url = s3.generate_presigned_url(
                "get_object",
                Params={"Bucket": BUCKET_NAME, "Key": key},
                ExpiresIn=3600
            )
            images.append({"name": key, "url": url})

    return render_template_string(HTML_PAGE, images=images)

@app.route("/upload", methods=["POST"])
def upload():
    file = request.files.get("file")
    if file and file.filename:
        s3.upload_fileobj(
            file,
            BUCKET_NAME,
            file.filename,
            ExtraArgs={"ContentType": file.content_type}
        )
    return redirect("/")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)