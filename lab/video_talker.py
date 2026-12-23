"""Talker: публикует кадры видео и принимает детекции от listener."""
import os
import time
from pathlib import Path

import cv2
import rclpy
from cv_bridge import CvBridge
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy
from sensor_msgs.msg import CompressedImage, Image
from vision_msgs.msg import Detection2DArray


def qos():
    reliable = os.getenv("QOS", "reliable") == "reliable"
    return QoSProfile(depth=1, reliability=ReliabilityPolicy.RELIABLE if reliable
                      else ReliabilityPolicy.BEST_EFFORT)


class VideoTalker(Node):
    def __init__(self):
        super().__init__("video_talker")
        self.mode = os.getenv("MODE", "jpeg")  # raw | jpeg
        self.quality = int(os.getenv("JPEG_QUALITY", "80"))
        self.size = (int(os.getenv("WIDTH", "640")), int(os.getenv("HEIGHT", "480")))
        fps = float(os.getenv("FPS", "15"))

        video = Path("/app/lab/media/video.mp4")
        if video.exists():
            self.cap, self.still = cv2.VideoCapture(str(video)), None
        else:  # нет видео: повторяем тестовую картинку из ultralytics
            from ultralytics.utils import ASSETS
            self.cap, self.still = None, cv2.imread(str(ASSETS / "bus.jpg"))

        self.bridge = CvBridge()
        if self.mode == "raw":
            self.pub = self.create_publisher(Image, "/video/image_raw", qos())
        else:
            self.pub = self.create_publisher(CompressedImage, "/video/compressed", qos())
        self.create_subscription(Detection2DArray, "/video/detections", self.on_detections, 10)

        self.seq = 0
        self.sent = {}  # seq -> кадр, чтобы нарисовать на нём рамки
        self.rtt = []
        self.last_log = time.monotonic()
        self.create_timer(1.0 / fps, self.tick)

    def read_frame(self):
        if self.cap is None:
            return cv2.resize(self.still, self.size)
        ok, frame = self.cap.read()
        if not ok:  # зацикливаем видео
            self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            ok, frame = self.cap.read()
        if not ok:
            raise RuntimeError("Не удалось прочитать media/video.mp4")
        return cv2.resize(frame, self.size)

    def tick(self):
        if self.pub.get_subscription_count() == 0:
            self.get_logger().info("Жду listener...", throttle_duration_sec=3.0)
            return
        frame = self.read_frame()
        self.seq += 1
        if self.mode == "raw":
            msg = self.bridge.cv2_to_imgmsg(frame, encoding="bgr8")
        else:
            ok, data = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, self.quality])
            if not ok:
                return
            msg = CompressedImage(format="jpeg", data=data.tobytes())
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = str(self.seq)
        self.sent[self.seq] = frame
        self.sent.pop(self.seq - 60, None)
        self.pub.publish(msg)

    def on_detections(self, msg):
        stamp = msg.header.stamp.sec + msg.header.stamp.nanosec * 1e-9
        # обе отметки времени по часам talker, поэтому RTT верен и между разными ПК
        self.rtt.append((self.get_clock().now().nanoseconds * 1e-9 - stamp) * 1000)
        frame = self.sent.pop(int(msg.header.frame_id), None)
        if time.monotonic() - self.last_log < 2:
            return
        self.last_log = time.monotonic()
        found = []
        for det in msg.detections:
            hyp, box = det.results[0].hypothesis, det.bbox
            x, y = box.center.position.x, box.center.position.y
            p1 = (int(x - box.size_x / 2), int(y - box.size_y / 2))
            p2 = (int(x + box.size_x / 2), int(y + box.size_y / 2))
            found.append(f"{hyp.class_id} {hyp.score:.2f} {p1}-{p2}")
            if frame is not None:
                cv2.rectangle(frame, p1, p2, (0, 255, 0), 2)
                cv2.putText(frame, f"{hyp.class_id} {hyp.score:.2f}", (p1[0], max(15, p1[1] - 5)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
        if frame is not None:
            cv2.imwrite("/app/lab/out/talker_view.jpg", frame)
        self.get_logger().info(f"RTT {sum(self.rtt) / len(self.rtt):.0f} мс; "
                               f"кадр {msg.header.frame_id}: {found}")
        self.rtt.clear()


def main():
    rclpy.init()
    try:
        rclpy.spin(VideoTalker())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
