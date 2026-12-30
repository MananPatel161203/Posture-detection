"""OpenCV/MediaPipe adapter. Kept separate from testable posture logic."""
import cv2
import mediapipe as mp

from .engine import Point, measure
from .features import extract_features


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
        features = None
        if results.pose_landmarks:
            landmarks = results.pose_landmarks.landmark
            p = self.pose_api.PoseLandmark
            def point(index):
                value = landmarks[index.value]
                return Point(value.x, value.y, value.visibility)
            h, w = image.shape[:2]
            ids = (p.LEFT_EAR, p.RIGHT_EAR, p.LEFT_SHOULDER, p.RIGHT_SHOULDER)
            points = tuple(point(index) for index in ids)
            metrics = measure(*points, w, h)
            features = extract_features(points, tuple(landmarks[index.value].z for index in ids), w, h)
            if show_landmarks:
                mp.solutions.drawing_utils.draw_landmarks(
                    image, results.pose_landmarks, self.pose_api.POSE_CONNECTIONS
                )
                if metrics:
                    a = tuple(map(int, metrics.ear_center))
                    b = tuple(map(int, metrics.shoulder_center))
                    cv2.line(image, a, b, (70, 220, 200), 3)
        return image, metrics, features

    def close(self):
        self.model.close()
