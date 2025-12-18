#!/usr/bin/env python3
import pyrealsense2 as rs
import numpy as np
import cv2
import time
from core import MotionFSM, FSMSignal, FSMState
from core.bt_server import BTServer

class MotionFSMDemo:
    def __init__(self, threshold_cm=28.0, bt_server=None):
        # HSV for white barrier remains useful for the reference point
        self.lower_barrier_hsv = np.array([0, 0, 180])
        self.upper_barrier_hsv = np.array([180, 60, 255])
        
        self.fsm = MotionFSM(threshold_cm=threshold_cm, signal_callback=self._send_signal_callback)
        self.bt_server = bt_server
        self.bt_enabled = bt_server is not None
        self.length_history = []
        self.history_size = 5

    def _send_signal_callback(self, signal):
        if self.bt_enabled and self.bt_server:
            self.bt_server.send_signal(signal)

    def segment_barrier(self, color_image):
        """Finds the white reference plate."""
        hsv = cv2.cvtColor(color_image, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, self.lower_barrier_hsv, self.upper_barrier_hsv)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours: return None
        return max(contours, key=cv2.contourArea)

    def find_rod_geometrically(self, color_image, barrier_contour):
        """
        Detects the rod by looking for horizontal lines emerging from 
        the barrier's right edge.
        """
        if barrier_contour is None:
            return None, None

        # 1. Determine the 'Zero' point (the barrier's right edge)
        barrier_points = barrier_contour.reshape(-1, 2)
        barrier_right_x = int(np.max(barrier_points[:, 0]))
        y_min, y_max = np.min(barrier_points[:, 1]), np.max(barrier_points[:, 1])
        barrier_center_y = int((y_min + y_max) / 2)

        # 2. Define ROI (A horizontal band where the rod is expected)
        h, w = color_image.shape[:2]
        band_half_height = 30
        roi_y1 = max(0, barrier_center_y - band_half_height)
        roi_y2 = min(h, barrier_center_y + band_half_height)
        
        # We look from the barrier edge to the right edge of the frame
        roi = color_image[roi_y1:roi_y2, barrier_right_x:w]
        if roi.size == 0: return None, None

        # 3. Edge Detection
        gray_roi = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        blurred = cv2.GaussianBlur(gray_roi, (5, 5), 0)
        edges = cv2.Canny(blurred, 50, 150)

        # 4. Find Lines (Hough Transform)
        # We look for lines at least 50 pixels long
        lines = cv2.HoughLinesP(edges, 1, np.pi/180, threshold=40, 
                                minLineLength=50, maxLineGap=15)

        if lines is None:
            return None, None

        furthest_x = 0
        best_line_y = 0

        for line in lines:
            x1, y1, x2, y2 = line[0]
            # Check if line is roughly horizontal
            if abs(y1 - y2) < 15:
                current_max_x = max(x1, x2)
                if current_max_x > furthest_x:
                    furthest_x = current_max_x
                    best_line_y = (y1 + y2) // 2

        # 5. Convert ROI coordinates back to Global Image coordinates
        tip_x = barrier_right_x + furthest_x
        tip_y = roi_y1 + best_line_y
        
        base_point = (barrier_right_x, tip_y)
        tip_point = (tip_x, tip_y)

        return base_point, tip_point

    def measure_length_real(self, p1, p2, depth_frame):
        """Calculates real-world distance in meters using depth data."""
        depth_scale = depth_frame.get_units()
        
        # Sample depth at the tip and base to handle perspective
        d1 = depth_frame.get_distance(p1[0], p1[1])
        d2 = depth_frame.get_distance(p2[0], p2[1])
        
        if d1 <= 0 or d2 <= 0: return None
        avg_depth = (d1 + d2) / 2

        intrinsics = depth_frame.profile.as_video_stream_profile().intrinsics
        pixel_dist = np.linalg.norm(np.array(p1) - np.array(p2))
        
        # Physical Length = (Pixel Width * Depth) / Focal Length
        length_m = (pixel_dist * avg_depth) / intrinsics.fx
        return length_m

    def update_fsm(self, length_cm):
        if length_cm is not None:
            self.length_history.append(length_cm)
            if len(self.length_history) > self.history_size:
                self.length_history.pop(0)
            smoothed = np.median(self.length_history)
            self.fsm.update_length(smoothed)
            self.fsm.check_threshold()

    def draw(self, image, p1, p2):
        res = image.copy()
        if p1 and p2:
            cv2.line(res, p1, p2, (0, 255, 0), 3)
            cv2.circle(res, p1, 5, (255, 0, 0), -1)
            cv2.circle(res, p2, 8, (0, 0, 255), -1)
        
        status = self.fsm.get_status()
        cv2.putText(res, f"State: {status['state']}", (20, 40), 2, 0.8, (255, 255, 255), 2)
        cv2.putText(res, f"Rod: {status['current_length_cm']:.1f}cm", (20, 80), 2, 0.8, (0, 255, 0), 2)
        return res

def main():
    pipeline = rs.pipeline()
    config = rs.config()
    config.enable_stream(rs.stream.depth, 640, 480, rs.format.z16, 30)
    config.enable_stream(rs.stream.color, 640, 480, rs.format.bgr8, 30)
    align = rs.align(rs.stream.color)
    pipeline.start(config)

    demo = MotionFSMDemo(threshold_cm=28.0)

    try:
        while True:
            frames = pipeline.wait_for_frames()
            aligned_frames = align.process(frames)
            depth_f = aligned_frames.get_depth_frame()
            color_f = aligned_frames.get_color_frame()
            if not depth_f or not color_f: continue

            img = np.asanyarray(color_f.get_data())
            
            # 1. Find Barrier
            barrier = demo.segment_barrier(img)
            
            # 2. Find Rod geometrically (Ignore color)
            p1, p2 = demo.find_rod_geometrically(img, barrier)
            
            # 3. Calculate Physics
            len_cm = None
            if p1 and p2:
                len_m = demo.measure_length_real(p1, p2, depth_f)
                if len_m: len_cm = len_m * 100
            
            demo.update_fsm(len_cm)
            
            # 4. Display
            viz = demo.draw(img, p1, p2)
            cv2.imshow("Rod Measurement (Geometric)", viz)
            if cv2.waitKey(1) & 0xFF == ord('q'): break
    finally:
        pipeline.stop()
        cv2.destroyAllWindows()

if __name__ == "__main__":
    main()