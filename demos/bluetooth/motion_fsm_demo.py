#!/usr/bin/env python3
"""
Motion Control FSM Demo with Bluetooth Integration
Implements forward-backward motion control with CV and ultrasonic stopping.
"""

import pyrealsense2 as rs
import numpy as np
import cv2
import time
import sys
import argparse

from core import MotionFSM, FSMSignal, FSMState, print_signal, print_state
from core.bt_server import BTServer


class MotionFSMDemo:
    """Demo integrating Motion FSM with camera and BT control."""
    
    def __init__(self,
                 lower_object_hsv=(10, 50, 50),
                 upper_object_hsv=(30, 255, 255),
                 lower_barrier_hsv=(0, 0, 180),
                 upper_barrier_hsv=(180, 60, 255),
                 threshold_cm=28.0,
                 min_contour_area=500,
                 bt_server=None):
        """
        Initialize demo.
        
        Args:
            lower_object_hsv: Lower HSV bounds for object detection
            upper_object_hsv: Upper HSV bounds for object detection
            lower_barrier_hsv: Lower HSV bounds for white barrier detection
            upper_barrier_hsv: Upper HSV bounds for white barrier detection
            threshold_cm: Target rod length (cm) at which we PAUSE motion
            min_contour_area: Minimum contour area
            bt_server: Optional BT server for remote control
        """
        self.lower_object_hsv = np.array(lower_object_hsv)
        self.upper_object_hsv = np.array(upper_object_hsv)
        self.lower_barrier_hsv = np.array(lower_barrier_hsv)
        self.upper_barrier_hsv = np.array(upper_barrier_hsv)
        self.min_contour_area = min_contour_area
        
        # Create FSM with callback for outgoing signals
        self.fsm = MotionFSM(
            threshold_cm=threshold_cm,
            signal_callback=self._send_signal_callback
        )
        
        # BT server
        self.bt_server = bt_server
        self.bt_enabled = bt_server is not None
        
        # History for smoothing
        self.length_history = []
        self.history_size = 5
        
    def _send_signal_callback(self, signal: FSMSignal):
        """
        Callback for FSM to send signals externally.
        
        Args:
            signal: Signal to send (expected: RESUME / PAUSE)
        """
        if self.bt_enabled and self.bt_server:
            self.bt_server.send_signal(signal)
    
    def segment_object(self, color_image):
        """Segment object from background."""
        hsv = cv2.cvtColor(color_image, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, self.lower_object_hsv, self.upper_object_hsv)
        
        kernel = np.ones((2, 2), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=1)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=1)
        
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        if not contours:
            return mask, None
        
        largest_contour = max(contours, key=cv2.contourArea)
        area = cv2.contourArea(largest_contour)
        perimeter = cv2.arcLength(largest_contour, True)
        
        if area >= self.min_contour_area or perimeter > 200:
            return mask, largest_contour
        
        return mask, None
    
    def segment_barrier(self, color_image):
        """
        Segment the white barrier (reference plate) from the image.
        
        Returns:
            (mask, largest_contour) for the barrier.
        """
        hsv = cv2.cvtColor(color_image, cv2.COLOR_BGR2HSV)
        
        # White barrier: low saturation, high value
        mask = cv2.inRange(hsv, self.lower_barrier_hsv, self.upper_barrier_hsv)
        
        # Clean up noise while preserving sharp edges
        kernel = np.ones((3, 3), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=1)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=1)
        
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            return mask, None
        
        largest_contour = max(contours, key=cv2.contourArea)
        return mask, largest_contour
    
    def find_endpoints(self, contour):
        """Find two endpoints of object."""
        epsilon = 0.005 * cv2.arcLength(contour, True)
        simplified = cv2.approxPolyDP(contour, epsilon, False)
        hull = cv2.convexHull(simplified)
        points = hull.reshape(-1, 2).astype(np.float32)
        
        max_dist = 0
        best_p1_idx, best_p2_idx = 0, 0
        
        for i in range(len(points)):
            for j in range(i + 1, len(points)):
                dist_sq = np.sum((points[i] - points[j]) ** 2)
                if dist_sq > max_dist:
                    max_dist = dist_sq
                    best_p1_idx, best_p2_idx = i, j
        
        endpoint1 = tuple(points[best_p1_idx].astype(int))
        endpoint2 = tuple(points[best_p2_idx].astype(int))
        
        return endpoint1, endpoint2
    
    def find_barrier_relative_endpoints(self, object_contour, barrier_contour):
        """
        Find endpoints that measure distance from the barrier face to the free tip.
        
        Strategy:
          1. Estimate the barrier's inner (object-facing) x-coordinate as the
             right-most x of the barrier contour.
          2. On the object contour, choose:
               - base_point: closest point to that barrier x on the object side
               - tip_point: farthest point from that barrier x.
        """
        # Barrier inner edge: right-most x of barrier contour.
        # The protruding object may extend either to the LEFT or to the RIGHT
        # of this edge depending on how the rig is mounted, so we auto-detect
        # which side has more object points.
        barrier_points = barrier_contour.reshape(-1, 2)
        barrier_x = np.max(barrier_points[:, 0])
        
        # Use convex hull of object for robustness
        hull = cv2.convexHull(object_contour)
        obj_points = hull.reshape(-1, 2)

        # Split points by side relative to barrier edge
        right_side = []  # x > barrier_x
        left_side = []   # x < barrier_x
        for p in obj_points:
            x, y = int(p[0]), int(p[1])
            dx = x - barrier_x
            if dx > 0:
                right_side.append((x, y, dx))
            elif dx < 0:
                left_side.append((x, y, -dx))  # store positive distance

        # Choose the side with more points as the "object side"
        if len(right_side) >= len(left_side) and len(right_side) > 0:
            side_points = right_side
        elif len(left_side) > 0:
            side_points = left_side
        else:
            # No clear side: fall back to generic endpoints
            return self.find_endpoints(object_contour)

        base_point = None
        tip_point = None
        min_dist = None
        max_dist = None

        for x, y, d in side_points:
            if (min_dist is None) or (d < min_dist):
                min_dist = d
                base_point = (x, y)
            if (max_dist is None) or (d > max_dist):
                max_dist = d
                tip_point = (x, y)
        
        # Fallback: if something went wrong, use generic endpoints
        if base_point is None or tip_point is None:
            return self.find_endpoints(object_contour)
        
        return base_point, tip_point

    def find_rod_from_barrier(self, color_image, barrier_contour):
        """
        Detect the rod length purely geometrically relative to the barrier,
        without relying on rod color.

        Strategy (camera view assumption: rod emerges roughly horizontally
        from the barrier):
          1. Find the inner (object-facing) vertical edge of the barrier
             (right-most x of the barrier contour).
          2. Take a horizontal band centered on the barrier's vertical center.
          3. Run edge detection in this band and look for the farthest edge
             pixel away from the barrier edge.
          4. Measure from the barrier edge to that farthest edge pixel.
        """
        if barrier_contour is None:
            return None, None

        gray = cv2.cvtColor(color_image, cv2.COLOR_BGR2GRAY)

        # Barrier geometry (we assume the rod exits roughly horizontally
        # from the right side of this plate, *below* the top wiring harness).
        barrier_points = barrier_contour.reshape(-1, 2)
        barrier_x = int(np.max(barrier_points[:, 0]))
        barrier_y_min = int(np.min(barrier_points[:, 1]))
        barrier_y_max = int(np.max(barrier_points[:, 1]))
        barrier_y_center = (barrier_y_min + barrier_y_max) // 2

        h, w = gray.shape

        # We only search in a band slightly *below* the barrier centre to
        # avoid the top wires and focus on the rod that comes out of the hole.
        band_height = 40
        vertical_offset_down = 20
        y1 = max(0, barrier_y_center + vertical_offset_down)
        y2 = min(h - 1, y1 + band_height)

        x_start = min(max(barrier_x + 1, 0), w - 1)
        if x_start >= w:
            return None, None

        roi = gray[y1:y2, x_start:w]
        if roi.size == 0:
            return None, None

        # Edge detection in the band
        edges = cv2.Canny(roi, 50, 150)

        # First, try to find a near-horizontal line using Hough transform
        lines = cv2.HoughLinesP(
            edges,
            rho=1,
            theta=np.pi / 180,
            threshold=30,
            minLineLength=40,
            maxLineGap=10,
        )

        candidate_tip = None

        if lines is not None:
            max_dx = 0
            for line in lines:
                x1_l, y1_l, x2_l, y2_l = line[0]
                # Convert to global coordinates
                gx1 = x_start + x1_l
                gy1 = y1 + y1_l
                gx2 = x_start + x2_l
                gy2 = y1 + y2_l

                # Keep only near-horizontal segments
                if abs(gy2 - gy1) > 20:
                    continue

                # Ensure segment starts near the barrier and extends outward
                dx1 = gx1 - barrier_x
                dx2 = gx2 - barrier_x
                if dx1 < 0 and dx2 < 0:
                    continue

                # Take the endpoint farthest from the barrier on this segment
                if dx1 >= dx2:
                    far_x, far_y = gx1, gy1
                    dx_far = dx1
                else:
                    far_x, far_y = gx2, gy2
                    dx_far = dx2

                if dx_far > max_dx:
                    max_dx = dx_far
                    candidate_tip = (far_x, far_y)

        # If Hough failed, fall back to farthest Canny edge pixel
        if candidate_tip is None:
            coords = np.column_stack(np.where(edges > 0))
            if coords.size == 0:
                # No clear rod edges detected
                return None, None

            max_col_idx = np.argmax(coords[:, 1])
            tip_col = int(coords[max_col_idx, 1])
            tip_row = int(coords[max_col_idx, 0])
            candidate_tip = (x_start + tip_col, y1 + tip_row)

        tip_x, tip_y = candidate_tip

        # Base point: on the barrier edge at the same y as the detected tip
        base_x = barrier_x
        base_y = tip_y

        return (base_x, base_y), (tip_x, tip_y)
    
    def measure_length_real(self, endpoint1, endpoint2, depth_frame, contour=None):
        """Calculate real-world length in meters."""
        depth_image = np.asanyarray(depth_frame.get_data())
        depth_scale = depth_frame.get_units()
        
        if contour is not None:
            mask = np.zeros(depth_image.shape, dtype=np.uint8)
            cv2.drawContours(mask, [contour], -1, 255, -1)
            valid_depths = depth_image[mask > 0]
            valid_depths = valid_depths[valid_depths > 0].astype(np.float32) * depth_scale
        else:
            depth1 = depth_frame.get_distance(endpoint1[0], endpoint1[1])
            depth2 = depth_frame.get_distance(endpoint2[0], endpoint2[1])
            if depth1 <= 0 or depth2 <= 0:
                return None
            valid_depths = np.array([depth1, depth2])
        
        if len(valid_depths) == 0:
            return None
        
        avg_depth = np.median(valid_depths)
        if avg_depth <= 0:
            return None
        
        intrinsics = depth_frame.profile.as_video_stream_profile().intrinsics
        pixel_length = np.linalg.norm(np.array(endpoint1) - np.array(endpoint2))
        fx = intrinsics.fx
        
        length_meters = pixel_length * avg_depth / fx
        return length_meters
    
    def update_length(self, length_cm):
        """Update length with smoothing."""
        if length_cm is not None:
            self.length_history.append(length_cm)
            if len(self.length_history) > self.history_size:
                self.length_history.pop(0)
            smoothed_length = np.median(self.length_history)
            self.fsm.update_length(smoothed_length)
    
    def draw_visualization(self, image, contour, endpoint1, endpoint2):
        """Draw FSM state and measurements."""
        result = image.copy()
        font = cv2.FONT_HERSHEY_SIMPLEX
        
        # Draw contour
        if contour is not None:
            cv2.drawContours(result, [contour], -1, (0, 255, 0), 2)

        # Draw endpoints / measurement line (even if we don't have a contour)
        if endpoint1 and endpoint2:
            cv2.circle(result, endpoint1, 10, (255, 0, 0), -1)
            cv2.circle(result, endpoint2, 10, (255, 0, 0), -1)
            cv2.line(result, endpoint1, endpoint2, (0, 0, 255), 3)
        
        # Draw status panel
        panel_height = 280
        panel_width = 420
        overlay = result.copy()
        cv2.rectangle(overlay, (10, 10), (panel_width + 10, panel_height + 10), 
                     (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.7, result, 0.3, 0, result)
        
        # State colors
        state_colors = {
            FSMState.STP_FOR: (180, 180, 180),   # Gray
            FSMState.FOR: (0, 255, 0),           # Green
            FSMState.STP_BACK: (0, 165, 255),    # Orange
            FSMState.BACK: (255, 165, 0)         # Blue
        }
        state_color = state_colors.get(self.fsm.state, (255, 255, 255))
        
        status = self.fsm.get_status()
        y_offset = 40
        
        # State
        cv2.putText(result, f"STATE: {status['state']}", (20, y_offset),
                   font, 0.8, state_color, 2)
        y_offset += 40
        
        # Length
        cv2.putText(result, f"LENGTH: {status['current_length_cm']:.2f} cm", 
                   (20, y_offset), font, 0.7, (255, 255, 255), 2)
        y_offset += 35
        
        # Max length
        cv2.putText(result, f"MAX: {status['max_length_cm']:.2f} cm",
                   (20, y_offset), font, 0.6, (200, 200, 200), 1)
        y_offset += 30
        
        # Threshold
        cv2.putText(result, f"THRESHOLD: {status['threshold_cm']:.2f} cm",
                   (20, y_offset), font, 0.6, (200, 200, 200), 1)
        y_offset += 30
        
        # Cycles
        cv2.putText(result, f"CYCLES: {status['cycle_count']}",
                   (20, y_offset), font, 0.6, (200, 200, 200), 1)
        y_offset += 30
        
        # BT status
        if self.bt_enabled:
            bt_status = "CONNECTED" if (self.bt_server and self.bt_server.is_connected()) else "WAITING"
            bt_color = (0, 255, 0) if bt_status == "CONNECTED" else (0, 165, 255)
            cv2.putText(result, f"BT: {bt_status}", (20, y_offset),
                       font, 0.6, bt_color, 1)
            y_offset += 30
        
        # Progress bar for FOR state
        if self.fsm.state == FSMState.FOR:
            bar_x, bar_y = 20, 220
            bar_width, bar_height = 380, 25
            
            cv2.rectangle(result, (bar_x, bar_y), (bar_x + bar_width, bar_y + bar_height),
                         (100, 100, 100), -1)
            
            progress = min(status['current_length_cm'] / status['threshold_cm'], 1.0)
            progress_width = int(bar_width * progress)
            progress_color = (0, 255, 0) if progress < 1.0 else (0, 0, 255)
            cv2.rectangle(result, (bar_x, bar_y), (bar_x + progress_width, bar_y + bar_height),
                         progress_color, -1)
            
            cv2.rectangle(result, (bar_x, bar_y), (bar_x + bar_width, bar_y + bar_height),
                         (255, 255, 255), 2)
        
        return result


def setup_camera():
    """Set up RealSense camera."""
    pipeline = rs.pipeline()
    config = rs.config()
    config.enable_stream(rs.stream.depth, 640, 480, rs.format.z16, 30)
    config.enable_stream(rs.stream.color, 640, 480, rs.format.bgr8, 30)
    align_to = rs.align(rs.stream.color)
    return pipeline, config, align_to


def main():
    """Main function."""
    parser = argparse.ArgumentParser(description='Motion FSM Demo with BT Control')
    parser.add_argument('--no-bt', action='store_true', help='Disable Bluetooth control')
    parser.add_argument('--threshold', type=float, default=28.0, help='Length threshold in cm')
    args = parser.parse_args()
    
    print("=" * 70)
    print("MOTION CONTROL FSM DEMO")
    print("=" * 70)
    
    # Setup BT server
    bt_server = None
    if not args.no_bt:
        print("\n[Setup] Starting BT server...")
        bt_server = BTServer(host='0.0.0.0', port=8888, device_id="VM_FSM_002")
        if bt_server.start():
            print("[Setup] ✓ BT server started")
        else:
            print("[Setup] ✗ BT server failed to start")
            bt_server = None
    
    # Create demo
    demo = MotionFSMDemo(
        threshold_cm=args.threshold,
        bt_server=bt_server
    )
    
    # Register BT callback
    if bt_server:
        bt_server.set_signal_callback(demo.fsm.handle_signal)
    
    # Print state diagram
    print(demo.fsm.get_state_diagram())
    
    # Setup camera
    print("\n[Setup] Starting camera...")
    pipeline, config, align = setup_camera()
    pipeline.start(config)
    print("[Setup] ✓ Camera started")
    
    print("\n" + "=" * 70)
    print("READY!")
    print("=" * 70)
    print("\nControls:")
    print("  'q' - Quit")
    print("  's' - Show status")
    print("  ' ' - Print state diagram")
    
    if bt_server:
        print("\nWaiting for BT client to send START_FORWARD signal...")
    print()
    
    try:
        cv2.namedWindow('Motion FSM Demo', cv2.WINDOW_AUTOSIZE)
        cv2.namedWindow('Object Mask', cv2.WINDOW_AUTOSIZE)
        
        while True:
            frames = pipeline.wait_for_frames()
            original_color_frame = frames.get_color_frame()
            aligned_frames = align.process(frames)
            depth_frame = aligned_frames.get_depth_frame()
            
            if not depth_frame or not original_color_frame:
                continue
            
            color_image = np.asanyarray(original_color_frame.get_data())
            
            # Segment object (for visualization only) and barrier
            mask, object_contour = demo.segment_object(color_image)
            _, barrier_contour = demo.segment_barrier(color_image)
            
            # Measure rod length (from barrier face to rod tip), independent of rod color
            endpoint1, endpoint2, length_cm = None, None, None

            contour_for_depth = None  # we may pass an object contour for depth averaging

            if barrier_contour is not None:
                # Primary: rod detection based on edges relative to barrier
                endpoint1, endpoint2 = demo.find_rod_from_barrier(color_image, barrier_contour)
            
            # Fallbacks if rod detection failed
            if (endpoint1 is None or endpoint2 is None) and object_contour is not None:
                if barrier_contour is not None:
                    # Use barrier-relative endpoints on the colored object as before
                    endpoint1, endpoint2 = demo.find_barrier_relative_endpoints(
                        object_contour, barrier_contour
                    )
                else:
                    # Last resort: full object extent
                    endpoint1, endpoint2 = demo.find_endpoints(object_contour)
                contour_for_depth = object_contour

            if endpoint1 is not None and endpoint2 is not None:
                length_m = demo.measure_length_real(endpoint1, endpoint2, depth_frame, contour_for_depth)
                if length_m is not None:
                    length_cm = length_m * 100
            
            # Update FSM
            demo.update_length(length_cm)
            demo.fsm.check_threshold()  # Will emit PAUSE via BT when threshold reached
            
            # Draw
            result_image = demo.draw_visualization(color_image, object_contour, endpoint1, endpoint2)
            
            # Display
            cv2.imshow('Motion FSM Demo', result_image)
            cv2.imshow('Object Mask', mask)
            
            # Handle keyboard
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                print("\n[Main] Quitting...")
                break
            elif key == ord('s'):
                demo.fsm.print_status()
            elif key == ord(' '):
                print(demo.fsm.get_state_diagram())
    
    except KeyboardInterrupt:
        print("\n[Main] Interrupted by user")
    finally:
        print("[Main] Cleaning up...")
        if bt_server:
            bt_server.stop()
        pipeline.stop()
        cv2.destroyAllWindows()
        print("[Main] Done!")


if __name__ == "__main__":
    main()
