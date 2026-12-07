# The Cloud Run job that makes films (docs/CLOUD_RUN.md): paperwing/job.py with everything a Paperwing run needs
# (ffmpeg and Skia for the export, Paperwing's fonts). Built from the repository root, with Dockerfile.dockerignore
# beside it, by .github/workflows/cloud-run.yml: docker build -f cloudrun/Dockerfile .
FROM python:3.12-slim

RUN apt-get update -q && apt-get install -y -q --no-install-recommends ffmpeg libegl1 libgl1 libfontconfig1 \
    && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir requests pillow numpy opencv-python-headless skia-python

# Paperwing's web fonts, fetched once into the image (paperwing/fonts.py would fetch them on the first export)
ENV PAPERWING_FONTS=/opt/paperwing/fonts
COPY paperwing/fonts.py /tmp/fonts.py
RUN python -c "import importlib.util as u; s = u.spec_from_file_location('f', '/tmp/fonts.py'); \
m = u.module_from_spec(s); s.loader.exec_module(m); [m.font_path(f) for f in m.FILES]" && rm /tmp/fonts.py

WORKDIR /app
COPY . .
ARG COMMIT=""
ENV PAPERWING_COMMIT=$COMMIT PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
# Only the entrypoint is fixed: a run's inputs come as environment overrides (paperwing/cloudrun.py)
ENTRYPOINT ["python", "-m", "paperwing.job"]
