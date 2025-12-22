#!/usr/bin/env python3
"""Real-time Depth Viewer

This module provides real-time depth visualization and distance measurement using
the Intel RealSense D435 camera. It displays both color and depth images with
interactive distance measurement capabilities.

Features:
    - Real-time color and depth image display
    - Center point distance measurement
    - Interactive point-and-click distance measurement
    - Depth statistics (min, max, average)
    - Screenshot capture functionality
    - Colormap visualization for depth data

Usage:
    python -m src.camera.measure_distance

Controls:
    'q' - Quit the application
    's' - Save screenshot
    Click on depth image - Measure distance at clicked point

Author: EE149 Project
License: Apache 2.0. See LICENSE file in root directory.
Copyright(c) 2024 Intel Corporation. All Rights Reserved.
"""

import pyrealsense2 as rs
import numpy as np
import cv2

def main():
    # Configure depth and color streams
    pipeline = rs.pipeline()
    config = rs.config()
    
    # Get device product line for setting a supporting resolution
    pipeline_wrapper = rs.pipeline_wrapper(pipeline)
    pipeline_profile = config.resolve(pipeline_wrapper)
    device = pipeline_profile.get_device()
    device_product_line = str(device.get_info(rs.camera_info.product_line))
    
    # Configure streams
    config.enable_stream(rs.stream.depth, 640, 480, rs.format.z16, 30)
    
    # Check if RGB camera is available
    found_rgb = False
    for s in device.sensors:
        if s.get_info(rs.camera_info.name) == 'RGB Camera':
            found_rgb = True
            break
    
    if found_rgb:
        config.enable_stream(rs.stream.color, 640, 480, rs.format.bgr8, 30)
        print("RGB camera found - displaying color and depth")
    else:
        print("RGB camera not found - displaying depth only")
    
    # Start streaming
    print("Starting RealSense camera...")
    pipeline.start(config)
    
    try:
        print("Camera started! Press 'q' to quit, 's' to save screenshot")
        print("Click on the depth image to see distance at that point")
        
        # Create windows
        cv2.namedWindow('Depth Image', cv2.WINDOW_AUTOSIZE)
        if found_rgb:
            cv2.namedWindow('Color Image', cv2.WINDOW_AUTOSIZE)
        
        # Mouse callback to show distance at clicked point
        clicked_point = [None, None]
        
        def mouse_callback(event, x, y, flags, param):
            if event == cv2.EVENT_LBUTTONDOWN:
                clicked_point[0] = x
                clicked_point[1] = y
        
        cv2.setMouseCallback('Depth Image', mouse_callback)
        
        frame_count = 0
        
        while True:
            # Wait for a coherent pair of frames: depth and color
            frames = pipeline.wait_for_frames()
            depth_frame = frames.get_depth_frame()
            color_frame = frames.get_color_frame() if found_rgb else None
            
            if not depth_frame:
                continue
            
            # Convert images to numpy arrays
            depth_image = np.asanyarray(depth_frame.get_data())
            color_image = np.asanyarray(color_frame.get_data()) if color_frame else None
            
            # Apply colormap on depth image (image must be converted to 8-bit per pixel first)
            depth_colormap = cv2.applyColorMap(
                cv2.convertScaleAbs(depth_image, alpha=0.03), 
                cv2.COLORMAP_JET
            )
            
            # Get depth scale
            depth_scale = depth_frame.get_units()
            
            # Get center point distance
            center_x = depth_frame.get_width() // 2
            center_y = depth_frame.get_height() // 2
            center_distance = depth_frame.get_distance(center_x, center_y)
            
            # Add text overlay with distance information
            font = cv2.FONT_HERSHEY_SIMPLEX
            font_scale = 0.7
            color = (255, 255, 255)
            thickness = 2
            
            # Center point distance
            if center_distance > 0:
                text = f"Center Distance: {center_distance:.3f} m"
                cv2.putText(depth_colormap, text, (10, 30), font, font_scale, color, thickness)
            else:
                cv2.putText(depth_colormap, "Center: No data", (10, 30), font, font_scale, color, thickness)
            
            # Draw crosshair at center
            cv2.line(depth_colormap, 
                    (center_x - 20, center_y), 
                    (center_x + 20, center_y), 
                    (255, 255, 255), 2)
            cv2.line(depth_colormap, 
                    (center_x, center_y - 20), 
                    (center_x, center_y + 20), 
                    (255, 255, 255), 2)
            
            # Show distance at clicked point
            if clicked_point[0] is not None and clicked_point[1] is not None:
                x, y = clicked_point[0], clicked_point[1]
                if 0 <= x < depth_frame.get_width() and 0 <= y < depth_frame.get_height():
                    distance = depth_frame.get_distance(x, y)
                    if distance > 0:
                        text = f"Point ({x}, {y}): {distance:.3f} m"
                        cv2.putText(depth_colormap, text, (10, 60), font, font_scale, (0, 255, 0), thickness)
                        # Draw circle at clicked point
                        cv2.circle(depth_colormap, (x, y), 5, (0, 255, 0), -1)
            
            # Add frame counter
            frame_count += 1
            cv2.putText(depth_colormap, f"Frame: {frame_count}", 
                       (10, depth_frame.get_height() - 10), 
                       font, 0.5, (255, 255, 255), 1)
            
            # Calculate and display statistics
            valid_mask = depth_image > 0
            if np.any(valid_mask):
                valid_depths = depth_image[valid_mask].astype(np.float32) * depth_scale
                min_depth = np.min(valid_depths)
                max_depth = np.max(valid_depths)
                avg_depth = np.mean(valid_depths)
                
                stats_text = f"Min: {min_depth:.2f}m | Max: {max_depth:.2f}m | Avg: {avg_depth:.2f}m"
                cv2.putText(depth_colormap, stats_text, 
                           (10, depth_frame.get_height() - 30), 
                           font, 0.5, (255, 255, 255), 1)
            
            # Show images
            cv2.imshow('Depth Image', depth_colormap)
            
            if color_image is not None:
                # Add distance overlay on color image too
                if center_distance > 0:
                    cv2.putText(color_image, f"Center: {center_distance:.3f} m", 
                               (10, 30), font, font_scale, (0, 255, 0), thickness)
                # Draw crosshair
                cv2.line(color_image, 
                        (center_x - 20, center_y), 
                        (center_x + 20, center_y), 
                        (0, 255, 0), 2)
                cv2.line(color_image, 
                        (center_x, center_y - 20), 
                        (center_x, center_y + 20), 
                        (0, 255, 0), 2)
                
                cv2.imshow('Color Image', color_image)
            
            # Handle keyboard input
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                print("\nQuitting...")
                break
            elif key == ord('s'):
                # Save screenshot
                cv2.imwrite(f'depth_screenshot_{frame_count}.png', depth_colormap)
                if color_image is not None:
                    cv2.imwrite(f'color_screenshot_{frame_count}.png', color_image)
                print(f"Screenshots saved as depth_screenshot_{frame_count}.png")
    
    except KeyboardInterrupt:
        print("\nInterrupted by user")
    except Exception as e:
        print(f"\nError: {e}")
        import traceback
        traceback.print_exc()
    finally:
        # Stop streaming
        print("Stopping pipeline...")
        pipeline.stop()
        cv2.destroyAllWindows()
        print("Done!")

if __name__ == "__main__":
    main()


