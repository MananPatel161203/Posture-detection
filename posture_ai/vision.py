"""OpenCV/MediaPipe adapter. Kept separate from testable posture logic."""
import cv2
import mediapipe as mp

from .engine import Point, measure


class PoseTracker:
    def __init__(self):
        self.pose_api = mp.solutions.pose
        self.model = self.pose_api.Pose(
            min_detection_confidence=.5, min_tracking_confidence=.5
        )

    def process(self, frame, show_landmarks=True):
        image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        image.flags.writeable = False
        results = self.model.process(image)
        image.flags.writeable = True
        metrics = None
        if results.pose_landmarks:
            landmarks = results.pose_landmarks.landmark
            p = self.pose_api.PoseLandmark
            def point(index):
                value = landmarks[index.value]
                return Point(value.x, value.y, value.visibility)
            h, w = image.shape[:2]
            metrics = measure(point(p.LEFT_EAR), point(p.RIGHT_EAR),
                              point(p.LEFT_SHOULDER), point(p.RIGHT_SHOULDER), w, h)
            if show_landmarks:
                mp.solutions.drawing_utils.draw_landmarks(
                    image, results.pose_landmarks, self.pose_api.POSE_CONNECTIONS
                )
                if metrics:
                    a = tuple(map(int, metrics.ear_center))
                    b = tuple(map(int, metrics.shoulder_center))
                    cv2.line(image, a, b, (70, 220, 200), 3)
        return image, metrics

    def close(self):
        self.model.close()
