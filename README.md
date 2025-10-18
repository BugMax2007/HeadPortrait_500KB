# 图片压缩工具 / Image Compression Tool

中文和英文说明，便于在 GitHub 上快速了解与启动项目。

## 项目简介 (Chinese)

- ⭐ 使用 Python 编写的图片压缩工具，可将单张照片压缩到指定大小（默认 500 KB）。
- 🧠 采用 JPEG 质量二分搜索与可选缩放，兼顾清晰度与体积；支持自动锐化补偿。
- 🌐 提供 Flask Web 前端，可直接在浏览器里上传图片、查看压缩结果并下载。
- 🧰 依赖精简：仅需 `Pillow` 和 `Flask`。

## 快速开始

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install Pillow Flask
```

### 命令行压缩

```bash
python compress_image.py 输入图片 [输出图片] --target-kb 500
```

- `--min-quality`：JPEG 最低质量 (默认 20)。
- `--scale-step` 与 `--min-scale`：控制缩放比例，处理质量不足时的宽高调整。
- `--no-sharpen`：如果不希望缩小后自动锐化，可添加此参数。

### Web 前端

```bash
source .venv/bin/activate
python app.py
# 或 FLASK_APP=app:create_app flask run
```

浏览器访问终端输出的地址（默认 http://127.0.0.1:5000），上传图片即可获得压缩后的下载链接。

> 小贴士：Web 模式会把上传原图放在 `uploads/`，压缩结果放在 `static/compressed/`。部署前请记得清理或挂载临时目录。

## 开发与部署建议

- 若用于生产，建议将 `app.create_app()` 部署到 WSGI/ASGI 服务器（如 Gunicorn、uWSGI），并配置持久化存储或定时清理上传目录。
- 可以根据需求扩展：
  - 支持批量上传；
  - 添加压缩前后对比预览；
  - 增加更细致的质量/尺寸限制。

---

## Overview (English)

- ⭐ Python-based photo compressor that targets a maximum size of 500 KB (customisable).
- 🧠 Balances quality and size via JPEG quality binary search, optional downscaling, and sharpening.
- 🌐 Ships with a Flask-powered web UI for drag-and-drop uploads and result downloads.
- 🧰 Minimal dependencies: `Pillow` and `Flask`.

## Quick Start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install Pillow Flask
```

### CLI Usage

```bash
python compress_image.py INPUT [OUTPUT] --target-kb 500
```

- `--min-quality`: lower bound for JPEG quality (default 20).
- `--scale-step` & `--min-scale`: control how aggressively the tool resizes when quality alone is insufficient.
- `--no-sharpen`: disable the post-resize unsharp mask.

### Web UI

```bash
source .venv/bin/activate
python app.py
# or FLASK_APP=app:create_app flask run
```

Open the displayed URL (defaults to http://127.0.0.1:5000). Upload an image to receive the compressed download link.

> Heads-up: the web workflow stores originals in `uploads/` and compressed files under `static/compressed/`. Configure cleanup or storage policies before production use.

## Development Notes

- For deployment, run `create_app()` behind a WSGI/ASGI server (Gunicorn, uWSGI, etc.) and manage upload directories carefully.
- Potential enhancements:
  - batch processing support,
  - visual before/after comparison,
  - configurable caps for dimensions or quality presets.

