#!/usr/bin/env python3
"""
License: Apache 2.0. See LICENSE file in root directory.
Copyright(c) 2024 Intel Corporation. All Rights Reserved.

Object Thickness Measurement
Measures the thickness/height of an object above a background using depth information.
Calculates average depth of background and object, then computes the difference.
"""

import pyrealsense2 as rs
import numpy as np
import cv2
from typing import Tuple, Optional


class ObjectThicknessMeasurer:
    """Reusable class for measuring object thickness above a background."""
    
    def __init__(self, 
                 lower_object_hsv: Tuple[int, int, int] = (10, 50, 50),
                 upper_object_hsv: Tuple[int, int, int] = (30, 255, 255),
                 lower_bg_hsv: Tuple[int, int, int] = (100, 50, 50),
                 upper_bg_hsv: Tuple[int, int, int] = (130, 255, 255),
                 min_contour_area: int = 500,
                 bg_sample_margin: int = 20):
        """
        Initialize the measurer with color thresholds.
        
        Args:
            lower_object_hsv: Lower HSV bounds for object color
            upper_object_hsv: Upper HSV bounds for object color
            lower_bg_hsv: Lower HSV bounds for background color
            upper_bg_hsv: Upper HSV bounds for background color
            min_contour_area: Minimum contour area to consider as valid object
            bg_sample_margin: Margin around object to sample background depth
        """
        self.lower_object_hsv = np.array(lower_object_hsv)
        self.upper_object_hsv = np.array(upper_object_hsv)
        self.lower_bg_hsv = np.array(lower_bg_hsv)
        self.upper_bg_hsv = np.array(upper_bg_hsv)
        self.min_contour_area = min_contour_area
        self.bg_sample_margin = bg_sample_margin
        
    def segment_object(self, color_image: np.ndarray, use_bg_mask: bool = True) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        """
        Segment the object from the background.
        
        Args:
            color_image: BGR color image from camera
            use_bg_mask: If True, also masks out background color
            
        Returns:
            Tuple of (mask, largest_contour):
            - mask: Binary mask of the object
            - largest_contour: The largest contour found, or None if none found
        """
        # Convert BGR to HSV
        hsv = cv2.cvtColor(color_image, cv2.COLOR_BGR2HSV)
        
        # Create mask for object
        object_mask = cv2.inRange(hsv, self.lower_object_hsv, self.upper_object_hsv)
        
        # Optionally mask out background to improve segmentation
        if use_bg_mask:
            bg_mask = cv2.inRange(hsv, self.lower_bg_hsv, self.upper_bg_hsv)
            combined_mask = cv2.bitwise_and(object_mask, cv2.bitwise_not(bg_mask))
        else:
            combined_mask = object_mask
        
        # Morphological operations to clean up the mask
        kernel = np.ones((3, 3), np.uint8)
        combined_mask = cv2.morphologyEx(combined_mask, cv2.MORPH_CLOSE, kernel)
        combined_mask = cv2.morphologyEx(combined_mask, cv2.MORPH_OPEN, kernel)
        
        # Find contours
        contours, _ = cv2.findContours(combined_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        if not contours:
            return combined_mask, None
        
        # Find the largest contour (assumed to be the object)
        largest_contour = max(contours, key=cv2.contourArea)
        
        # Filter by minimum area
        if cv2.contourArea(largest_contour) < self.min_contour_area:
            return combined_mask, None
        
        return combined_mask, largest_contour
    
    def measure_background_depth(self, depth_image: np.ndarray, 
                                 object_mask: np.ndarray,
                                 contour: Optional[np.ndarray] = None) -> Optional[float]:
        """
        Measure average depth of the background around the object.
        
        Args:
            depth_image: Depth image from camera
            object_mask: Binary mask of the object
            contour: Optional contour of the object
            
        Returns:
            Average background depth in meters, or None if unavailable
        """
        depth_scale = 0.001  # Default depth scale (will be updated from frame)
        h, w = depth_image.shape
        
        # Create background mask (everything except the object)
        bg_mask = cv2.bitwise_not(object_mask)
        
        # Optionally, exclude area too close to object edges for more accurate background measurement
        if contour is not None:
            # Create expanded mask to exclude area near object
            expanded_mask = object_mask.copy()
            kernel = np.ones((self.bg_sample_margin * 2, self.bg_sample_margin * 2), np.uint8)
            expanded_mask = cv2.dilate(expanded_mask, kernel, iterations=1)
            bg_mask = cv2.bitwise_and(bg_mask, expanded_mask)
        
        # Get valid background depths
        bg_depths = depth_image[bg_mask > 0]
        bg_depths = bg_depths[bg_depths > 0]  # Filter invalid depths
        
        if len(bg_depths) == 0:
            return None
        
        # Convert to meters and use median for robustness
        bg_depths_m = bg_depths.astype(np.float32) * depth_scale
        avg_bg_depth = np.median(bg_depths_m)
        
        return avg_bg_depth
    
    def measure_object_depth(self, depth_image: np.ndarray, 
                            object_mask: np.ndarray) -> Optional[float]:
        """
        Measure average depth of the object.
        
        Args:
            depth_image: Depth image from camera
            object_mask: Binary mask of the object
            
        Returns:
            Average object depth in meters, or None if unavailable
        """
        depth_scale = 0.001  # Default depth scale (will be updated from frame)
        
        # Get valid object depths
        object_depths = depth_image[object_mask > 0]
        object_depths = object_depths[object_depths > 0]  # Filter invalid depths
        
        if len(object_depths) == 0:
            return None
        
        # Convert to meters and use median for robustness
        object_depths_m = object_depths.astype(np.float32) * depth_scale
        avg_object_depth = np.median(object_depths_m)
        
        return avg_object_depth
    
    def measure_thickness(self, depth_frame: rs.depth_frame,
                         object_mask: np.ndarray,
                         contour: Optional[np.ndarray] = None) -> Tuple[Optional[float], Optional[float], Optional[float]]:
        """
        Measure object thickness above the background.
        
        Args:
            depth_frame: RealSense depth frame
            object_mask: Binary mask of the object
            contour: Optional contour of the object
            
        Returns:
            Tuple of (background_depth, object_depth, thickness) in meters
        """
        depth_image = np.asanyarray(depth_frame.get_data())
        depth_scale = depth_frame.get_units()
        
        # Measure background depth
        bg_mask = cv2.bitwise_not(object_mask)
        
        # Exclude area near object edges for more accurate background measurement
        if contour is not None:
            expanded_mask = object_mask.copy()
            kernel = np.ones((self.bg_sample_margin * 2, self.bg_sample_margin * 2), np.uint8)
            expanded_mask = cv2.dilate(expanded_mask, kernel, iterations=1)
            bg_mask = cv2.bitwise_and(bg_mask, expanded_mask)
        
        # Get valid background depths
        bg_depths = depth_image[bg_mask > 0]
        bg_depths = bg_depths[bg_depths > 0]
        
        # Get valid object depths
        object_depths = depth_image[object_mask > 0]
        object_depths = object_depths[object_depths > 0]
        
        if len(bg_depths) == 0 or len(object_depths) == 0:
            return None, None, None
        
        # Convert to meters
        bg_depths_m = bg_depths.astype(np.float32) * depth_scale
        object_depths_m = object_depths.astype(np.float32) * depth_scale
        
        # Use median for robustness
        bg_depth = np.median(bg_depths_m)
        object_depth = np.median(object_depths_m)
        
        # Calculate thickness (background is further, object is closer)
        # Thickness = background_depth - object_depth
        thickness = bg_depth - object_depth
        
        return bg_depth, object_depth, thickness
    
    def draw_measurement(self, image: np.ndarray,
                        contour: Optional[np.ndarray],
                        bg_depth: Optional[float],
                        object_depth: Optional[float],
                        thickness: Optional[float]) -> np.ndarray:
        """
        Draw the measurement visualization on the image.
        
        Args:
            image: Image to draw on
            contour: Contour of the object
            bg_depth: Background depth in meters
            object_depth: Object depth in meters
            thickness: Object thickness in meters
            
        Returns:
            Image with visualization drawn
        """
        result = image.copy()
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale_large = 1.0
        font_scale_medium = 0.7
        font_scale_small = 0.5
        thickness_large = 3
        thickness_medium = 2
        thickness_small = 1
        
        if contour is not None:
            # Draw contour
            cv2.drawContours(result, [contour], -1, (0, 255, 0), 2)
        
        # Create info panel
        info_y_start = 10
        info_x = 10
        texts = []
        
        # Main thickness measurement (most prominent)
        if thickness is not None and thickness > 0:
            main_text = f"THICKNESS: {thickness*1000:.2f} mm ({thickness*100:.2f} cm)"
            texts.append((main_text, (0, 255, 0), font_scale_large, thickness_large))
        else:
            texts.append(("THICKNESS: N/A", (0, 0, 255), font_scale_large, thickness_large))
        
        # Background depth
        if bg_depth is not None:
            texts.append((f"Background Depth: {bg_depth*100:.2f} cm ({bg_depth:.3f} m)", 
                         (200, 200, 200), font_scale_medium, thickness_medium))
        
        # Object depth
        if object_depth is not None:
            texts.append((f"Object Depth: {object_depth*100:.2f} cm ({object_depth:.3f} m)", 
                         (200, 200, 200), font_scale_medium, thickness_medium))
        
        # Calculate panel size
        max_text_width = 0
        total_height = 0
        for text, _, scale, thick in texts:
            (tw, th), _ = cv2.getTextSize(text, font, scale, thick)
            max_text_width = max(max_text_width, tw)
            total_height += th + 10
        
        # Draw semi-transparent background for info panel
        panel_height = total_height + 20
        panel_width = max_text_width + 30
        overlay = result.copy()
        cv2.rectangle(overlay, (info_x, info_y_start), 
                     (info_x + panel_width, info_y_start + panel_height), 
                     (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.7, result, 0.3, 0, result)
        
        # Draw all text
        y_offset = info_y_start + 30
        for text, color, scale, thick in texts:
            (tw, th), baseline = cv2.getTextSize(text, font, scale, thick)
            cv2.putText(result, text, (info_x + 10, y_offset), 
                       font, scale, color, thick)
            y_offset += th + 10
        
        if contour is None:
            # No object detected
            no_obj_text = "No object detected"
            (tw, th), baseline = cv2.getTextSize(
                no_obj_text, font, font_scale_medium, thickness_medium
            )
            cv2.rectangle(result, (10, 10), (10 + tw + 20, 10 + th + baseline + 20), 
                         (0, 0, 0), -1)
            cv2.putText(result, no_obj_text, (20, 10 + th + 10), 
                       font, font_scale_medium, (0, 0, 255), thickness_medium)
        
        return result


def setup_camera() -> Tuple[rs.pipeline, rs.config, rs.align]:
    """
    Set up and configure the RealSense camera.
    
    Returns:
        Tuple of (pipeline, config, align)
    """
    pipeline = rs.pipeline()
    config = rs.config()
    
    # Configure streams - use same resolution for alignment
    config.enable_stream(rs.stream.depth, 640, 480, rs.format.z16, 30)
    config.enable_stream(rs.stream.color, 640, 480, rs.format.bgr8, 30)
    
    # Create align object to align depth to color (preserves color quality)
    align_to = rs.align(rs.stream.color)
    
    return pipeline, config, align_to


def main():
    """Main function to run the object thickness measurement."""
    # Initialize measurer with default thresholds
    measurer = ObjectThicknessMeasurer(
        lower_object_hsv=(10, 50, 50),    # Lower brown/tan threshold
        upper_object_hsv=(30, 255, 255),  # Upper brown/tan threshold
        lower_bg_hsv=(100, 50, 50),       # Lower blue threshold
        upper_bg_hsv=(130, 255, 255),     # Upper blue threshold
        min_contour_area=500,
        bg_sample_margin=20  # Margin around object to sample background
    )
    
    # Setup camera
    pipeline, config, align = setup_camera()
    
    print("Starting RealSense camera...")
    pipeline.start(config)
    
    try:
        print("Camera started!")
        print("Running in REAL-TIME mode...")
        print("Press 'q' to quit, 's' to save screenshot")
        print("Measuring object thickness above background")
        
        cv2.namedWindow('Color Image', cv2.WINDOW_AUTOSIZE)
        cv2.namedWindow('Segmentation Mask', cv2.WINDOW_AUTOSIZE)
        
        frame_count = 0
        
        while True:
            # Wait for frames
            frames = pipeline.wait_for_frames()
            
            # Get original color frame for segmentation
            original_color_frame = frames.get_color_frame()
            
            # Align depth to color
            aligned_frames = align.process(frames)
            depth_frame = aligned_frames.get_depth_frame()
            
            if not depth_frame or not original_color_frame:
                continue
            
            # Convert to numpy arrays
            color_image = np.asanyarray(original_color_frame.get_data())
            depth_image = np.asanyarray(depth_frame.get_data())
            
            # Segment object
            mask, contour = measurer.segment_object(color_image)
            
            # Measure thickness
            bg_depth = None
            object_depth = None
            thickness = None
            
            if contour is not None:
                bg_depth, object_depth, thickness = measurer.measure_thickness(
                    depth_frame, mask, contour
                )
            
            # Draw visualization
            result_image = measurer.draw_measurement(
                color_image, contour, bg_depth, object_depth, thickness
            )
            
            # Display images
            cv2.imshow('Color Image', result_image)
            cv2.imshow('Segmentation Mask', mask)
            
            # Handle keyboard input
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                print("\nQuitting...")
                break
            elif key == ord('s'):
                # Save screenshot
                cv2.imwrite(f'thickness_measurement_{frame_count}.png', result_image)
                cv2.imwrite(f'thickness_mask_{frame_count}.png', mask)
                print(f"Screenshots saved as thickness_measurement_{frame_count}.png and thickness_mask_{frame_count}.png")
            
            frame_count += 1
    
    except KeyboardInterrupt:
        print("\nInterrupted by user")
    except Exception as e:
        print(f"\nError: {e}")
        import traceback
        traceback.print_exc()
    finally:
        print("Stopping pipeline...")
        pipeline.stop()
        cv2.destroyAllWindows()
        print("Done!")


if __name__ == "__main__":
    main()

