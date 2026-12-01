import os
import uuid
import boto3
from dotenv import load_dotenv
from flask import Flask, request, redirect, render_template
from sqlalchemy import create_engine, Column, Integer, String, DateTime, func
from sqlalchemy.orm import declarative_base, sessionmaker


load_dotenv()

engine = create_engine("sqlite:///./metadata.db", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class ImageMetadata(Base):
    __tablename__ = "images"
    id = Column(Integer, primary_key=True, index=True)
    object_key = Column(String, unique=True, index=True)
    original_name = Column(String)
    title = Column(String, index=True)
    tags = Column(String, index=True)
    description = Column(String)
    uploaded_at = Column(DateTime, default=func.now())

Base.metadata.create_all(bind=engine)

ENDPOINT_URL = os.getenv("RUSTFS_ENDPOINT")
ACCESS_KEY = os.getenv("RUSTFS_USER")
SECRET_KEY = os.getenv("RUSTFS_PASS")
BUCKET_NAME = os.getenv("RUSTFS_BUCKET")

s3_client = boto3.client(
    "s3",
    endpoint_url=ENDPOINT_URL,
    aws_access_key_id=ACCESS_KEY,
    aws_secret_access_key=SECRET_KEY,
    region_name="us-east-1"
)

app = Flask(__name__, template_folder='.')

@app.route("/")
def index():
    query = request.args.get("q", "").strip()
    db = SessionLocal()
    try:
        if query:
            search_term = f"%{query}%"
            results = db.query(ImageMetadata).filter(
                (ImageMetadata.title.ilike(search_term)) |
                (ImageMetadata.tags.ilike(search_term)) |
                (ImageMetadata.description.ilike(search_term))
            ).order_by(ImageMetadata.id.desc()).all()
        else:
            results = db.query(ImageMetadata).order_by(ImageMetadata.id.desc()).all()

        images = []
        for img in results:
            url = s3_client.generate_presigned_url(
                "get_object",
                Params={"Bucket": BUCKET_NAME, "Key": img.object_key},
                ExpiresIn=3600
            )
            images.append({
                "id": img.id,
                "title": img.title,
                "original_name": img.original_name,
                "object_key": img.object_key,
                "tags": img.tags,
                "description": img.description,
                "uploaded_at": img.uploaded_at.strftime("%d %b %Y, %H:%M") if img.uploaded_at else "-",
                "url": url
            })

        return render_template("index.html", images=images, query=query)
    finally:
        db.close()

@app.route("/upload", methods=["POST"])
def upload():
    file = request.files.get("file")
    title = request.form.get("title")
    tags = request.form.get("tags", "")
    description = request.form.get("description", "")

    if file and file.filename:
        ext = file.filename.split(".")[-1]
        object_key = f"{uuid.uuid4()}.{ext}"

        s3_client.upload_fileobj(
            file,
            BUCKET_NAME,
            object_key,
            ExtraArgs={"ContentType": file.content_type}
        )

        db = SessionLocal()
        try:
            db_image = ImageMetadata(
                object_key=object_key,
                original_name=file.filename,
                title=title,
                tags=tags,
                description=description
            )
            db.add(db_image)
            db.commit()
        finally:
            db.close()

    return redirect("/")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)