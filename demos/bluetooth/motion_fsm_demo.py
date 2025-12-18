#!/usr/bin/env python3
"""
Motion Control FSM - Geometric Rod Measurement
Measures rod length based on geometry relative to the barrier, 
restoring full Bluetooth and FSM state communication.
"""

import pyrealsense2 as rs
import numpy as np
import cv2
import argparse

from core import MotionFSM, FSMSignal, FSMState
from core.bt_server import BTServer

class MotionFSMDemo:
    def __init__(self, threshold_cm=28.0, bt_server=None):
        # Barrier detection remains HSV-based as it is a reliable reference
        self.lower_barrier_hsv = np.array([0, 0, 180])
        self.upper_barrier_hsv = np.array([180, 60, 255])
        
        # Restore FSM with Bluetooth callback
        self.fsm = MotionFSM(
            threshold_cm=threshold_cm,
            signal_callback=self._send_signal_callback
        )
        self.bt_server = bt_server
        self.bt_enabled = bt_server is not None
        
        # Smoothing history
        self.length_history = []
        self.history_size = 5

    def _send_signal_callback(self, signal: FSMSignal):
        """Restores communication to the Bluetooth client."""
        if self.bt_enabled and self.bt_server:
            self.bt_server.send_signal(signal)

    def segment_barrier(self, color_image):
        """Finds the white barrier to establish the rod's 'zero' point."""
        hsv = cv2.cvtColor(color_image, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, self.lower_barrier_hsv, self.upper_barrier_hsv)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            return None
        return max(contours, key=cv2.contourArea)

    def find_rod_geometrically(self, color_image, barrier_contour):
        """Detects the rod tip by searching for horizontal edges exiting the barrier."""
        if barrier_contour is None:
            return None, None

        # 1. Locate the exit point on the barrier
        barrier_points = barrier_contour.reshape(-1, 2)
        barrier_right_x = int(np.max(barrier_points[:, 0]))
        y_min, y_max = np.min(barrier_points[:, 1]), np.max(barrier_points[:, 1])
        center_y = (y_min + y_max) // 2

        # 2. Define a scanning ROI to ignore background noise
        h, w = color_image.shape[:2]
        roi_half_h = 35 
        y1, y2 = max(0, center_y - roi_half_h), min(h, center_y + roi_half_h)
        
        # Only look from the barrier edge to the right
        roi = color_image[y1:y2, barrier_right_x:w]
        if roi.size == 0: return None, None

        # 3. Edge detection & Line detection (Color agnostic)
        gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, 50, 150)
        lines = cv2.HoughLinesP(edges, 1, np.pi/180, 40, minLineLength=30, maxLineGap=10)

        if lines is None:
            return None, None

        # Find the endpoint furthest to the right
        max_x_offset = 0
        best_y_offset = roi_half_h
        for line in lines:
            x1, y1_l, x2, y2_l = line[0]
            if abs(y1_l - y2_l) < 20: # Keep horizontal-ish lines
                cur_max = max(x1, x2)
                if cur_max > max_x_offset:
                    max_x_offset = cur_max
                    best_y_offset = (y1_l + y2_l) // 2

        base_pt = (barrier_right_x, y1 + best_y_offset)
        tip_pt = (barrier_right_x + max_x_offset, y1 + best_y_offset)
        return base_pt, tip_pt

    def measure_real_length(self, p1, p2, depth_frame):
        """Calculates 3D length using camera intrinsics and depth data."""
        intrinsics = depth_frame.profile.as_video_stream_profile().intrinsics
        
        # Sample depth at both points for accuracy
        d1 = depth_frame.get_distance(p1[0], p1[1])
        d2 = depth_frame.get_distance(p2[0], p2[1])
        
        if d1 <= 0 or d2 <= 0: return None
        avg_depth = (d1 + d2) / 2.0
        
        pixel_dist = np.linalg.norm(np.array(p1) - np.array(p2))
        length_m = (pixel_dist * avg_depth) / intrinsics.fx
        return length_m * 100.0 # Return cm

    def update_system(self, length_cm):
        """Updates smoothing and triggers FSM state transitions/BT signals."""
        if length_cm is not None:
            self.length_history.append(length_cm)
            if len(self.length_history) > self.history_size:
                self.length_history.pop(0)
            
            smoothed = np.median(self.length_history)
            self.fsm.update_length(smoothed)
            self.fsm.check_threshold()

    def draw_ui(self, canvas, p1, p2):
        """Restores the visual feedback for State and Measurement."""
        if p1 and p2:
            cv2.line(canvas, p1, p2, (0, 255, 0), 3)
            cv2.circle(canvas, p1, 5, (255, 0, 0), -1)
            cv2.circle(canvas, p2, 8, (0, 0, 255), -1)

        status = self.fsm.get_status()
        # Overlay State Info
        cv2.putText(canvas, f"STATE: {status['state']}", (20, 50), 2, 0.8, (255, 255, 0), 2)
        cv2.putText(canvas, f"ROD: {status['current_length_cm']:.2f} cm", (20, 90), 2, 0.7, (0, 255, 0), 2)
        return canvas

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--threshold', type=float, default=28.0)
    args = parser.parse_args()

    # Initialize Bluetooth Server
    bt = BTServer(host='0.0.0.0', port=8888, device_id="ROD_MEASURE_01")
    bt.start()

    demo = MotionFSMDemo(threshold_cm=args.threshold, bt_server=bt)
    bt.set_signal_callback(demo.fsm.handle_signal)

    # Camera Setup
    pipeline = rs.pipeline()
    config = rs.config()
    config.enable_stream(rs.stream.depth, 640, 480, rs.format.z16, 30)
    config.enable_stream(rs.stream.color, 640, 480, rs.format.bgr8, 30)
    align = rs.align(rs.stream.color)
    pipeline.start(config)

    try:
        while True:
            frames = pipeline.wait_for_frames()
            aligned = align.process(frames)
            depth_f = aligned.get_depth_frame()
            color_f = aligned.get_color_frame()
            if not depth_f or not color_f: continue

            img = np.asanyarray(color_f.get_data())
            barrier = demo.segment_barrier(img)
            p1, p2 = demo.find_rod_geometrically(img, barrier)

            length_cm = None
            if p1 and p2:
                length_cm = demo.measure_real_length(p1, p2, depth_f)
            
            demo.update_system(length_cm)
            
            # Show Visuals
            display = demo.draw_ui(img, p1, p2)
            cv2.imshow("Geometric Measurement & BT Control", display)
            
            if cv2.waitKey(1) & 0xFF == ord('q'): break
    finally:
        bt.stop()
        pipeline.stop()
        cv2.destroyAllWindows()

if __name__ == "__main__":
    main()