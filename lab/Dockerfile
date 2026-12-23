# Ubuntu 22.04 (jammy) + ROS 2 Humble
FROM ros:humble-ros-base-jammy

RUN apt-get update && apt-get install -y --no-install-recommends \
    iproute2 iputils-ping libgl1 libglib2.0-0 python3-pip \
    ros-humble-cv-bridge ros-humble-vision-msgs \
    ros-humble-demo-nodes-cpp ros-humble-demo-nodes-py \
    ros-humble-rmw-cyclonedds-cpp \
    && rm -rf /var/lib/apt/lists/*

# PyTorch без CUDA (GPU не нужен). numpy<2 обязателен для cv_bridge из Humble.
RUN pip3 install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/cpu
RUN pip3 install --no-cache-dir ultralytics "numpy<2" "opencv-python<4.11"

# Веса скачиваются при сборке, чтобы не зависеть от интернета при запуске
WORKDIR /opt/models
RUN python3 -c "from ultralytics import YOLO; YOLO('yolo11n.pt')"

COPY scripts/ /app/scripts/
ENV PYTHONUNBUFFERED=1 \
    RMW_IMPLEMENTATION=rmw_cyclonedds_cpp \
    CYCLONEDDS_URI=file:///tmp/cyclonedds.xml
WORKDIR /app/lab
