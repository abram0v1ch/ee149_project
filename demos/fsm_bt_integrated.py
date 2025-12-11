#!/usr/bin/env python3
"""
FSM Demo with Bluetooth Integration
Integrates the FSM length measurement with BT server for remote control.

BT Control Signals:
- Incoming: START - Start FSM measurement
- Incoming: CUT_TO_RETURN - Force transition from THRESHOLD_REACHED to RETURNING
- Outgoing: THRESHOLD_REACHED - Sent when 28cm threshold is reached
"""

import pyrealsense2 as rs
import numpy as np
import cv2
from enum import Enum
from typing import Tuple, Optional
import time
import sys
import os

# Import the BT server
sys.path.append(os.path.dirname(__file__))
from bt_server import BTServer


class FSMState(Enum):
    """FSM States for the measurement process."""
    IDLE = "IDLE"
    CALIBRATING = "CALIBRATING"
    MEASURING = "MEASURING"
    THRESHOLD_REACHED = "THRESHOLD_REACHED"
    RETURNING = "RETURNING"


class ObjectMeasurerFSM:
    """FSM-based object length measurer with BT control."""
    
    def __init__(self, 
                 lower_object_hsv: Tuple[int, int, int] = (10, 50, 50),
                 upper_object_hsv: Tuple[int, int, int] = (30, 255, 255),
                 threshold_cm: float = 28.0,
                 calibration_threshold_cm: float = 2.0,
                 min_contour_area: int = 500,
                 bt_server: Optional[BTServer] = None):
        """
        Initialize the FSM measurer.
        
        Args:
            lower_object_hsv: Lower HSV bounds for object detection
            upper_object_hsv: Upper HSV bounds for object detection
            threshold_cm: Length threshold in cm to trigger state change (default: 28cm)
            calibration_threshold_cm: Threshold for considering position as "initial" (default: 2cm)
            min_contour_area: Minimum contour area to consider as valid object
            bt_server: BT server for remote control (optional)
        """
        self.lower_object_hsv = np.array(lower_object_hsv)
        self.upper_object_hsv = np.array(upper_object_hsv)
        self.threshold_cm = threshold_cm
        self.calibration_threshold_cm = calibration_threshold_cm
        self.min_contour_area = min_contour_area
        
        # BT server
        self.bt_server = bt_server
        self.bt_enabled = bt_server is not None
        
        # BT control flags
        self.bt_start_requested = False
        self.bt_cut_to_return_requested = False
        
        # FSM state
        self.state = FSMState.IDLE
        self.signal = "OFF"
        
        # Measurement data
        self.current_length_cm = 0.0
        self.initial_length_cm = None
        self.max_length_cm = 0.0
        
        # Timing for state display
        self.state_entry_time = time.time()
        self.cycle_count = 0
        
        # History for smoothing
        self.length_history = []
        self.history_size = 5
        
        # Flag to track if threshold signal was sent
        self.threshold_signal_sent = False
        
    def handle_bt_signal(self, signal: str):
        """
        Handle incoming BT signal.
        
        Args:
            signal: Signal received from BT client
        """
        if signal == "START":
            print(f"[FSM-BT] START signal received")
            self.bt_start_requested = True
            
        elif signal == "CUT_TO_RETURN":
            print(f"[FSM-BT] CUT_TO_RETURN signal received")
            self.bt_cut_to_return_requested = True
        
        else:
            print(f"[FSM-BT] Unknown signal: {signal}")
    
    def segment_object(self, color_image: np.ndarray) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        """
        Segment the object from the background using color.
        
        Args:
            color_image: BGR color image from camera
            
        Returns:
            Tuple of (mask, largest_contour)
        """
        # Convert BGR to HSV
        hsv = cv2.cvtColor(color_image, cv2.COLOR_BGR2HSV)
        
        # Create mask for object
        mask = cv2.inRange(hsv, self.lower_object_hsv, self.upper_object_hsv)
        
        # Use smaller kernel for thin objects (2x2 instead of 3x3)
        kernel = np.ones((2, 2), np.uint8)
        # Light morphological operations to preserve thin objects
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=1)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=1)
        
        # Find contours
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        if not contours:
            return mask, None
        
        # Find the largest contour
        largest_contour = max(contours, key=cv2.contourArea)
        
        # Check area
        area = cv2.contourArea(largest_contour)
        
        # For thin objects, also check perimeter as alternative metric
        perimeter = cv2.arcLength(largest_contour, True)
        
        # Accept if either area or perimeter threshold is met
        if area >= self.min_contour_area or perimeter > 200:
            return mask, largest_contour
        
        return mask, None
    
    def find_endpoints(self, contour: np.ndarray) -> Tuple[Tuple[int, int], Tuple[int, int]]:
        """
        Find the two endpoints of the object.
        
        Args:
            contour: Contour of the object
            
        Returns:
            Tuple of ((x1, y1), (x2, y2)) representing the two endpoints
        """
        # Simplify contour
        epsilon = 0.005 * cv2.arcLength(contour, True)
        simplified = cv2.approxPolyDP(contour, epsilon, False)
        
        # Use convex hull
        hull = cv2.convexHull(simplified)
        points = hull.reshape(-1, 2).astype(np.float32)
        
        # Find the two points that are farthest apart
        max_dist = 0
        best_p1_idx = 0
        best_p2_idx = 0
        
        for i in range(len(points)):
            for j in range(i + 1, len(points)):
                dist_sq = np.sum((points[i] - points[j]) ** 2)
                if dist_sq > max_dist:
                    max_dist = dist_sq
                    best_p1_idx = i
                    best_p2_idx = j
        
        endpoint1 = tuple(points[best_p1_idx].astype(int))
        endpoint2 = tuple(points[best_p2_idx].astype(int))
        
        return endpoint1, endpoint2
    
    def measure_length_real(self, endpoint1: Tuple[int, int], 
                           endpoint2: Tuple[int, int],
                           depth_frame: rs.depth_frame,
                           contour: Optional[np.ndarray] = None) -> Optional[float]:
        """
        Calculate the real-world length in meters using depth information.
        
        Args:
            endpoint1: First endpoint (x, y)
            endpoint2: Second endpoint (x, y)
            depth_frame: RealSense depth frame
            contour: Optional contour for better depth estimation
            
        Returns:
            Length in meters, or None if depth data unavailable
        """
        depth_image = np.asanyarray(depth_frame.get_data())
        depth_scale = depth_frame.get_units()
        
        if contour is not None:
            # Get average depth over the entire object
            mask = np.zeros(depth_image.shape, dtype=np.uint8)
            cv2.drawContours(mask, [contour], -1, 255, -1)
            
            valid_depths = depth_image[mask > 0]
            valid_depths = valid_depths[valid_depths > 0].astype(np.float32) * depth_scale
        else:
            # Fallback: use depth at endpoints
            depth1 = depth_frame.get_distance(endpoint1[0], endpoint1[1])
            depth2 = depth_frame.get_distance(endpoint2[0], endpoint2[1])
            
            if depth1 <= 0 or depth2 <= 0:
                return None
            
            valid_depths = np.array([depth1, depth2])
        
        if len(valid_depths) == 0:
            return None
        
        # Use median depth
        avg_depth = np.median(valid_depths)
        
        if avg_depth <= 0:
            return None
        
        # Get camera intrinsics
        intrinsics = depth_frame.profile.as_video_stream_profile().intrinsics
        
        # Simple pixel-to-world conversion
        pixel_length = np.linalg.norm(np.array(endpoint1) - np.array(endpoint2))
        fx = intrinsics.fx
        
        length_meters = pixel_length * avg_depth / fx
        
        return length_meters
    
    def update_length(self, length_cm: Optional[float]) -> None:
        """
        Update current length with smoothing.
        
        Args:
            length_cm: New length measurement in cm, or None if no measurement
        """
        if length_cm is not None:
            # Add to history
            self.length_history.append(length_cm)
            if len(self.length_history) > self.history_size:
                self.length_history.pop(0)
            
            # Use median for smoothing (robust to outliers)
            self.current_length_cm = np.median(self.length_history)
        else:
            # No measurement, keep previous value
            pass
    
    def update_state(self, object_detected: bool) -> None:
        """
        Update FSM state based on current measurements and BT signals.
        
        Args:
            object_detected: Whether an object is currently detected
        """
        old_state = self.state
        
        if self.state == FSMState.IDLE:
            # Wait for object detection OR BT START signal
            if self.bt_enabled and self.bt_start_requested:
                # BT start requested
                if object_detected:
                    self.bt_start_requested = False
                    self.state = FSMState.CALIBRATING
                    self.signal = "CALIBRATING"
                    print("\n[FSM] State: IDLE -> CALIBRATING (BT START)")
                else:
                    print("[FSM] BT START received but no object detected. Waiting...")
            elif object_detected and not self.bt_enabled:
                # Auto-start if BT disabled
                self.state = FSMState.CALIBRATING
                self.signal = "CALIBRATING"
                print("\n[FSM] State: IDLE -> CALIBRATING")
                
        elif self.state == FSMState.CALIBRATING:
            # Establish initial/zero position
            if object_detected:
                if self.initial_length_cm is None:
                    self.initial_length_cm = self.current_length_cm
                    print(f"[FSM] Initial position set: {self.initial_length_cm:.2f} cm")
                
                # Wait for 1 second in calibration
                if time.time() - self.state_entry_time > 1.0:
                    self.state = FSMState.MEASURING
                    self.signal = "GO"
                    self.max_length_cm = 0.0
                    self.threshold_signal_sent = False
                    print("[FSM] State: CALIBRATING -> MEASURING (Signal: GO)")
            else:
                # Lost object, return to IDLE
                self.state = FSMState.IDLE
                self.signal = "OFF"
                print("[FSM] State: CALIBRATING -> IDLE (object lost)")
                
        elif self.state == FSMState.MEASURING:
            # Measure length progressively
            if not object_detected:
                # Lost object, return to IDLE
                self.state = FSMState.IDLE
                self.signal = "OFF"
                self.initial_length_cm = None
                print("[FSM] State: MEASURING -> IDLE (object lost)")
            else:
                # Track maximum length
                if self.current_length_cm > self.max_length_cm:
                    self.max_length_cm = self.current_length_cm
                
                # Check threshold
                if self.current_length_cm >= self.threshold_cm:
                    self.state = FSMState.THRESHOLD_REACHED
                    self.signal = "CUT"
                    print(f"[FSM] State: MEASURING -> THRESHOLD_REACHED (Signal: CUT)")
                    print(f"[FSM] Threshold reached: {self.current_length_cm:.2f} cm >= {self.threshold_cm:.2f} cm")
                    
                    # Send BT signal
                    if self.bt_enabled and self.bt_server and not self.threshold_signal_sent:
                        self.bt_server.send_signal("THRESHOLD_REACHED")
                        self.threshold_signal_sent = True
                    
        elif self.state == FSMState.THRESHOLD_REACHED:
            # Hold state until BT signal or timeout
            if self.bt_enabled:
                # Wait for BT CUT_TO_RETURN signal
                if self.bt_cut_to_return_requested:
                    self.bt_cut_to_return_requested = False
                    self.state = FSMState.RETURNING
                    self.signal = "RETURN"
                    print("[FSM] State: THRESHOLD_REACHED -> RETURNING (BT CUT_TO_RETURN)")
            else:
                # Auto-transition after 1 second if BT disabled
                if time.time() - self.state_entry_time > 1.0:
                    self.state = FSMState.RETURNING
                    self.signal = "RETURN"
                    print("[FSM] State: THRESHOLD_REACHED -> RETURNING (Signal: RETURN)")
                
        elif self.state == FSMState.RETURNING:
            # Wait for object to return to initial position
            if not object_detected:
                # Lost object, return to IDLE
                self.state = FSMState.IDLE
                self.signal = "OFF"
                self.initial_length_cm = None
                print("[FSM] State: RETURNING -> IDLE (object lost)")
            else:
                # Check if returned to initial position
                if self.current_length_cm <= self.calibration_threshold_cm:
                    # Returned to initial position, restart cycle
                    self.state = FSMState.MEASURING
                    self.signal = "GO"
                    self.max_length_cm = 0.0
                    self.threshold_signal_sent = False
                    self.cycle_count += 1
                    print(f"\n[FSM] *** CYCLE {self.cycle_count} COMPLETE ***")
                    print("[FSM] State: RETURNING -> MEASURING (Signal: GO)")
        
        # Update state entry time if state changed
        if old_state != self.state:
            self.state_entry_time = time.time()
    
    def draw_visualization(self, image: np.ndarray, 
                          contour: Optional[np.ndarray],
                          endpoint1: Optional[Tuple[int, int]],
                          endpoint2: Optional[Tuple[int, int]],
                          debug_info: Optional[dict] = None) -> np.ndarray:
        """
        Draw FSM state and measurements on the image.
        
        Args:
            image: Image to draw on
            contour: Contour of the object
            endpoint1: First endpoint
            endpoint2: Second endpoint
            debug_info: Optional debug information
            
        Returns:
            Image with visualization
        """
        result = image.copy()
        font = cv2.FONT_HERSHEY_SIMPLEX
        
        # Draw contour and endpoints if detected
        if contour is not None:
            cv2.drawContours(result, [contour], -1, (0, 255, 0), 2)
            
            if endpoint1 is not None and endpoint2 is not None:
                # Draw endpoints
                cv2.circle(result, endpoint1, 10, (255, 0, 0), -1)
                cv2.circle(result, endpoint2, 10, (255, 0, 0), -1)
                
                # Draw line between endpoints
                cv2.line(result, endpoint1, endpoint2, (0, 0, 255), 3)
        
        # Draw FSM state panel
        panel_height = 250 if self.bt_enabled else 220
        panel_width = 400
        overlay = result.copy()
        cv2.rectangle(overlay, (10, 10), (panel_width + 10, panel_height + 10), 
                     (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.7, result, 0.3, 0, result)
        
        # State color coding
        state_colors = {
            FSMState.IDLE: (128, 128, 128),              # Gray
            FSMState.CALIBRATING: (255, 255, 0),         # Yellow
            FSMState.MEASURING: (0, 255, 0),             # Green
            FSMState.THRESHOLD_REACHED: (0, 0, 255),     # Red
            FSMState.RETURNING: (255, 165, 0)            # Orange
        }
        state_color = state_colors.get(self.state, (255, 255, 255))
        
        # Draw state information
        y_offset = 40
        
        # State
        state_text = f"STATE: {self.state.value}"
        cv2.putText(result, state_text, (20, y_offset), 
                   font, 0.8, state_color, 2)
        y_offset += 35
        
        # Signal
        signal_text = f"SIGNAL: {self.signal}"
        signal_color = (0, 255, 0) if self.signal == "GO" else (0, 0, 255) if self.signal == "CUT" else (255, 255, 255)
        cv2.putText(result, signal_text, (20, y_offset), 
                   font, 0.8, signal_color, 2)
        y_offset += 35
        
        # Current length
        length_text = f"LENGTH: {self.current_length_cm:.2f} cm"
        cv2.putText(result, length_text, (20, y_offset), 
                   font, 0.7, (255, 255, 255), 2)
        y_offset += 30
        
        # Threshold
        threshold_text = f"THRESHOLD: {self.threshold_cm:.2f} cm"
        cv2.putText(result, threshold_text, (20, y_offset), 
                   font, 0.6, (200, 200, 200), 1)
        y_offset += 25
        
        # Cycle count
        cycle_text = f"CYCLES: {self.cycle_count}"
        cv2.putText(result, cycle_text, (20, y_offset), 
                   font, 0.6, (200, 200, 200), 1)
        y_offset += 25
        
        # BT status
        if self.bt_enabled:
            bt_status = "CONNECTED" if (self.bt_server and self.bt_server.is_connected()) else "DISCONNECTED"
            bt_color = (0, 255, 0) if bt_status == "CONNECTED" else (0, 0, 255)
            bt_text = f"BT: {bt_status}"
            cv2.putText(result, bt_text, (20, y_offset), 
                       font, 0.6, bt_color, 1)
        
        # Draw progress bar for measuring state
        if self.state == FSMState.MEASURING or self.state == FSMState.THRESHOLD_REACHED:
            bar_x = 20
            bar_y = 180
            bar_width = 360
            bar_height = 20
            
            # Background
            cv2.rectangle(result, (bar_x, bar_y), (bar_x + bar_width, bar_y + bar_height), 
                         (100, 100, 100), -1)
            
            # Progress
            progress = min(self.current_length_cm / self.threshold_cm, 1.0)
            progress_width = int(bar_width * progress)
            progress_color = (0, 255, 0) if progress < 1.0 else (0, 0, 255)
            cv2.rectangle(result, (bar_x, bar_y), (bar_x + progress_width, bar_y + bar_height), 
                         progress_color, -1)
            
            # Border
            cv2.rectangle(result, (bar_x, bar_y), (bar_x + bar_width, bar_y + bar_height), 
                         (255, 255, 255), 2)
        
        return result


def setup_camera() -> Tuple[rs.pipeline, rs.config, rs.align]:
    """
    Set up and configure the RealSense camera.
    
    Returns:
        Tuple of (pipeline, config, align)
    """
    pipeline = rs.pipeline()
    config = rs.config()
    
    # Configure streams
    config.enable_stream(rs.stream.depth, 640, 480, rs.format.z16, 30)
    config.enable_stream(rs.stream.color, 640, 480, rs.format.bgr8, 30)
    
    # Create align object
    align_to = rs.align(rs.stream.color)
    
    return pipeline, config, align_to


def main():
    """Main function to run the FSM demo with BT integration."""
    print("=" * 60)
    print("FSM Length Measurement Demo with BT Control")
    print("=" * 60)
    
    # Ask if BT should be enabled
    use_bt = input("Enable Bluetooth control? (y/n): ").strip().lower() == 'y'
    
    bt_server = None
    if use_bt:
        print("\nStarting BT server...")
        bt_server = BTServer(host='0.0.0.0', port=8888, device_id="VM_FSM_001")
        if not bt_server.start():
            print("Failed to start BT server. Continuing without BT.")
            bt_server = None
    
    print("\nFSM States:")
    print("  1. IDLE         - Waiting for object (or BT START signal)")
    print("  2. CALIBRATING  - Establishing initial position")
    print("  3. MEASURING    - Progressive measurement (Signal: GO)")
    print("  4. THRESHOLD    - 28cm reached (Signal: CUT)")
    print("  5. RETURNING    - Return to initial position")
    
    if bt_server:
        print("\nBT Signals:")
        print("  Incoming: START - Start FSM measurement")
        print("  Incoming: CUT_TO_RETURN - Transition to RETURNING state")
        print("  Outgoing: THRESHOLD_REACHED - Threshold reached (28cm)")
    
    print("\nControls:")
    print("  'q' - Quit")
    print("  's' - Save screenshot")
    print("=" * 60)
    
    # Initialize FSM measurer
    fsm = ObjectMeasurerFSM(
        lower_object_hsv=(10, 50, 50),      # Adjust for your object color
        upper_object_hsv=(30, 255, 255),
        threshold_cm=28.0,                   # 28 cm threshold
        calibration_threshold_cm=2.0,        # Within 2 cm is considered "initial position"
        min_contour_area=100,                # Lower threshold for thin objects
        bt_server=bt_server
    )
    
    # Register BT callback
    if bt_server:
        bt_server.set_signal_callback(fsm.handle_bt_signal)
    
    # Setup camera
    pipeline, config, align = setup_camera()
    
    print("\nStarting RealSense camera...")
    pipeline.start(config)
    
    try:
        print("Camera started!")
        if bt_server:
            print("Waiting for BT client connection and START signal...\n")
        else:
            print("Place object in view and move it to start the FSM cycle.\n")
        
        cv2.namedWindow('FSM Demo', cv2.WINDOW_AUTOSIZE)
        cv2.namedWindow('Object Mask', cv2.WINDOW_AUTOSIZE)
        
        frame_count = 0
        
        while True:
            # Wait for frames
            frames = pipeline.wait_for_frames()
            
            # Get original color frame
            original_color_frame = frames.get_color_frame()
            
            # Align depth to color
            aligned_frames = align.process(frames)
            depth_frame = aligned_frames.get_depth_frame()
            
            if not depth_frame or not original_color_frame:
                continue
            
            # Convert to numpy arrays
            color_image = np.asanyarray(original_color_frame.get_data())
            
            # Segment object
            mask, contour = fsm.segment_object(color_image)
            
            # Measure if object detected
            endpoint1 = None
            endpoint2 = None
            length_cm = None
            debug_info = {}
            
            if contour is not None:
                debug_info['contour_area'] = cv2.contourArea(contour)
                endpoint1, endpoint2 = fsm.find_endpoints(contour)
                length_m = fsm.measure_length_real(endpoint1, endpoint2, depth_frame, contour)
                
                if length_m is not None:
                    length_cm = length_m * 100  # Convert to cm
            
            # Update FSM
            fsm.update_length(length_cm)
            fsm.update_state(contour is not None)
            
            # Draw visualization
            result_image = fsm.draw_visualization(color_image, contour, endpoint1, endpoint2, debug_info)
            
            # Display images
            cv2.imshow('FSM Demo', result_image)
            cv2.imshow('Object Mask', mask)
            
            # Handle keyboard input
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                print("\nQuitting...")
                break
            elif key == ord('s'):
                # Save screenshot
                cv2.imwrite(f'fsm_demo_{frame_count}.png', result_image)
                cv2.imwrite(f'fsm_mask_{frame_count}.png', mask)
                print(f"Screenshots saved as fsm_demo_{frame_count}.png and fsm_mask_{frame_count}.png")
            
            frame_count += 1
    
    except KeyboardInterrupt:
        print("\nInterrupted by user")
    except Exception as e:
        print(f"\nError: {e}")
        import traceback
        traceback.print_exc()
    finally:
        print("Stopping...")
        if bt_server:
            bt_server.stop()
        pipeline.stop()
        cv2.destroyAllWindows()
        print("Done!")


if __name__ == "__main__":
    main()
