"""Listener: принимает кадры, считает скорость, запускает YOLO, отдаёт детекции."""
import os
import threading
import time

import cv2
import numpy as np
import rclpy
from cv_bridge import CvBridge
from rclpy.node import Node
from sensor_msgs.msg import CompressedImage, Image
from vision_msgs.msg import Detection2D, Detection2DArray, ObjectHypothesisWithPose

from video_talker import qos


class YoloListener(Node):
    def __init__(self):
        super().__init__("yolo_listener")
        self.bridge = CvBridge()
        self.model = None
        if os.getenv("YOLO", "1") == "1":
            from ultralytics import YOLO
            self.model = YOLO("/opt/models/yolo11n.pt")
        self.pub = self.create_publisher(Detection2DArray, "/video/detections", 10)
        self.create_subscription(Image, "/video/image_raw", self.on_raw, qos())
        self.create_subscription(CompressedImage, "/video/compressed", self.on_jpeg, qos())

        # YOLO работает в отдельном потоке и берёт только самый свежий кадр
        self.latest = None
        self.cond = threading.Condition()
        threading.Thread(target=self.worker, daemon=True).start()

        # запись размеченного видео: первые RECORD_SECONDS секунд
        self.record_seconds = float(os.getenv("RECORD_SECONDS", "30"))
        self.writer = None
        self.record_start = None
        self.written = 0
        self.record_done = False

        self.reset_stats()
        self.last_seq = None
        self.create_timer(5.0, self.report)

    def reset_stats(self):
        self.frames = self.bytes = self.lost = self.processed = 0
        self.latency = self.infer = 0.0
        self.t0 = time.monotonic()

    def on_raw(self, msg):
        self.receive(msg, lambda: self.bridge.imgmsg_to_cv2(msg, "bgr8"))

    def on_jpeg(self, msg):
        self.receive(msg, lambda: cv2.imdecode(np.frombuffer(msg.data, np.uint8), cv2.IMREAD_COLOR))

    def receive(self, msg, decode):
        seq = int(msg.header.frame_id)
        if self.last_seq is not None and seq > self.last_seq:
            self.lost += seq - self.last_seq - 1
        self.last_seq = seq
        self.frames += 1
        self.bytes += len(msg.data)
        stamp = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
        self.latency += self.get_clock().now().nanoseconds * 1e-9 - stamp
        with self.cond:
            self.latest = (msg.header, decode())
            self.cond.notify()

    def worker(self):
        last_save = 0.0
        while rclpy.ok():
            with self.cond:
                self.cond.wait_for(lambda: self.latest is not None)
                header, frame = self.latest
                self.latest = None
            out = Detection2DArray(header=header)
            if self.model is not None:
                start = time.monotonic()
                result = self.model(frame, verbose=False)[0]
                self.infer += time.monotonic() - start
                for box in result.boxes:
                    x, y, w, h = box.xywh[0].tolist()
                    det = Detection2D(header=header)
                    det.bbox.center.position.x = x
                    det.bbox.center.position.y = y
                    det.bbox.size_x = w
                    det.bbox.size_y = h
                    hyp = ObjectHypothesisWithPose()
                    hyp.hypothesis.class_id = result.names[int(box.cls)]
                    hyp.hypothesis.score = float(box.conf)
                    det.results.append(hyp)
                    out.detections.append(det)
                annotated = result.plot()
                self.record(annotated, header)
                if time.monotonic() - last_save > 2:
                    cv2.imwrite("/app/lab/out/listener_view.jpg", annotated)
                    last_save = time.monotonic()
            self.processed += 1
            self.pub.publish(out)

    def record(self, image, header):
        if self.record_done:
            return
        stamp = header.stamp.sec + header.stamp.nanosec * 1e-9
        if self.writer is None:
            h, w = image.shape[:2]
            self.writer = cv2.VideoWriter("/app/lab/out/result.mp4",
                                          cv2.VideoWriter_fourcc(*"mp4v"), 15.0, (w, h))
            self.record_start = stamp
            self.get_logger().info(f"Запись result.mp4 началась ({self.record_seconds:.0f} с)")
        elapsed = stamp - self.record_start
        # повторяем кадр, если YOLO пропустил часть: скорость видео остаётся реальной
        while self.written <= min(elapsed, self.record_seconds) * 15:
            self.writer.write(image)
            self.written += 1
        if elapsed >= self.record_seconds:
            self.writer.release()
            self.record_done = True
            self.get_logger().info("ГОТОВО: out/result.mp4")

    def report(self):
        if not self.frames:
            self.get_logger().info("Кадров нет")
            return
        dt = time.monotonic() - self.t0
        total = self.frames + self.lost
        self.get_logger().info(
            f"приём {self.frames / dt:.1f} FPS | {self.bytes * 8 / dt / 1e6:.2f} Мбит/с | "
            f"кадр {self.bytes / self.frames / 1024:.0f} КБ | потери {100 * self.lost / total:.1f}% | "
            f"задержка {1000 * self.latency / self.frames:.0f} мс | "
            f"обработано {self.processed / dt:.1f} FPS | "
            f"YOLO {1000 * self.infer / max(1, self.processed):.0f} мс")
        self.reset_stats()


def main():
    rclpy.init()
    try:
        rclpy.spin(YoloListener())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()