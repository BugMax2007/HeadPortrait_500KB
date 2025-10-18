#!/usr/bin/env python3
"""Simple Flask web app for compressing images to a target size."""

from __future__ import annotations

import secrets
from pathlib import Path
from typing import Optional

from flask import Flask, flash, render_template, request, send_from_directory, url_for
from werkzeug.utils import secure_filename

from compress_image import compress_image_file

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
OUTPUT_DIR = BASE_DIR / "static" / "compressed"

ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "bmp", "gif", "webp", "tiff"}

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["SECRET_KEY"] = secrets.token_hex(16)

    @app.route("/", methods=["GET", "POST"])
    def index():
        result: Optional[dict] = None
        form_values = {
            "target_kb": 500,
            "min_quality": 20,
            "scale_step": 0.9,
            "min_scale": 0.3,
            "sharpen": True,
        }
        if request.method == "POST":
            file = request.files.get("image")
            target_kb = _parse_int(request.form.get("target_kb"), fallback=500)
            min_quality = _parse_int(request.form.get("min_quality"), fallback=20)
            scale_step = _parse_float(request.form.get("scale_step"), fallback=0.9)
            min_scale = _parse_float(request.form.get("min_scale"), fallback=0.3)
            sharpen = request.form.get("sharpen") == "on"

            form_values.update(
                {
                    "target_kb": target_kb,
                    "min_quality": min_quality,
                    "scale_step": scale_step,
                    "min_scale": min_scale,
                    "sharpen": sharpen,
                }
            )

            if target_kb <= 0:
                flash("目标大小必须大于 0 KB。")
            elif file is None or file.filename == "":
                flash("请选择一张图片。")
            else:
                filename = secure_filename(file.filename)
                extension = Path(filename).suffix.lower()
                if extension.startswith("."):
                    extension = extension[1:]

                if extension not in ALLOWED_EXTENSIONS:
                    flash("不支持的图片格式。请上传 jpg/jpeg/png/gif/webp 等常见图片。")
                else:
                    token = secrets.token_hex(8)
                    upload_name = f"{Path(filename).stem or 'upload'}_{token}.{extension}"
                    upload_path = UPLOAD_DIR / upload_name
                    file.save(upload_path)

                    output_name = f"{Path(filename).stem or 'compressed'}_{token}.jpg"
                    output_path = OUTPUT_DIR / output_name

                    try:
                        result = compress_image_file(
                            input_path=upload_path,
                            output_path=output_path,
                            target_kb=target_kb,
                            min_quality=min_quality,
                            scale_step=scale_step,
                            min_scale=min_scale,
                            sharpen=sharpen,
                        )
                    except Exception as exc:  # pragma: no cover - surface error
                        flash(str(exc))
                        upload_path.unlink(missing_ok=True)
                    else:
                        download_url = url_for("download_file", filename=output_name)
                        result = {
                            **result,
                            "download_url": download_url,
                            "target_kb": target_kb,
                            "output_name": output_name,
                        }

        return render_template("index.html", result=result, form=form_values)

    @app.route("/download/<path:filename>")
    def download_file(filename: str):
        return send_from_directory(OUTPUT_DIR, filename, as_attachment=True)

    return app


def _parse_int(value: Optional[str], fallback: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return fallback


def _parse_float(value: Optional[str], fallback: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return fallback


if __name__ == "__main__":
    create_app().run(debug=True)
