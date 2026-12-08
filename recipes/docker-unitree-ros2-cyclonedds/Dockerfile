# Official ROS 2 Humble (`rmw_cyclonedds_cpp` wrapper + `cyclonedds` 0.10.x library) local dev container template
# Build from repository root:
#   docker compose -f recipes/docker-unitree-ros2-cyclonedds/docker-compose.yml build
# Note: uses official mutable base tags for convenience in local labs; for bit-reproducible CI/production
# builds, pin both `FROM ...@sha256:<digest>` and apt package versions in your lab fork.
FROM python:3.12-slim AS cli-wheel-builder

ENV PYTHONDONTWRITEBYTECODE=1
WORKDIR /opt/guma-unitree-devkit
COPY pyproject.toml MANIFEST.in README.md README_zh.md LICENSE NOTICE SECURITY.md COMMERCIAL_LICENSE.md ./
COPY src ./src/
RUN python3 -m pip install --no-cache-dir setuptools==84.2.1 wheel==0.48.0 \
    && python3 -m pip wheel --no-cache-dir --no-build-isolation --no-deps --wheel-dir /wheels .

FROM ros:humble-ros-base

ENV DEBIAN_FRONTEND=noninteractive \
    RMW_IMPLEMENTATION=rmw_cyclonedds_cpp \
    CYCLONEDDS_URI=file:///etc/cyclonedds/cyclonedds.xml \
    PYTHONDONTWRITEBYTECODE=1

RUN apt-get update && apt-get install -y --no-install-recommends \
        ros-humble-rmw-cyclonedds-cpp \
        python3-pip \
        iproute2 \
        iputils-ping \
        git \
    && rm -rf /var/lib/apt/lists/*

# Install the prebuilt pure-Python guma-unitree-devkit wheel offline (no Jammy setuptools>=68 conflict)
COPY --from=cli-wheel-builder /wheels /tmp/wheels
RUN python3 -m pip install --no-cache-dir --no-index --find-links /tmp/wheels --no-deps guma-unitree-devkit \
    && rm -rf /tmp/wheels \
    && guma --version

# Non-root lab developer user
RUN useradd -m -s /bin/bash unitree && mkdir -p /workspace /etc/cyclonedds && chown -R unitree:unitree /workspace
USER unitree
WORKDIR /workspace

CMD ["/bin/bash", "-lc", "source /opt/ros/humble/setup.bash && guma doctor --dds-xml /etc/cyclonedds/cyclonedds.xml --strict && exec bash"]
