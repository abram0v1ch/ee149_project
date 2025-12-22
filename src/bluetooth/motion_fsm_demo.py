#!/usr/bin/env python3
"""
Motion Control FSM Demo with Bluetooth Integration
Implements forward-backward motion control with CV and ultrasonic stopping.
Modified to measure rod length from barrier edge using geometry, not color.
"""

import pyrealsense2 as rs
import numpy as np
import cv2
import time
import sys
import argparse
from scipy.ndimage import uniform_filter1d

from .core import MotionFSM, FSMSignal, FSMState, print_signal, print_state
from .core.bt_server import BTServer


class MotionFSMDemo:
    """Demo integrating Motion FSM with camera and BT control."""
    
    def __init__(self,
                 lower_barrier_hsv=(0, 0, 180),
                 upper_barrier_hsv=(180, 60, 255),
                 threshold_cm=8.2,
                 bt_server=None):
        """
        Initialize demo.
        
        Args:
            lower_barrier_hsv: Lower HSV bounds for white barrier detection
            upper_barrier_hsv: Upper HSV bounds for white barrier detection
            threshold_cm: Target rod length (cm) at which we PAUSE motion
            bt_server: Optional BT server for remote control
        """
        self.lower_barrier_hsv = np.array(lower_barrier_hsv)
        self.upper_barrier_hsv = np.array(upper_barrier_hsv)
        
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

    def find_rod_from_barrier(self, color_image, barrier_contour, depth_frame, debug=False):
        """
        Detect the rod length using a hybrid approach:
        - Use depth data to confirm rod presence and general direction
        - Use spatial search to find the actual rod extent
        
        Strategy:
          1. Find barrier edge
          2. Determine rod side (left/right)
          3. Sample depths in a corridor to build a depth map
          4. Find the farthest point that is significantly closer than background
          5. This point is the rod end
          
        Returns:
            (base_point, tip_point) or (None, None) if rod not detected
        """
        if barrier_contour is None:
            return None, None

        depth_image = np.asanyarray(depth_frame.get_data())
        depth_scale = depth_frame.get_units()
        h, w = depth_image.shape

        # Barrier geometry
        barrier_points = barrier_contour.reshape(-1, 2)
        barrier_x_min = int(np.min(barrier_points[:, 0]))
        barrier_x_max = int(np.max(barrier_points[:, 0]))
        barrier_y_min = int(np.min(barrier_points[:, 1]))
        barrier_y_max = int(np.max(barrier_points[:, 1]))
        barrier_y_center = (barrier_y_min + barrier_y_max) // 2

        # Determine rod side by checking which side has closer objects
        search_width = 50
        corridor_height = 40
        
        y_top = max(0, barrier_y_center - corridor_height // 2)
        y_bottom = min(h, barrier_y_center + corridor_height // 2)
        
        # Check left side
        x_left_start = max(0, barrier_x_min - search_width)
        x_left_end = barrier_x_min
        left_roi_depth = depth_image[y_top:y_bottom, x_left_start:x_left_end]
        left_valid = left_roi_depth[left_roi_depth > 0]
        left_median = np.median(left_valid) if len(left_valid) > 10 else 999
        
        # Check right side
        x_right_start = barrier_x_max
        x_right_end = min(w, barrier_x_max + search_width)
        right_roi_depth = depth_image[y_top:y_bottom, x_right_start:x_right_end]
        right_valid = right_roi_depth[right_roi_depth > 0]
        right_median = np.median(right_valid) if len(right_valid) > 10 else 999
        
        # Rod side has smaller median depth (closer to camera)
        if left_median < right_median:
            # Rod is on LEFT
            barrier_edge_x = barrier_x_min
            search_start_x = barrier_x_min - 10
            search_direction = -1
        else:
            # Rod is on RIGHT
            barrier_edge_x = barrier_x_max
            search_start_x = barrier_x_max + 10
            search_direction = 1

        # Define search parameters
        y_search = barrier_y_center
        corridor_half_height = 25
        max_search_distance = 400
        
        # Get background depth (sample far from barrier)
        bg_sample_x = barrier_edge_x + search_direction * 300
        bg_sample_x = max(0, min(w - 1, bg_sample_x))
        bg_depths = []
        for dy in range(-20, 21, 5):
            y_bg = max(0, min(h - 1, y_search + dy))
            d = depth_frame.get_distance(bg_sample_x, y_bg)
            if d > 0:
                bg_depths.append(d)
        
        background_depth = np.median(bg_depths) if len(bg_depths) > 0 else 2.0
        
        # Search for rod end: find farthest point that is significantly closer than background
        rod_depth_threshold = background_depth * 0.85  # Rod should be at least 15% closer
        
        farthest_rod_x = barrier_edge_x
        farthest_rod_distance = 0
        
        # Scan outward from barrier
        scan_step = 3
        if search_direction == 1:  # Right
            x_range = range(search_start_x, min(w - 1, search_start_x + max_search_distance), scan_step)
        else:  # Left
            x_range = range(search_start_x, max(0, search_start_x - max_search_distance), -scan_step)
        
        for x in x_range:
            # Check depth in a vertical window at this x position
            close_points = 0
            total_points = 0
            
            for dy in range(-corridor_half_height, corridor_half_height, 3):
                y = y_search + dy
                if 0 <= y < h:
                    d = depth_frame.get_distance(x, y)
                    if d > 0:
                        total_points += 1
                        # Check if this point is part of the rod (closer than background)
                        if d < rod_depth_threshold:
                            close_points += 1
            
            # If majority of points at this x are "close" (part of rod), update farthest
            if total_points > 0 and close_points / total_points > 0.3:  # At least 30% of points are close
                distance_from_barrier = abs(x - barrier_edge_x)
                if distance_from_barrier > farthest_rod_distance:
                    farthest_rod_distance = distance_from_barrier
                    farthest_rod_x = x

        # If we found a rod extension
        if farthest_rod_distance > 10:  # At least 10 pixels from barrier
            tip_x = farthest_rod_x
        else:
            # No clear rod detected
            return None, None

        tip_y = y_search
        base_x = barrier_edge_x
        base_y = y_search

        # Debug visualization
        if debug:
            debug_img = color_image.copy()
            
            # Draw search corridor
            y_top_vis = y_search - corridor_half_height
            y_bottom_vis = y_search + corridor_half_height
            
            if search_direction == 1:
                cv2.rectangle(debug_img, (search_start_x, y_top_vis), 
                             (min(w - 1, search_start_x + max_search_distance), y_bottom_vis), 
                             (255, 0, 255), 2)
            else:
                cv2.rectangle(debug_img, (max(0, search_start_x - max_search_distance), y_top_vis),
                             (search_start_x, y_bottom_vis), 
                             (255, 0, 255), 2)
            
            # Draw rod end detection
            cv2.circle(debug_img, (tip_x, tip_y), 8, (0, 255, 255), 2)
            
            # Add text info
            cv2.putText(debug_img, f"BG depth: {background_depth:.2f}m", 
                       (10, h - 60), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
            cv2.putText(debug_img, f"Threshold: {rod_depth_threshold:.2f}m", 
                       (10, h - 40), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
            cv2.putText(debug_img, f"Rod dist: {farthest_rod_distance}px", 
                       (10, h - 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
            
            cv2.imshow('Rod Search Debug', debug_img)

        return (base_x, base_y), (tip_x, tip_y)
    
    def measure_length_real(self, endpoint1, endpoint2, depth_frame):
        """
        Calculate real-world length in meters between two points.
        
        Args:
            endpoint1: (x, y) tuple for base point
            endpoint2: (x, y) tuple for tip point
            depth_frame: RealSense depth frame
            
        Returns:
            Length in meters or None if measurement fails
        """
        depth_image = np.asanyarray(depth_frame.get_data())
        depth_scale = depth_frame.get_units()
        
        # Sample depths along the line between endpoints
        x1, y1 = endpoint1
        x2, y2 = endpoint2
        
        # Create line mask
        num_samples = int(np.linalg.norm(np.array(endpoint2) - np.array(endpoint1)))
        if num_samples < 2:
            num_samples = 2
            
        xs = np.linspace(x1, x2, num_samples).astype(int)
        ys = np.linspace(y1, y2, num_samples).astype(int)
        
        # Collect valid depths along the line
        valid_depths = []
        for x, y in zip(xs, ys):
            if 0 <= x < depth_image.shape[1] and 0 <= y < depth_image.shape[0]:
                d = depth_frame.get_distance(int(x), int(y))
                if d > 0:
                    valid_depths.append(d)
        
        if len(valid_depths) < 2:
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
    
    def draw_visualization(self, image, barrier_contour, endpoint1, endpoint2):
        """Draw FSM state and measurements."""
        result = image.copy()
        font = cv2.FONT_HERSHEY_SIMPLEX
        
        # Draw barrier contour
        if barrier_contour is not None:
            cv2.drawContours(result, [barrier_contour], -1, (255, 255, 0), 2)
            
            # Draw barrier edge line (vertical)
            barrier_points = barrier_contour.reshape(-1, 2)
            barrier_x = int(np.max(barrier_points[:, 0]))
            barrier_y_min = int(np.min(barrier_points[:, 1]))
            barrier_y_max = int(np.max(barrier_points[:, 1]))
            cv2.line(result, (barrier_x, barrier_y_min), (barrier_x, barrier_y_max), 
                    (0, 255, 255), 2)

        # Draw rod measurement line
        if endpoint1 and endpoint2:
            cv2.circle(result, endpoint1, 8, (255, 0, 0), -1)
            cv2.circle(result, endpoint2, 8, (0, 0, 255), -1)
            cv2.line(result, endpoint1, endpoint2, (0, 255, 0), 3)
            
            # Draw measurement text near the line
            mid_x = (endpoint1[0] + endpoint2[0]) // 2
            mid_y = (endpoint1[1] + endpoint2[1]) // 2
            cv2.putText(result, "ROD", (mid_x - 20, mid_y - 10),
                       font, 0.5, (0, 255, 0), 2)
        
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
        cv2.putText(result, f"ROD LENGTH: {status['current_length_cm']:.2f} cm", 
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
    parser.add_argument('--threshold', type=float, default=8.2, help='Length threshold in cm')
    parser.add_argument('--debug', action='store_true', help='Show debug windows')
    args = parser.parse_args()
    
    print("=" * 70)
    print("MOTION CONTROL FSM DEMO - ROD LENGTH MEASUREMENT")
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
        cv2.namedWindow('Barrier Mask', cv2.WINDOW_AUTOSIZE)
        
        while True:
            frames = pipeline.wait_for_frames()
            original_color_frame = frames.get_color_frame()
            aligned_frames = align.process(frames)
            depth_frame = aligned_frames.get_depth_frame()
            
            if not depth_frame or not original_color_frame:
                continue
            
            color_image = np.asanyarray(original_color_frame.get_data())
            
            # Segment barrier (white plate)
            barrier_mask, barrier_contour = demo.segment_barrier(color_image)
            
            # Detect rod geometrically from barrier edge using depth data
            endpoint1, endpoint2 = demo.find_rod_from_barrier(
                color_image, barrier_contour, depth_frame, debug=args.debug
            )
            
            # Measure rod length in real-world units
            length_cm = None
            if endpoint1 is not None and endpoint2 is not None:
                length_m = demo.measure_length_real(endpoint1, endpoint2, depth_frame)
                if length_m is not None:
                    length_cm = length_m * 100
            
            # Update FSM
            demo.update_length(length_cm)
            demo.fsm.check_threshold()  # Will emit PAUSE via BT when threshold reached
            
            # Draw visualization
            result_image = demo.draw_visualization(
                color_image, barrier_contour, endpoint1, endpoint2
            )
            
            # Display
            cv2.imshow('Motion FSM Demo', result_image)
            cv2.imshow('Barrier Mask', barrier_mask)
            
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