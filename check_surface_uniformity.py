#!/usr/bin/env python3
"""
License: Apache 2.0. See LICENSE file in root directory.
Copyright(c) 2024 Intel Corporation. All Rights Reserved.

Surface Uniformity Checker
Builds a depth map of an object and checks if the surface is uniform (same depth).
Useful for quality control to detect defects, bumps, or non-uniform surfaces.
"""

import pyrealsense2 as rs
import numpy as np
import cv2
from typing import Tuple, Optional


class SurfaceUniformityChecker:
    """Reusable class for checking surface uniformity using depth maps."""
    
    def __init__(self, 
                 min_contour_area: int = 500,
                 uniformity_threshold_mm: float = 2.0,
                 use_color_segmentation: bool = False,
                 lower_object_hsv: Optional[Tuple[int, int, int]] = None,
                 upper_object_hsv: Optional[Tuple[int, int, int]] = None):
        """
        Initialize the checker.
        
        Args:
            min_contour_area: Minimum contour area to consider as valid object
            uniformity_threshold_mm: Maximum depth variation in mm to consider surface uniform
            use_color_segmentation: If True, use color-based segmentation (requires HSV thresholds)
            lower_object_hsv: Lower HSV bounds for object color (if using color segmentation)
            upper_object_hsv: Upper HSV bounds for object color (if using color segmentation)
        """
        self.min_contour_area = min_contour_area
        self.uniformity_threshold_mm = uniformity_threshold_mm
        self.use_color_segmentation = use_color_segmentation
        if use_color_segmentation and lower_object_hsv and upper_object_hsv:
            self.lower_object_hsv = np.array(lower_object_hsv)
            self.upper_object_hsv = np.array(upper_object_hsv)
        else:
            self.lower_object_hsv = None
            self.upper_object_hsv = None
        
    def segment_object(self, color_image: np.ndarray, 
                      depth_image: Optional[np.ndarray] = None) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        """
        Segment any prominent object from the scene using depth-based or color-based methods.
        
        Args:
            color_image: BGR color image from camera
            depth_image: Optional depth image for depth-based segmentation
            
        Returns:
            Tuple of (mask, largest_contour):
            - mask: Binary mask of the object
            - largest_contour: The largest contour found, or None if none found
        """
        if self.use_color_segmentation and self.lower_object_hsv is not None:
            # Color-based segmentation (for specific colored objects)
            hsv = cv2.cvtColor(color_image, cv2.COLOR_BGR2HSV)
            object_mask = cv2.inRange(hsv, self.lower_object_hsv, self.upper_object_hsv)
            
            # Morphological operations to clean up the mask
            kernel = np.ones((3, 3), np.uint8)
            object_mask = cv2.morphologyEx(object_mask, cv2.MORPH_CLOSE, kernel)
            object_mask = cv2.morphologyEx(object_mask, cv2.MORPH_OPEN, kernel)
        elif depth_image is not None:
            # Depth-based segmentation (works for any object)
            # Find the closest prominent object (assuming it's the main subject)
            depth_scale = 0.001  # Will be updated from frame
            depth_m = depth_image.astype(np.float32) * depth_scale
            
            # Filter out invalid depths
            valid_mask = (depth_image > 0) & (depth_m < 2.0)  # Within 2 meters
            
            if np.sum(valid_mask) == 0:
                return np.zeros(color_image.shape[:2], dtype=np.uint8), None
            
            # Find the median depth of valid pixels (main subject depth)
            median_depth = np.median(depth_m[valid_mask])
            
            # Create mask for pixels close to median depth (the main object)
            # Use a tolerance to capture the object surface
            depth_tolerance = 0.05  # 5cm tolerance
            object_mask = ((depth_m > median_depth - depth_tolerance) & 
                          (depth_m < median_depth + depth_tolerance) & 
                          valid_mask).astype(np.uint8) * 255
            
            # Morphological operations to clean up
            kernel = np.ones((5, 5), np.uint8)
            object_mask = cv2.morphologyEx(object_mask, cv2.MORPH_CLOSE, kernel)
            object_mask = cv2.morphologyEx(object_mask, cv2.MORPH_OPEN, kernel)
        else:
            # Edge-based segmentation (fallback, works for any object)
            gray = cv2.cvtColor(color_image, cv2.COLOR_BGR2GRAY)
            
            # Apply Gaussian blur to reduce noise
            blurred = cv2.GaussianBlur(gray, (5, 5), 0)
            
            # Canny edge detection
            edges = cv2.Canny(blurred, 50, 150)
            
            # Dilate edges to close gaps
            kernel = np.ones((3, 3), np.uint8)
            edges = cv2.dilate(edges, kernel, iterations=2)
            
            # Fill enclosed regions
            object_mask = edges.copy()
            contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            if contours:
                # Fill the largest contour
                largest_contour = max(contours, key=cv2.contourArea)
                cv2.drawContours(object_mask, [largest_contour], -1, 255, -1)
        
        # Find contours
        contours, _ = cv2.findContours(object_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        if not contours:
            return object_mask, None
        
        # Find the largest contour (assumed to be the object)
        largest_contour = max(contours, key=cv2.contourArea)
        
        # Filter by minimum area
        if cv2.contourArea(largest_contour) < self.min_contour_area:
            return object_mask, None
        
        return object_mask, largest_contour
    
    def build_depth_map(self, depth_frame: rs.depth_frame,
                       object_mask: np.ndarray,
                       contour: Optional[np.ndarray] = None,
                       return_depth_map: bool = True) -> Tuple[Optional[np.ndarray], Optional[dict]]:
        """
        Build a depth map of the object and calculate uniformity statistics.
        Accounts for expected depth variations due to object shape (circular/curved objects).
        Optimized for speed.
        
        Args:
            depth_frame: RealSense depth frame
            object_mask: Binary mask of the object
            contour: Optional contour to analyze object shape
            return_depth_map: If False, only return stats (faster)
            
        Returns:
            Tuple of (depth_map, statistics):
            - depth_map: Depth map masked to object (in meters) or None if return_depth_map=False
            - statistics: Dict with min, max, mean, std, range, uniformity_status, shape_info
        """
        depth_image = np.asanyarray(depth_frame.get_data())
        depth_scale = depth_frame.get_units()
        
        # Fast: Get valid depth values directly from masked region
        object_pixels = (object_mask > 0) & (depth_image > 0)
        valid_depths_raw = depth_image[object_pixels]
        
        if len(valid_depths_raw) == 0:
            return None, None
        
        # Convert to meters (vectorized, fast)
        valid_depths = valid_depths_raw.astype(np.float32) * depth_scale
        
        # Calculate basic statistics
        min_depth = np.min(valid_depths)
        max_depth = np.max(valid_depths)
        mean_depth = np.mean(valid_depths)
        std_depth = np.std(valid_depths)
        depth_range = max_depth - min_depth
        median_depth = np.median(valid_depths)
        
        # Simple shape detection (fast)
        shape_info = "unknown"
        is_circular = False
        
        if contour is not None:
            # Quick circularity check
            area = cv2.contourArea(contour)
            perimeter = cv2.arcLength(contour, True)
            if perimeter > 0:
                circularity = 4 * np.pi * area / (perimeter * perimeter)
                if circularity > 0.7:
                    is_circular = True
                    shape_info = "circular"
                else:
                    shape_info = "irregular"
        
        # Check uniformity
        depth_range_mm = depth_range * 1000  # Convert to mm
        
        # For circular objects, use more lenient threshold (expected depth variation)
        # For other shapes, use standard threshold
        threshold = self.uniformity_threshold_mm * (5.0 if is_circular else 1.0)
        is_uniform = depth_range_mm <= threshold
        
        stats = {
            'min_depth': min_depth,
            'max_depth': max_depth,
            'mean_depth': mean_depth,
            'median_depth': median_depth,
            'std_depth': std_depth,
            'range': depth_range,
            'range_mm': depth_range_mm,
            'is_uniform': is_uniform,
            'num_points': len(valid_depths),
            'is_circular': is_circular,
            'shape_info': shape_info
        }
        
        # Only create full depth map if needed for visualization
        if return_depth_map:
            masked_depth_m = depth_image.astype(np.float32) * depth_scale
            masked_depth_m[object_mask == 0] = np.nan
            return masked_depth_m, stats
        else:
            return None, stats
    
    def visualize_depth_map(self, depth_map: np.ndarray,
                           color_image: np.ndarray,
                           contour: Optional[np.ndarray],
                           stats: Optional[dict]) -> np.ndarray:
        """
        Visualize the depth map as a heatmap overlay on the color image.
        
        Args:
            depth_map: Depth map in meters
            color_image: Original color image
            contour: Contour of the object
            stats: Statistics dictionary
            
        Returns:
            Image with depth map visualization
        """
        result = color_image.copy()
        
        if depth_map is None or stats is None:
            return result
        
        # Create normalized depth map for visualization (0-255)
        # Normalize to the range of the object
        min_val = stats['min_depth']
        max_val = stats['max_depth']
        depth_range = max_val - min_val
        
        if depth_range > 0:
            # Normalize depth map to 0-255 (vectorized, fast)
            normalized = (depth_map - min_val) / depth_range
            normalized = np.clip(normalized * 255, 0, 255).astype(np.uint8)
            
            # Apply colormap (JET for depth visualization)
            depth_colormap = cv2.applyColorMap(normalized, cv2.COLORMAP_JET)
            
            # Overlay on original image (only where object is)
            # Optimized: use broadcasting instead of stack
            mask = ~np.isnan(depth_map)
            
            # Fast blending: only blend where mask is True
            # Use broadcasting for mask (faster than stack)
            mask_3d = mask[:, :, np.newaxis]  # Broadcast to 3 channels
            
            # Blend only where mask is True (vectorized)
            blended = cv2.addWeighted(result, 0.5, depth_colormap, 0.5, 0)
            result = np.where(mask_3d, blended, result).astype(np.uint8)
        
        # Draw contour
        if contour is not None:
            cv2.drawContours(result, [contour], -1, (0, 255, 0), 2)
        
        # Add statistics text
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale_large = 1.0
        font_scale_medium = 0.7
        font_scale_small = 0.5
        thickness_large = 3
        thickness_medium = 2
        thickness_small = 1
        
        info_y_start = 10
        info_x = 10
        texts = []
        
        # Uniformity status (most prominent)
        shape_info = stats.get('shape_info', 'unknown')
        if stats['is_uniform']:
            status_text = f"UNIFORM ({shape_info}): {stats['range_mm']:.2f} mm variation"
            status_color = (0, 255, 0)  # Green
        else:
            status_text = f"NOT UNIFORM ({shape_info}): {stats['range_mm']:.2f} mm variation"
            status_color = (0, 0, 255)  # Red
        
        texts.append((status_text, status_color, font_scale_large, thickness_large))
        
        # Depth statistics
        texts.append((f"Depth Range: {stats['range_mm']:.2f} mm ({stats['range']*100:.2f} cm)", 
                     (255, 255, 255), font_scale_medium, thickness_medium))
        texts.append((f"Mean Depth: {stats['mean_depth']*100:.2f} cm", 
                     (200, 200, 200), font_scale_small, thickness_small))
        texts.append((f"Std Dev: {stats['std_depth']*1000:.2f} mm", 
                     (200, 200, 200), font_scale_small, thickness_small))
        texts.append((f"Min: {stats['min_depth']*100:.2f} cm, Max: {stats['max_depth']*100:.2f} cm", 
                     (200, 200, 200), font_scale_small, thickness_small))
        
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
        
        # Draw colorbar legend
        self._draw_colorbar(result, stats['min_depth'], stats['max_depth'])
        
        return result
    
    def _draw_colorbar(self, image: np.ndarray, min_depth: float, max_depth: float):
        """
        Draw a colorbar legend showing depth range.
        
        Args:
            image: Image to draw on
            min_depth: Minimum depth in meters
            max_depth: Maximum depth in meters
        """
        h, w = image.shape[:2]
        bar_width = 30
        bar_height = 200
        bar_x = w - bar_width - 20
        bar_y = 20
        
        # Create colorbar
        colorbar = np.zeros((bar_height, bar_width, 3), dtype=np.uint8)
        for i in range(bar_height):
            normalized = i / bar_height
            colorbar[bar_height - 1 - i, :] = cv2.applyColorMap(
                np.array([[int(normalized * 255)]], dtype=np.uint8), 
                cv2.COLORMAP_JET
            )[0, 0]
        
        # Overlay colorbar
        image[bar_y:bar_y+bar_height, bar_x:bar_x+bar_width] = colorbar
        
        # Add labels
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 0.4
        thickness = 1
        
        # Min label (bottom)
        min_text = f"{min_depth*100:.1f}cm"
        cv2.putText(image, min_text, (bar_x + bar_width + 5, bar_y + bar_height), 
                   font, font_scale, (255, 255, 255), thickness)
        
        # Max label (top)
        max_text = f"{max_depth*100:.1f}cm"
        (tw, th), _ = cv2.getTextSize(max_text, font, font_scale, thickness)
        cv2.putText(image, max_text, (bar_x + bar_width + 5, bar_y + th), 
                   font, font_scale, (255, 255, 255), thickness)
        
        # Title
        title_text = "Depth"
        cv2.putText(image, title_text, (bar_x, bar_y - 5), 
                   font, font_scale, (255, 255, 255), thickness)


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
    """Main function to run the surface uniformity check."""
    # Initialize checker - works on any object using depth-based segmentation
    checker = SurfaceUniformityChecker(
        min_contour_area=500,
        uniformity_threshold_mm=2.0,  # 2mm variation threshold
        use_color_segmentation=False  # Use depth-based segmentation for any object
    )
    
    # Setup camera
    pipeline, config, align = setup_camera()
    
    print("Starting RealSense camera...")
    pipeline.start(config)
    
    try:
        print("Camera started!")
        print("Running in REAL-TIME mode...")
        print("Press 'q' to quit, 's' to save screenshot")
        print("Checking surface uniformity - uniform surfaces should have < 2mm depth variation")
        
        cv2.namedWindow('Depth Map Visualization', cv2.WINDOW_AUTOSIZE)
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
            
            # Segment object (using depth-based method for any object)
            mask, contour = checker.segment_object(color_image, depth_image)
            
            # Build depth map and check uniformity
            depth_map = None
            stats = None
            
            if contour is not None:
                # Build depth map (pass contour for shape analysis)
                depth_map, stats = checker.build_depth_map(depth_frame, mask, contour, return_depth_map=True)
            
            # Visualize
            result_image = checker.visualize_depth_map(
                depth_map, color_image, contour, stats
            )
            
            # Display images
            cv2.imshow('Depth Map Visualization', result_image)
            cv2.imshow('Segmentation Mask', mask)
            
            # Print statistics to console
            if stats is not None:
                print(f"\rFrame {frame_count}: "
                      f"Range: {stats['range_mm']:.2f}mm, "
                      f"Std: {stats['std_depth']*1000:.2f}mm, "
                      f"Uniform: {stats['is_uniform']}", end='', flush=True)
            
            # Handle keyboard input
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                print("\nQuitting...")
                break
            elif key == ord('s'):
                # Save screenshot
                cv2.imwrite(f'uniformity_check_{frame_count}.png', result_image)
                cv2.imwrite(f'uniformity_mask_{frame_count}.png', mask)
                print(f"\nScreenshots saved as uniformity_check_{frame_count}.png and uniformity_mask_{frame_count}.png")
            
            frame_count += 1
    
    except KeyboardInterrupt:
        print("\nInterrupted by user")
    except Exception as e:
        print(f"\nError: {e}")
        import traceback
        traceback.print_exc()
    finally:
        print("\nStopping pipeline...")
        pipeline.stop()
        cv2.destroyAllWindows()
        print("Done!")


if __name__ == "__main__":
    main()

