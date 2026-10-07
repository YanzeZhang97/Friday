FROM nvidia/cuda:12.1.1-base-ubuntu22.04@sha256:457a4076c56025f51217bff647ca631c7880ad3dbf546b03728ba98297ebbc22

ENV DEBIAN_FRONTEND=noninteractive \
    PATH=/opt/venv/bin:$PATH \
    NVIDIA_DRIVER_CAPABILITIES=compute,utility,graphics \
    MS_ASSET_DIR=/assets \
    PYTHONUNBUFFERED=1
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 python3-venv ca-certificates git ffmpeg \
    libvulkan1 vulkan-tools libglvnd0 libgl1 libglx0 libegl1 \
    libglib2.0-0 libxext6 libxrender1 libsm6 libx11-6 libxcb1 \
    && rm -rf /var/lib/apt/lists/*
RUN python3 -m venv /opt/venv && pip install --no-cache-dir pip==25.0.1
COPY docker/sim/requirements.txt /opt/sim/requirements.txt
COPY docker/sim/constraints.txt /opt/sim/constraints.txt
RUN pip install --no-cache-dir torch==2.5.1+cu121 --index-url https://download.pytorch.org/whl/cu121 -c /opt/sim/constraints.txt \
    && pip install --no-cache-dir -r /opt/sim/requirements.txt -c /opt/sim/constraints.txt \
    && pip check \
    && pip freeze --all > /opt/sim/installed-packages.txt \
    && dpkg-query -W > /opt/sim/system-packages.txt
COPY docker/sim/install_physx.py /opt/sim/install_physx.py
RUN python /opt/sim/install_physx.py
COPY docker/sim/nvidia_icd.json /usr/share/vulkan/icd.d/nvidia_icd.json
COPY docker/sim/entrypoint.sh /usr/local/bin/sim-entrypoint
RUN chmod 755 /usr/local/bin/sim-entrypoint
WORKDIR /workspace/sim
ENTRYPOINT ["sim-entrypoint"]
CMD ["sleep", "infinity"]
