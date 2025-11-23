#!/usr/bin/env python3
"""
License: Apache 2.0. See LICENSE file in root directory.
Copyright(c) 2024 Intel Corporation. All Rights Reserved.

Wooden Object Length Measurement
Measures the length of a wooden object on a blue background using color segmentation
and depth information from RealSense camera.
"""

import pyrealsense2 as rs
import numpy as np
import cv2
from typing import Tuple, Optional


class WoodenObjectMeasurer:
    """Reusable class for measuring wooden object length from camera feed."""
    
    def __init__(self, 
                 lower_wood_hsv: Tuple[int, int, int] = (10, 50, 50),
                 upper_wood_hsv: Tuple[int, int, int] = (30, 255, 255),
                 lower_bg_hsv: Tuple[int, int, int] = (100, 50, 50),
                 upper_bg_hsv: Tuple[int, int, int] = (130, 255, 255),
                 min_contour_area: int = 500,
                 smoothing_factor: float = 0.7):
        """
        Initialize the measurer with color thresholds.
        
        Args:
            lower_wood_hsv: Lower HSV bounds for wood color (brown/tan)
            upper_wood_hsv: Upper HSV bounds for wood color
            lower_bg_hsv: Lower HSV bounds for blue background
            upper_bg_hsv: Upper HSV bounds for blue background
            min_contour_area: Minimum contour area to consider as valid object
            smoothing_factor: Factor for temporal smoothing (0-1, higher = more smoothing)
        """
        self.lower_wood_hsv = np.array(lower_wood_hsv)
        self.upper_wood_hsv = np.array(upper_wood_hsv)
        self.lower_bg_hsv = np.array(lower_bg_hsv)
        self.upper_bg_hsv = np.array(upper_bg_hsv)
        self.min_contour_area = min_contour_area
        self.smoothing_factor = smoothing_factor
        self.last_endpoint1 = None
        self.last_endpoint2 = None
        
    def segment_wooden_object(self, color_image: np.ndarray, use_bg_mask: bool = True) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        """
        Segment the wooden object from the background.
        
        Args:
            color_image: BGR color image from camera
            use_bg_mask: If True, also masks out blue background (optional, works without it)
            
        Returns:
            Tuple of (mask, largest_contour):
            - mask: Binary mask of the wooden object
            - largest_contour: The largest contour found, or None if none found
        """
        # Convert BGR to HSV
        hsv = cv2.cvtColor(color_image, cv2.COLOR_BGR2HSV)
        
        # Create mask for wooden object (brown/tan colors)
        wood_mask = cv2.inRange(hsv, self.lower_wood_hsv, self.upper_wood_hsv)
        
        # Optionally mask out blue background to improve segmentation
        if use_bg_mask:
            bg_mask = cv2.inRange(hsv, self.lower_bg_hsv, self.upper_bg_hsv)
            combined_mask = cv2.bitwise_and(wood_mask, cv2.bitwise_not(bg_mask))
        else:
            combined_mask = wood_mask
        
        # Morphological operations to clean up the mask (smaller kernel for speed)
        kernel = np.ones((3, 3), np.uint8)  # Reduced from 5x5 for speed
        combined_mask = cv2.morphologyEx(combined_mask, cv2.MORPH_CLOSE, kernel)
        combined_mask = cv2.morphologyEx(combined_mask, cv2.MORPH_OPEN, kernel)
        
        # Find contours
        contours, _ = cv2.findContours(combined_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        if not contours:
            return combined_mask, None
        
        # Find the largest contour (assumed to be the wooden object)
        largest_contour = max(contours, key=cv2.contourArea)
        
        # Filter by minimum area
        if cv2.contourArea(largest_contour) < self.min_contour_area:
            return combined_mask, None
        
        return combined_mask, largest_contour
    
    def find_endpoints(self, contour: np.ndarray) -> Tuple[Tuple[int, int], Tuple[int, int]]:
        """
        Find the two endpoints of the wooden object - always at the actual tips/bounds.
        Optimized using convex hull for speed, then finds farthest points.
        
        Args:
            contour: Contour of the wooden object
            
        Returns:
            Tuple of ((x1, y1), (x2, y2)) representing the two endpoints at the actual bounds
        """
        # Simplify contour first to reduce points (much faster)
        epsilon = 0.005 * cv2.arcLength(contour, True)
        simplified = cv2.approxPolyDP(contour, epsilon, False)
        
        # Use convex hull for even faster computation (O(n log n) vs O(n²))
        # For a rod-like object, convex hull will have the tips
        hull = cv2.convexHull(simplified)
        points = hull.reshape(-1, 2).astype(np.float32)
        
        # Find the two points that are farthest apart
        # This is O(n²) but n is now much smaller (convex hull has fewer points)
        max_dist = 0
        best_p1_idx = 0
        best_p2_idx = 0
        
        # Check all pairs of points (now much faster with fewer points)
        for i in range(len(points)):
            for j in range(i + 1, len(points)):
                # Use squared distance to avoid sqrt (faster)
                dist_sq = np.sum((points[i] - points[j]) ** 2)
                if dist_sq > max_dist:
                    max_dist = dist_sq
                    best_p1_idx = i
                    best_p2_idx = j
        
        # Get the actual tip points
        endpoint1 = tuple(points[best_p1_idx].astype(int))
        endpoint2 = tuple(points[best_p2_idx].astype(int))
        
        # Optional: Apply very light smoothing only for stability
        if self.last_endpoint1 is not None and self.last_endpoint2 is not None:
            # Very light smoothing (0.1 = 10% of previous, 90% of new)
            smoothing = 0.1
            new_endpoint1 = (smoothing * np.array(self.last_endpoint1) + 
                           (1 - smoothing) * np.array(endpoint1))
            new_endpoint2 = (smoothing * np.array(self.last_endpoint2) + 
                           (1 - smoothing) * np.array(endpoint2))
            
            endpoint1 = tuple(new_endpoint1.astype(int))
            endpoint2 = tuple(new_endpoint2.astype(int))
        
        # Store for next frame
        self.last_endpoint1 = endpoint1
        self.last_endpoint2 = endpoint2
        
        return endpoint1, endpoint2
    
    def measure_length_pixels(self, endpoint1: Tuple[int, int], 
                             endpoint2: Tuple[int, int]) -> float:
        """
        Calculate the length in pixels between two endpoints.
        
        Args:
            endpoint1: First endpoint (x, y)
            endpoint2: Second endpoint (x, y)
            
        Returns:
            Length in pixels
        """
        return np.linalg.norm(np.array(endpoint1) - np.array(endpoint2))
    
    def get_average_depth(self, x: int, y: int, depth_frame: rs.depth_frame, 
                         radius: int = 3) -> Optional[float]:
        """
        Get average depth over a small region to reduce noise.
        
        Args:
            x, y: Center pixel coordinates
            depth_frame: RealSense depth frame
            radius: Radius of the region to average over
            
        Returns:
            Average depth in meters, or None if no valid depth
        """
        depth_image = np.asanyarray(depth_frame.get_data())
        h, w = depth_image.shape
        
        # Get region bounds
        x_min = max(0, x - radius)
        x_max = min(w, x + radius + 1)
        y_min = max(0, y - radius)
        y_max = min(h, y + radius + 1)
        
        # Extract region
        region = depth_image[y_min:y_max, x_min:x_max]
        depth_scale = depth_frame.get_units()
        
        # Convert to meters and filter invalid values
        valid_depths = region[region > 0].astype(np.float32) * depth_scale
        
        if len(valid_depths) == 0:
            return None
        
        # Return median (more robust than mean for depth)
        return np.median(valid_depths)
    
    def measure_length_real(self, endpoint1: Tuple[int, int], 
                           endpoint2: Tuple[int, int],
                           depth_frame: rs.depth_frame,
                           contour: Optional[np.ndarray] = None) -> Optional[float]:
        """
        Calculate the real-world length in meters using depth information.
        Uses average depth of entire object and pixel-to-world conversion.
        
        Args:
            endpoint1: First endpoint (x, y) in depth frame coordinates
            endpoint2: Second endpoint (x, y) in depth frame coordinates
            depth_frame: RealSense depth frame
            contour: Optional contour to calculate average object depth
            
        Returns:
            Length in meters, or None if depth data unavailable
        """
        # Get average depth over the entire object (most accurate for flat objects)
        depth_image = np.asanyarray(depth_frame.get_data())
        depth_scale = depth_frame.get_units()
        
        if contour is not None:
            # Create mask from contour (contour should be in depth frame coordinates)
            mask = np.zeros(depth_image.shape, dtype=np.uint8)
            cv2.drawContours(mask, [contour], -1, 255, -1)
            
            # Get valid depths within the object
            valid_depths = depth_image[mask > 0]
            valid_depths = valid_depths[valid_depths > 0].astype(np.float32) * depth_scale
        else:
            # Fallback: average depth at endpoints
            depth1 = self.get_average_depth(endpoint1[0], endpoint1[1], depth_frame, radius=5)
            depth2 = self.get_average_depth(endpoint2[0], endpoint2[1], depth_frame, radius=5)
            
            if depth1 is None or depth2 is None or depth1 <= 0 or depth2 <= 0:
                return None
            
            valid_depths = np.array([depth1, depth2])
        
        if len(valid_depths) == 0:
            return None
        
        # Use median depth (more robust to outliers)
        avg_depth = np.median(valid_depths)
        
        if avg_depth <= 0:
            return None
        
        # Get camera intrinsics from depth frame
        intrinsics = depth_frame.profile.as_video_stream_profile().intrinsics
        
        # Method 1: Use 3D deprojection (more accurate for non-flat objects)
        point1_3d = rs.rs2_deproject_pixel_to_point(intrinsics, endpoint1, avg_depth)
        point2_3d = rs.rs2_deproject_pixel_to_point(intrinsics, endpoint2, avg_depth)
        
        # Calculate 3D Euclidean distance
        point1_array = np.array(point1_3d)
        point2_array = np.array(point2_3d)
        length_3d = np.linalg.norm(point1_array - point2_array)
        
        # Method 2: Simple pixel-to-world conversion (for verification)
        # real_length = pixel_length * depth / focal_length
        pixel_length = np.linalg.norm(np.array(endpoint1) - np.array(endpoint2))
        fx = intrinsics.fx  # Focal length in x direction
        
        # For a flat object, this simpler method might be more accurate
        # The 3D deprojection accounts for perspective, but for a small object
        # at distance, the simple method should work well
        length_simple = pixel_length * avg_depth / fx
        
        # Use the simpler method (more reliable for flat objects)
        # The 3D deprojection can have issues - using simple pixel-to-world conversion
        return length_simple
    
    def get_bounding_box(self, contour: np.ndarray) -> Tuple[int, int, int, int]:
        """
        Get bounding box coordinates from contour.
        
        Args:
            contour: Contour of the object
            
        Returns:
            Tuple of (x, y, width, height) for bounding box
        """
        x, y, w, h = cv2.boundingRect(contour)
        return x, y, w, h
    
    def draw_measurement(self, image: np.ndarray, 
                        contour: Optional[np.ndarray],
                        endpoint1: Optional[Tuple[int, int]],
                        endpoint2: Optional[Tuple[int, int]],
                        length_pixels: Optional[float],
                        length_real: Optional[float],
                        depth_frame: Optional[rs.depth_frame] = None) -> np.ndarray:
        """
        Draw the measurement visualization on the image with bounds and distance.
        
        Args:
            image: Image to draw on
            contour: Contour of the object
            endpoint1: First endpoint
            endpoint2: Second endpoint
            length_pixels: Length in pixels
            length_real: Length in meters
            depth_frame: Depth frame for additional depth info
            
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
            
            # Draw bounding box
            x, y, w, h = self.get_bounding_box(contour)
            cv2.rectangle(result, (x, y), (x + w, y + h), (255, 255, 0), 2)
            
            # Draw bounding box info
            bbox_text = f"Bounds: ({x}, {y}) [{w}x{h}]"
            (text_width, text_height), baseline = cv2.getTextSize(
                bbox_text, font, font_scale_small, thickness_small
            )
            cv2.rectangle(result, 
                         (x, y - text_height - baseline - 5), 
                         (x + text_width, y), 
                         (0, 0, 0), -1)
            cv2.putText(result, bbox_text, (x, y - 5), 
                       font, font_scale_small, (255, 255, 0), thickness_small)
        
        if endpoint1 is not None and endpoint2 is not None:
            # Draw endpoints with labels
            cv2.circle(result, endpoint1, 10, (255, 0, 0), -1)
            cv2.circle(result, endpoint1, 12, (255, 255, 255), 2)
            cv2.circle(result, endpoint2, 10, (255, 0, 0), -1)
            cv2.circle(result, endpoint2, 12, (255, 255, 255), 2)
            
            # Label endpoints
            cv2.putText(result, "P1", (endpoint1[0] + 15, endpoint1[1]), 
                       font, font_scale_small, (255, 0, 0), thickness_medium)
            cv2.putText(result, "P2", (endpoint2[0] + 15, endpoint2[1]), 
                       font, font_scale_small, (255, 0, 0), thickness_medium)
            
            # Draw line between endpoints
            cv2.line(result, endpoint1, endpoint2, (0, 0, 255), 3)
            
            # Draw midpoint
            mid_x = (endpoint1[0] + endpoint2[0]) // 2
            mid_y = (endpoint1[1] + endpoint2[1]) // 2
            cv2.circle(result, (mid_x, mid_y), 6, (255, 255, 0), -1)
            
            # Get depth at endpoints if available
            depth1 = None
            depth2 = None
            if depth_frame is not None:
                try:
                    # Check bounds before accessing
                    w, h = depth_frame.get_width(), depth_frame.get_height()
                    if (0 <= endpoint1[0] < w and 0 <= endpoint1[1] < h and
                        0 <= endpoint2[0] < w and 0 <= endpoint2[1] < h):
                        depth1 = depth_frame.get_distance(endpoint1[0], endpoint1[1])
                        depth2 = depth_frame.get_distance(endpoint2[0], endpoint2[1])
                except:
                    pass  # Ignore errors
            
            # Create info panel background
            info_y_start = 10
            info_x = 10
            line_height = 35
            num_lines = 0
            
            # Calculate text positions
            texts = []
            
            # Main length measurement (most prominent)
            if length_real is not None:
                main_text = f"LENGTH: {length_real*100:.2f} cm ({length_real:.3f} m)"
                texts.append((main_text, (0, 255, 0), font_scale_large, thickness_large))
            elif length_pixels is not None:
                main_text = f"LENGTH: {length_pixels:.1f} px (no depth)"
                texts.append((main_text, (0, 255, 255), font_scale_large, thickness_large))
            else:
                texts.append(("LENGTH: N/A", (0, 0, 255), font_scale_large, thickness_large))
            
            num_lines += 1
            
            # Pixel length
            if length_pixels is not None:
                texts.append((f"Pixel Length: {length_pixels:.1f} px", 
                             (255, 255, 255), font_scale_medium, thickness_medium))
                num_lines += 1
            
            # Depth at endpoints
            if depth1 is not None and depth1 > 0:
                texts.append((f"Depth P1: {depth1:.3f} m", 
                             (200, 200, 200), font_scale_small, thickness_small))
                num_lines += 1
            if depth2 is not None and depth2 > 0:
                texts.append((f"Depth P2: {depth2:.3f} m", 
                             (200, 200, 200), font_scale_small, thickness_small))
                num_lines += 1
            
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
            
            # Draw distance annotation on the line
            if length_real is not None:
                annotation_text = f"{length_real*100:.1f} cm"
            elif length_pixels is not None:
                annotation_text = f"{length_pixels:.0f} px"
            else:
                annotation_text = "N/A"
            
            # Draw text background for line annotation
            (ann_w, ann_h), ann_baseline = cv2.getTextSize(
                annotation_text, font, font_scale_medium, thickness_medium
            )
            ann_x = mid_x - ann_w // 2
            ann_y = mid_y - 15
            
            cv2.rectangle(result, 
                         (ann_x - 5, ann_y - ann_h - 5), 
                         (ann_x + ann_w + 5, ann_y + ann_baseline + 5), 
                         (0, 0, 0), -1)
            cv2.putText(result, annotation_text, (ann_x, ann_y), 
                       font, font_scale_medium, (0, 255, 255), thickness_medium)
        else:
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
    """Main function to run the wooden object length measurement."""
    # Initialize measurer with default thresholds
    # These can be adjusted based on lighting conditions
    measurer = WoodenObjectMeasurer(
        lower_wood_hsv=(10, 50, 50),    # Lower brown/tan threshold
        upper_wood_hsv=(30, 255, 255),  # Upper brown/tan threshold
        lower_bg_hsv=(100, 50, 50),     # Lower blue threshold
        upper_bg_hsv=(130, 255, 255),   # Upper blue threshold
        min_contour_area=500
    )
    
    # Setup camera
    pipeline, config, align = setup_camera()
    
    print("Starting RealSense camera...")
    pipeline.start(config)
    
    try:
        print("Camera started!")
        print("Running in REAL-TIME mode...")
        print("Press 'q' to quit, 's' to save screenshot")
        print("Adjust HSV thresholds if object is not detected properly")
        
        cv2.namedWindow('Color Image', cv2.WINDOW_AUTOSIZE)
        cv2.namedWindow('Segmentation Mask', cv2.WINDOW_AUTOSIZE)
        
        frame_count = 0
        
        while True:
            # Wait for frames
            frames = pipeline.wait_for_frames()
            
            # Get original color frame for segmentation (better quality)
            original_color_frame = frames.get_color_frame()
            
            # Align depth to color (preserves color quality, aligns depth)
            aligned_frames = align.process(frames)
            depth_frame = aligned_frames.get_depth_frame()
            aligned_color_frame = aligned_frames.get_color_frame()
            
            if not depth_frame or not original_color_frame:
                continue
            
            # Use original color for segmentation (no alignment artifacts)
            color_image = np.asanyarray(original_color_frame.get_data())
            depth_image = np.asanyarray(depth_frame.get_data())
            
            # Segment wooden object using original color (better detection)
            mask, contour = measurer.segment_wooden_object(color_image)
            
            # Find endpoints and measure
            endpoint1 = None
            endpoint2 = None
            length_pixels = None
            length_real = None
            
            if contour is not None:
                endpoint1, endpoint2 = measurer.find_endpoints(contour)
                length_pixels = measurer.measure_length_pixels(endpoint1, endpoint2)
                length_real = measurer.measure_length_real(endpoint1, endpoint2, depth_frame, contour)
            
            # Draw visualization with depth frame
            result_image = measurer.draw_measurement(
                color_image, contour, endpoint1, endpoint2, 
                length_pixels, length_real, depth_frame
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
                cv2.imwrite(f'wood_measurement_{frame_count}.png', result_image)
                cv2.imwrite(f'wood_mask_{frame_count}.png', mask)
                print(f"Screenshots saved as wood_measurement_{frame_count}.png and wood_mask_{frame_count}.png")
            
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

