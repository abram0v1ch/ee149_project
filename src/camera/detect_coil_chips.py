#!/usr/bin/env python3
"""
License: Apache 2.0. See LICENSE file in root directory.
Copyright(c) 2024 Intel Corporation. All Rights Reserved.

Wooden Coil Chip Detector - Width Profile Method
=================================================
Detects chips by analyzing the WIDTH PROFILE along the coil.

Strategy:
1. Segment coil using color
2. Find main axis (centerline)
3. For each position along the coil, measure perpendicular distance to contour
4. A chip creates a SPIKE in the width profile (coil is wider there)
5. Compare spike size to segment length to determine if it's a defect

This works regardless of whether the chip faces toward or away from the camera.
"""

import pyrealsense2 as rs
import numpy as np
import cv2
from typing import Tuple, Optional, List
from dataclasses import dataclass


@dataclass
class ChipInfo:
    """Information about a detected chip."""
    position_along_axis: float    # Where along the coil (0-1)
    perpendicular_extent: float   # How far it sticks out (pixels)
    extent_mm: float              # How far it sticks out (mm)
    contour_point: Tuple[int, int]  # Point on contour where chip is
    is_defect: bool


@dataclass 
class CoilAnalysis:
    """Results of coil analysis."""
    contour: np.ndarray
    mask: np.ndarray
    center: Tuple[float, float]
    angle: float                  # Degrees
    coil_width_px: float
    coil_length_px: float
    segment_length_px: float
    width_profile: np.ndarray     # Width at each position along axis
    baseline_width: float         # Expected width (median)
    chips: List[ChipInfo]
    has_defect: bool
    worst_chip_ratio: float


class CoilChipDetector:
    """Detector using width profile analysis."""
    
    def __init__(self,
                 chip_threshold_ratio: float = 1.0,
                 width_anomaly_threshold: float = 1.3,  # 30% wider than baseline
                 min_chip_pixels: int = 10,
                 lower_hsv: Tuple[int, int, int] = (10, 30, 80),
                 upper_hsv: Tuple[int, int, int] = (35, 180, 220)):
        """
        Args:
            chip_threshold_ratio: Chip length / segment length to flag as defect
            width_anomaly_threshold: Ratio of local width to baseline to detect chip
            min_chip_pixels: Minimum protrusion in pixels to consider
            lower_hsv, upper_hsv: HSV range for coil color
        """
        self.chip_threshold_ratio = chip_threshold_ratio
        self.width_anomaly_threshold = width_anomaly_threshold
        self.min_chip_pixels = min_chip_pixels
        self.lower_hsv = np.array(lower_hsv)
        self.upper_hsv = np.array(upper_hsv)
        self._last_chips_mask = None
        self._last_core_mask = None  # For debugging
        self._last_protrusion_mask = None  # All protrusion points before filtering
        
        # Temporal smoothing for stability
        self._defect_history = []  # History of defect states
        self._chip_ratios_history = []  # History of chip ratios
        self._segment_length_history = []  # History of segment lengths
        self._history_size = 10  # Number of frames to average
        self._hysteresis_threshold = 7  # Need 7/10 frames to change state
    
    def _measure_segment_length(self, contour: np.ndarray, center: Tuple[float, float], 
                                angle: float, coil_width: float, coil_length: float) -> float:
        """
        Measure actual segment length from the twist pattern.
        """
        angle_rad = np.radians(angle)
        axis_dir = np.array([np.cos(angle_rad), np.sin(angle_rad)])
        perp_dir = np.array([-np.sin(angle_rad), np.cos(angle_rad)])
        
        contour_points = contour.reshape(-1, 2).astype(float)
        vecs = contour_points - np.array(center)
        along = np.dot(vecs, axis_dir)
        perp = np.abs(np.dot(vecs, perp_dir))
        
        min_along = np.min(along)
        max_along = np.max(along)
        extent = max_along - min_along
        
        # Sample width profile along the coil
        num_samples = 100
        width_profile = np.zeros(num_samples)
        for i, (a, p) in enumerate(zip(along, perp)):
            idx = int((a - min_along) / extent * num_samples)
            idx = np.clip(idx, 0, num_samples - 1)
            if p > width_profile[idx]:
                width_profile[idx] = p
        
        # Find periodic pattern (twist segments) using autocorrelation
        # The twist creates periodic peaks in width
        if len(width_profile) > 10:
            # Smooth the profile
            smoothed = cv2.GaussianBlur(width_profile.reshape(-1, 1), (5, 1), 0).flatten()
            
            # Find local maxima (peaks of twist pattern)
            peaks = []
            for i in range(1, len(smoothed) - 1):
                if smoothed[i] > smoothed[i-1] and smoothed[i] > smoothed[i+1]:
                    if smoothed[i] > np.percentile(smoothed, 60):  # Significant peak
                        peaks.append(i)
            
            if len(peaks) >= 3:
                # Calculate spacing between peaks
                spacings = np.diff(peaks)
                # Filter outliers
                if len(spacings) > 2:
                    q1, q3 = np.percentile(spacings, [25, 75])
                    iqr = q3 - q1
                    valid = spacings[(spacings >= q1 - iqr) & (spacings <= q3 + iqr)]
                    if len(valid) > 0:
                        avg_spacing = np.median(valid)
                        # Convert to pixels
                        segment_px = avg_spacing * extent / num_samples
                        return max(segment_px, coil_width * 0.8)  # At least 80% of width
        
        # Fallback: use coil width as estimate
        return coil_width * 1.0
    
    def segment_coil(self, color_image: np.ndarray) -> Tuple[np.ndarray, Optional[np.ndarray]]:
        """
        Segment coil using robust edge-based method (less sensitive to lighting).
        Combines multiple methods for reliability.
        """
        gray = cv2.cvtColor(color_image, cv2.COLOR_BGR2GRAY)
        
        # Method 1: Adaptive thresholding (multiple block sizes for robustness)
        adaptive1 = cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, 
            cv2.THRESH_BINARY_INV, 11, 2
        )
        adaptive2 = cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, 
            cv2.THRESH_BINARY_INV, 15, 3
        )
        
        # Method 2: Otsu thresholding
        _, otsu = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        
        # Method 3: Canny edges + fill
        blurred = cv2.GaussianBlur(gray, (5, 5), 0)
        edges = cv2.Canny(blurred, 30, 100)  # Lower thresholds for more edges
        edges_dilated = cv2.dilate(edges, np.ones((5, 5), np.uint8), iterations=3)
        
        # Combine all methods
        combined = cv2.bitwise_or(adaptive1, adaptive2)
        combined = cv2.bitwise_or(combined, otsu)
        combined = cv2.bitwise_or(combined, edges_dilated)
        
        # Clean up more aggressively
        kernel = np.ones((5, 5), np.uint8)
        combined = cv2.morphologyEx(combined, cv2.MORPH_CLOSE, kernel, iterations=4)
        combined = cv2.morphologyEx(combined, cv2.MORPH_OPEN, kernel, iterations=2)
        
        # Also try HSV with wider range
        hsv = cv2.cvtColor(color_image, cv2.COLOR_BGR2HSV)
        hsv_mask = cv2.inRange(hsv, self.lower_hsv, self.upper_hsv)
        hsv_mask = cv2.morphologyEx(hsv_mask, cv2.MORPH_CLOSE, kernel, iterations=3)
        hsv_mask = cv2.morphologyEx(hsv_mask, cv2.MORPH_OPEN, kernel, iterations=1)
        
        # Use whichever gives better result (larger area, but reasonable)
        combined_area = np.sum(combined > 0)
        hsv_area = np.sum(hsv_mask > 0)
        total_area = gray.shape[0] * gray.shape[1]
        
        # Prefer method with reasonable area (not too small, not too large)
        if hsv_area > combined_area * 0.3 and hsv_area < total_area * 0.3:
            mask = hsv_mask
        elif combined_area > 100 and combined_area < total_area * 0.3:
            mask = combined
        elif hsv_area > 100:
            mask = hsv_mask
        else:
            mask = combined
        
        # Find contours
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        if not contours:
            return mask, None
        
        # Filter contours by multiple criteria to find the coil (not background)
        img_h, img_w = color_image.shape[:2]
        img_center = (img_w / 2, img_h / 2)
        
        # First, check which contours overlap with HSV mask (coil color)
        # This helps filter out non-wooden background objects
        hsv = cv2.cvtColor(color_image, cv2.COLOR_BGR2HSV)
        hsv_mask = cv2.inRange(hsv, self.lower_hsv, self.upper_hsv)
        
        best_contour = None
        best_score = 0
        
        for contour in contours:
            area = cv2.contourArea(contour)
            if area < 1000:  # Too small (increased from 500)
                continue
            
            rect = cv2.minAreaRect(contour)
            center = rect[0]
            (w, h) = rect[1]
            
            if w <= 0 or h <= 0:
                continue
            
            # Criterion 1: Aspect ratio (coil is long and thin)
            aspect_ratio = max(w, h) / min(w, h)
            if aspect_ratio < 4.0:  # Must be at least 4:1 (increased from 3.0)
                continue
            
            # Criterion 2: Size (reasonable for a coil)
            coil_length = max(w, h)
            coil_width = min(w, h)
            if coil_length < 150 or coil_length > img_w * 0.95:  # Reasonable length
                continue
            if coil_width < 15 or coil_width > img_h * 0.25:  # Reasonable width
                continue
            
            # Criterion 3: Position (coil usually near center, not at extreme edges)
            dist_from_center = np.sqrt((center[0] - img_center[0])**2 + (center[1] - img_center[1])**2)
            max_dist = min(img_w, img_h) * 0.45  # Within 45% of image center
            if dist_from_center > max_dist:
                continue
            
            # Criterion 4: Color overlap with HSV (coil should be tan/brown)
            # Check how much of this contour overlaps with the HSV mask
            contour_mask = np.zeros_like(mask)
            cv2.drawContours(contour_mask, [contour], -1, 255, -1)
            overlap = cv2.bitwise_and(contour_mask, hsv_mask)
            overlap_ratio = np.sum(overlap > 0) / max(area, 1)
            if overlap_ratio < 0.3:  # At least 30% should match coil color
                continue
            
            # Criterion 5: Orientation (coils are usually horizontal)
            angle = rect[2]
            # Normalize angle to 0-90
            if angle < -45:
                angle += 90
            angle = abs(angle)
            # Prefer horizontal (angle near 0)
            orientation_score = 1.0 - (angle / 90.0) * 0.7  # Strong preference for horizontal
            if orientation_score < 0.5:  # Skip if too vertical
                continue
            
            # Criterion 6: Solidity (filled ratio)
            hull = cv2.convexHull(contour)
            hull_area = cv2.contourArea(hull)
            if hull_area > 0:
                solidity = area / hull_area
                if solidity < 0.7:  # Coil should be fairly solid, not too irregular
                    continue
            
            # Score: prefer longer, thinner, more centered, horizontal, color-matching contours
            score = (aspect_ratio * coil_length * orientation_score * overlap_ratio * 
                    (1.0 - dist_from_center / max(img_w, img_h)))
            
            if score > best_score:
                best_score = score
                best_contour = contour
        
        if best_contour is None:
            return mask, None
        
        clean_mask = np.zeros_like(mask)
        cv2.drawContours(clean_mask, [best_contour], -1, 255, -1)
        
        return clean_mask, best_contour
    
    def detect_protrusions(self, mask: np.ndarray, contour: np.ndarray) -> Tuple[List[ChipInfo], np.ndarray]:
        """
        Detect chips using CONVEX HULL difference method.
        A smooth coil has a convex hull close to its contour.
        Chips create significant differences between hull and contour.
        """
        chips: List[ChipInfo] = []

        rect = cv2.minAreaRect(contour)
        center = rect[0]
        (w, h) = rect[1]
        angle = rect[2]

        if w > h:
            coil_width = h
            coil_length = w
        else:
            coil_width = w
            coil_length = h

        # Get convex hull
        hull = cv2.convexHull(contour)
        hull_points = hull.reshape(-1, 2).astype(float)
        contour_points = contour.reshape(-1, 2).astype(float)

        # Create a "smoothed" version using morphological opening
        # Use smaller kernel to be more sensitive to defects
        # The core should represent the "expected" smooth shape, but not be too tight
        kernel_size = max(3, int(coil_width * 0.15))  # 15% of width, minimum 3px (reduced from 18%)
        if kernel_size % 2 == 0:
            kernel_size += 1
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kernel_size, kernel_size))
        
        # Light opening: erode then dilate back
        # This creates a "core" that represents the expected smooth shape
        core_mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=1)
        
        # If core mask is too small (< 50% of original), the opening was too aggressive
        # Fall back to an even less aggressive approach
        if np.sum(core_mask) < np.sum(mask) * 0.5:
            # Use even smaller kernel
            kernel_size = max(3, int(coil_width * 0.10))
            if kernel_size % 2 == 0:
                kernel_size += 1
            kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kernel_size, kernel_size))
            core_mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=1)
        
        # Find core contour
        core_contours, _ = cv2.findContours(core_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not core_contours:
            return chips, np.zeros_like(mask)
        
        core_contour = max(core_contours, key=cv2.contourArea)
        core_points = core_contour.reshape(-1, 2).astype(float)
        
        # Store for debugging
        self._last_core_mask = core_mask
        
        # For each contour point, measure distance to core contour
        # Points far from core are protrusions
        protrusion_distances = []
        protrusion_indices = []
        
        for i, cp in enumerate(contour_points):
            # Distance to core contour
            dist = cv2.pointPolygonTest(core_contour, (float(cp[0]), float(cp[1])), True)
            # Negative distance = outside core (protrusion)
            # Lower threshold to catch smaller chips
            min_dist = max(4, coil_width * 0.07)  # 4px or 7% of width
            if dist < -min_dist:
                protrusion_distances.append(abs(dist))
                protrusion_indices.append(i)
            else:
                protrusion_distances.append(0)
        
        # Store all protrusion points for debugging
        protrusion_mask = np.zeros_like(mask)
        for idx in protrusion_indices:
            pt = contour_points[idx]
            cv2.circle(protrusion_mask, (int(pt[0]), int(pt[1])), 2, 255, -1)
        self._last_protrusion_mask = protrusion_mask
        
        if len(protrusion_indices) == 0:
            return chips, np.zeros_like(mask)

        # Filter protrusions: must exceed threshold
        # Balanced threshold: sensitive enough for real defects, but filters noise
        threshold = max(6, coil_width * 0.10)  # 6px or 10% of width
        
        valid_protrusions = []
        for idx in protrusion_indices:
            # No end-zone filtering - chips can occur anywhere including ends
            if protrusion_distances[idx] > threshold:
                valid_protrusions.append((idx, protrusion_distances[idx]))
        
        if len(valid_protrusions) == 0:
            return chips, np.zeros_like(mask)
        
        # Sanity check: if too many points are protrusions (>30% of contour), 
        # the core mask is probably wrong (too small) - reject to avoid false positives
        # Increased to 30% to allow for more natural variation
        if len(valid_protrusions) > len(contour_points) * 0.30:
            return chips, np.zeros_like(mask)

        # Group nearby protrusion points
        # Use a larger gap tolerance to group chips that might have small gaps
        valid_protrusions.sort(key=lambda x: x[0])  # Sort by index
        groups = []
        current = [valid_protrusions[0]]
        
        # Gap tolerance: allow up to 30 contour points between protrusion points
        # This helps group chips that might have small gaps due to noise
        gap_tolerance = max(30, int(len(contour_points) * 0.05))  # 30 points or 5% of contour
        
        for idx, dist in valid_protrusions[1:]:
            prev_idx = current[-1][0]
            # Calculate distance along contour (handle wrap-around)
            gap = min(abs(idx - prev_idx), len(contour_points) - abs(idx - prev_idx))
            if gap <= gap_tolerance:
                current.append((idx, dist))
            else:
                # Start new group
                if len(current) >= 1:
                    groups.append(current)
                current = [(idx, dist)]
        
        # Add final group
        if len(current) >= 1:
            groups.append(current)

        chips_mask = np.zeros_like(mask)
        for grp in groups:
            # Get the points in this protrusion group
            group_indices = [idx for idx, _ in grp]
            group_points = contour_points[group_indices]
            
            # Get max perpendicular distance (how far chip protrudes from core)
            max_perp_dist = max(d for _, d in grp)
            max_idx = max(grp, key=lambda x: x[1])[0]
            
            # Measure chip length: use perpendicular distance as primary measure
            # Chips extend outward from the coil, so perpendicular distance is most relevant
            # For multiple points, also consider the spread along the contour
            if len(group_indices) >= 2:
                # Calculate how spread out the points are along the contour
                sorted_indices = sorted(group_indices)
                span_start = sorted_indices[0]
                span_end = sorted_indices[-1]
                span_gap = min(abs(span_end - span_start), 
                              len(contour_points) - abs(span_end - span_start))
                
                # Calculate average distance between consecutive points
                arc_length = 0.0
                for i in range(len(sorted_indices) - 1):
                    idx1 = sorted_indices[i]
                    idx2 = sorted_indices[i + 1]
                    if abs(idx2 - idx1) > len(contour_points) / 2:
                        continue
                    pt1 = contour_points[idx1]
                    pt2 = contour_points[idx2]
                    arc_length += np.linalg.norm(pt2 - pt1)
                
                # Chip length = perpendicular extent (how far it sticks out) 
                # PLUS some consideration for spread along contour
                # Use generous multiplier: perpendicular distance * 4.0
                # This accounts for chips that extend at angles
                chip_length = max_perp_dist * 4.0
                
                # If points are spread out along contour, the chip is longer
                if span_gap > 0 and arc_length > 0:
                    # Add a portion of the arc length
                    chip_length = max(chip_length, max_perp_dist * 3.0 + arc_length * 0.5)
            else:
                # Single point: use perpendicular distance * 4.0
                # This represents the chip extending outward from the core
                chip_length = max_perp_dist * 4.0
            
            # Cap at reasonable maximum to prevent false positives from bad segmentation
            chip_length = min(chip_length, coil_width * 4.0)
            
            # Filter: chip must meet minimum size
            # Very lenient threshold - if a protrusion is detected, it's likely a chip
            # Only filter out tiny noise
            min_chip_size = max(5, coil_width * 0.05)  # 5px or 5% of width (very lenient)
            if chip_length < min_chip_size:
                continue
            
            # If we have a significant protrusion (above threshold), it's likely a real chip
            # Don't over-filter - trust the detection

            cx, cy = int(contour_points[max_idx][0]), int(contour_points[max_idx][1])
            chips.append(ChipInfo(
                position_along_axis=0,
                perpendicular_extent=chip_length,  # Chip length (bounding box diagonal)
                extent_mm=0,
                contour_point=(cx, cy),
                is_defect=False
            ))
            # Draw the protrusion region
            for idx in group_indices:
                pt = contour_points[idx]
                cv2.circle(chips_mask, (int(pt[0]), int(pt[1])), 3, 255, -1)

        return chips, chips_mask
    
    def analyze_width_profile(self, contour: np.ndarray, 
                               depth_frame: Optional[rs.depth_frame] = None) -> CoilAnalysis:
        """
        Analyze the width profile along the coil to detect chips.
        
        Key insight: The twist pattern creates PERIODIC width variations (normal).
        A chip is a LOCALIZED spike that exceeds the local neighborhood.
        """
        # Get oriented bounding box
        rect = cv2.minAreaRect(contour)
        center, (w, h), angle = rect
        
        # Ensure consistent orientation (length > width)
        if w > h:
            coil_width, coil_length = h, w
        else:
            coil_width, coil_length = w, h
            angle += 90
        
        angle_rad = np.radians(angle)
        
        # Unit vectors
        axis_dir = np.array([np.cos(angle_rad), np.sin(angle_rad)])
        perp_dir = np.array([-np.sin(angle_rad), np.cos(angle_rad)])
        
        # Get contour points
        points = contour.reshape(-1, 2).astype(float)
        
        # Project points
        vecs = points - np.array(center)
        proj_along = np.dot(vecs, axis_dir)
        proj_perp = np.dot(vecs, perp_dir)
        
        min_along, max_along = proj_along.min(), proj_along.max()
        coil_extent = max_along - min_along
        
        if coil_extent < 10:
            return None
        
        normalized_pos = (proj_along - min_along) / coil_extent
        
        # Build width profile with more resolution
        num_slices = 200
        width_profile = np.zeros(num_slices)
        slice_points = [[] for _ in range(num_slices)]
        
        for i, (pos, perp, pt) in enumerate(zip(normalized_pos, proj_perp, points)):
            slice_idx = min(int(pos * num_slices), num_slices - 1)
            slice_points[slice_idx].append((abs(perp), tuple(pt.astype(int))))
            if abs(perp) > width_profile[slice_idx]:
                width_profile[slice_idx] = abs(perp)
        
        # Fill gaps (slices with no points)
        for i in range(num_slices):
            if width_profile[i] == 0 and i > 0:
                width_profile[i] = width_profile[i-1]
        
        # Baseline: use percentile to ignore outliers (chips)
        valid_widths = width_profile[width_profile > 0]
        if len(valid_widths) == 0:
            baseline_width = coil_width / 2
        else:
            # Use 70th percentile as baseline - most points are normal
            baseline_width = np.percentile(valid_widths, 70)
        
        # Segment length: ~1.5x coil width
        segment_length_px = coil_width * 1.2  # Balanced sensitivity
        
        # CHIP DETECTION: Find points that exceed baseline significantly
        chips = []
        
        # Smooth the profile to find local trend
        kernel_size = max(5, num_slices // 20)
        if kernel_size % 2 == 0:
            kernel_size += 1
        smoothed = cv2.GaussianBlur(width_profile.reshape(-1, 1), (kernel_size, 1), 0).flatten()
        
        # Deviation from local trend
        deviation = width_profile - smoothed
        
        # Threshold: how much wider than baseline to trigger
        # Use absolute minimum of 5px OR percentage of baseline
        threshold = max(5, baseline_width * (self.width_anomaly_threshold - 1.0))
        
        # Minimal end zone - only exclude very tips (2%)
        end_zone = int(num_slices * 0.02)
        
        i = end_zone
        while i < num_slices - end_zone:
            # Check for spike: significantly above baseline
            excess = width_profile[i] - baseline_width
            is_spike = excess > threshold
            
            if is_spike:
                # Found spike - trace its extent
                start_i = i
                max_extent = width_profile[i]
                max_idx = i
                
                while i < num_slices - end_zone and width_profile[i] > baseline_width + threshold * 0.5:
                    if width_profile[i] > max_extent:
                        max_extent = width_profile[i]
                        max_idx = i
                    i += 1
                
                end_i = i
                
                # Get the point with maximum extent
                max_point = None
                if slice_points[max_idx]:
                    max_point = max(slice_points[max_idx], key=lambda x: x[0])[1]
                else:
                    # Search nearby slices
                    for si in range(max(start_i, 0), min(end_i + 1, num_slices)):
                        if slice_points[si]:
                            candidate = max(slice_points[si], key=lambda x: x[0])
                            if max_point is None or candidate[0] > max_extent * 0.9:
                                max_point = candidate[1]
                
                chip_excess = max_extent - baseline_width
                
                if chip_excess >= self.min_chip_pixels and max_point is not None:
                    chips.append(ChipInfo(
                        position_along_axis=(start_i + end_i) / 2 / num_slices,
                        perpendicular_extent=chip_excess,
                        extent_mm=0,
                        contour_point=max_point,
                        is_defect=False
                    ))
            else:
                i += 1
        
        # Determine defects
        worst_ratio = 0.0
        for chip in chips:
            ratio = chip.perpendicular_extent / segment_length_px if segment_length_px > 0 else 0
            if ratio > worst_ratio:
                worst_ratio = ratio
            if ratio >= self.chip_threshold_ratio:
                chip.is_defect = True
        
        has_defect = any(c.is_defect for c in chips)
        
        # Create mask with correct size
        h, w = color_image.shape[:2]
        mask = np.zeros((h, w), dtype=np.uint8)
        cv2.drawContours(mask, [contour], -1, 255, -1)
        
        return CoilAnalysis(
            contour=contour,
            mask=mask,
            center=center,
            angle=angle,
            coil_width_px=coil_width,
            coil_length_px=coil_length,
            segment_length_px=segment_length_px,
            width_profile=width_profile,
            baseline_width=baseline_width,
            chips=chips,
            has_defect=has_defect,
            worst_chip_ratio=worst_ratio
        )
    
    def analyze(self, color_image: np.ndarray, 
                depth_frame: Optional[rs.depth_frame] = None) -> Optional[CoilAnalysis]:
        """Full analysis pipeline using morphological chip detection."""
        mask, contour = self.segment_coil(color_image)
        
        if contour is None:
            return None
        
        # Get coil geometry
        rect = cv2.minAreaRect(contour)
        center, (w, h), angle = rect
        if w > h:
            coil_width, coil_length = h, w
        else:
            coil_width, coil_length = w, h
            angle += 90
        
        # Measure segment length from twist pattern
        raw_segment_length = self._measure_segment_length(contour, center, angle, coil_width, coil_length)
        
        # Smooth segment length over time for stability
        self._segment_length_history.append(raw_segment_length)
        if len(self._segment_length_history) > self._history_size:
            self._segment_length_history.pop(0)
        
        if len(self._segment_length_history) >= 3:
            segment_length_px = np.median(self._segment_length_history[-5:])  # Median of last 5
        else:
            segment_length_px = raw_segment_length
        
        # Detect chips
        chips, chips_mask = self.detect_protrusions(mask, contour)
        
        # Store chips_mask for visualization
        self._last_chips_mask = chips_mask
        
        # Determine defects: chip length vs segment length
        worst_ratio = 0.0
        for chip in chips:
            ratio = chip.perpendicular_extent / segment_length_px if segment_length_px > 0 else 0
            if ratio > worst_ratio:
                worst_ratio = ratio
            if ratio >= self.chip_threshold_ratio:
                chip.is_defect = True
        
        # TEMPORAL SMOOTHING for stability
        # Add to history
        self._chip_ratios_history.append(worst_ratio)
        if len(self._chip_ratios_history) > self._history_size:
            self._chip_ratios_history.pop(0)
        
        # Use median of recent ratios (more robust than mean)
        if len(self._chip_ratios_history) >= 3:
            smoothed_ratio = np.median(self._chip_ratios_history[-5:])  # Last 5 frames
        else:
            smoothed_ratio = worst_ratio
        
        # If current frame has no chips, be more aggressive about clearing defect state
        # This prevents false positives from persisting
        if len(chips) == 0:
            # Clear history faster if we see multiple clean frames
            if len(self._chip_ratios_history) >= 3:
                recent_clean = sum(1 for r in self._chip_ratios_history[-3:] if r < self.chip_threshold_ratio * 0.5)
                if recent_clean >= 2:
                    # Clear most of history to reset faster
                    self._chip_ratios_history = self._chip_ratios_history[-2:]
                    smoothed_ratio = worst_ratio  # Use current (0.0)
        
        # Determine defect state with hysteresis
        current_has_defect = smoothed_ratio >= self.chip_threshold_ratio
        self._defect_history.append(current_has_defect)
        if len(self._defect_history) > self._history_size:
            self._defect_history.pop(0)
        
        # Require consistent detection before changing state
        # But be more responsive to clearing defects (fewer frames needed to clear)
        if len(self._defect_history) >= self._hysteresis_threshold:
            defect_count = sum(self._defect_history[-self._hysteresis_threshold:])
            # Need majority to be defects to flag as defect
            has_defect = defect_count >= (self._hysteresis_threshold // 2 + 1)
            
            # If current frame clearly has no defect, require fewer frames to clear
            if not current_has_defect and smoothed_ratio < self.chip_threshold_ratio * 0.3:
                # Only need 3 out of last 5 to be clear to reset
                recent_clear = sum(1 for d in self._defect_history[-5:] if not d)
                if recent_clear >= 3:
                    has_defect = False
        else:
            # Not enough history yet, use current state
            has_defect = current_has_defect
        
        # Update chip defect flags based on smoothed ratio
        for chip in chips:
            ratio = chip.perpendicular_extent / segment_length_px if segment_length_px > 0 else 0
            chip.is_defect = ratio >= self.chip_threshold_ratio
        
        # Use smoothed ratio for display
        worst_ratio = smoothed_ratio
        
        # Build dummy width profile for display
        width_profile = np.ones(100) * (coil_width / 2)
        
        analysis = CoilAnalysis(
            contour=contour,
            mask=mask,
            center=center,
            angle=angle,
            coil_width_px=coil_width,
            coil_length_px=coil_length,
            segment_length_px=segment_length_px,
            width_profile=width_profile,
            baseline_width=coil_width / 2,
            chips=chips,
            has_defect=has_defect,
            worst_chip_ratio=worst_ratio
        )
        
        # If we have depth, convert chip extents to mm
        if depth_frame is not None:
            depth_scale = depth_frame.get_units()
            intrinsics = depth_frame.profile.as_video_stream_profile().intrinsics
            
            depth_image = np.asanyarray(depth_frame.get_data())
            coil_depths = depth_image[mask > 0]
            valid_depths = coil_depths[coil_depths > 0]
            
            if len(valid_depths) > 0:
                avg_depth = np.median(valid_depths) * depth_scale
                px_to_mm = avg_depth * 1000 / intrinsics.fx
                
                for chip in chips:
                    chip.extent_mm = chip.perpendicular_extent * px_to_mm
        
        return analysis
    
    def draw_visualization(self, image: np.ndarray, 
                          analysis: Optional[CoilAnalysis]) -> np.ndarray:
        """Draw results on image."""
        result = image.copy()
        
        if analysis is None:
            cv2.putText(result, "No coil detected", (20, 40),
                       cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 255), 2)
            return result
        
        # Draw contour
        cv2.drawContours(result, [analysis.contour], -1, (0, 255, 0), 2)
        
        # Draw core contour (expected shape) for debugging
        if hasattr(self, '_last_core_mask') and self._last_core_mask is not None:
            core_contours, _ = cv2.findContours(self._last_core_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            if core_contours:
                cv2.drawContours(result, core_contours, -1, (255, 0, 255), 1)  # Magenta for core
        
        # Draw centerline
        angle_rad = np.radians(analysis.angle)
        axis_dir = np.array([np.cos(angle_rad), np.sin(angle_rad)])
        p1 = (int(analysis.center[0] - axis_dir[0] * analysis.coil_length_px/2),
              int(analysis.center[1] - axis_dir[1] * analysis.coil_length_px/2))
        p2 = (int(analysis.center[0] + axis_dir[0] * analysis.coil_length_px/2),
              int(analysis.center[1] + axis_dir[1] * analysis.coil_length_px/2))
        cv2.line(result, p1, p2, (255, 255, 0), 1)
        
        # Draw chips
        for chip in analysis.chips:
            color = (0, 0, 255) if chip.is_defect else (0, 255, 255)
            
            # Draw circle at chip location
            cv2.circle(result, chip.contour_point, 8, color, -1)
            
            # Draw line from center to chip point
            cv2.line(result, (int(analysis.center[0]), int(analysis.center[1])),
                    chip.contour_point, color, 2)
            
            # Label - perpendicular_extent is already the excess
            ratio = chip.perpendicular_extent / analysis.segment_length_px if analysis.segment_length_px > 0 else 0
            if chip.extent_mm > 0:
                label = f"{chip.extent_mm:.1f}mm ({ratio:.2f}x)"
            else:
                label = f"+{chip.perpendicular_extent:.0f}px ({ratio:.2f}x)"
            cv2.putText(result, label, 
                       (chip.contour_point[0] + 10, chip.contour_point[1]),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)
        
        # Info panel
        panel_h, panel_w = 200, 380
        overlay = result.copy()
        cv2.rectangle(overlay, (10, 10), (panel_w, panel_h), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.7, result, 0.3, 0, result)
        
        y = 35
        font = cv2.FONT_HERSHEY_SIMPLEX
        
        # Status
        if analysis.has_defect:
            cv2.putText(result, "DEFECT!", (20, y), font, 1.0, (0, 0, 255), 3)
        else:
            cv2.putText(result, "ACCEPTABLE", (20, y), font, 1.0, (0, 255, 0), 2)
        y += 35
        
        # Info
        cv2.putText(result, f"Coil width: {analysis.coil_width_px:.0f}px", 
                   (20, y), font, 0.5, (255, 255, 255), 1)
        y += 20
        cv2.putText(result, f"Segment length: {analysis.segment_length_px:.0f}px", 
                   (20, y), font, 0.5, (255, 255, 255), 1)
        y += 20
        
        num_defects = sum(1 for c in analysis.chips if c.is_defect)
        cv2.putText(result, f"Chips: {len(analysis.chips)}, Defects: {num_defects}", 
                   (20, y), font, 0.5, (255, 255, 255), 1)
        y += 20
        
        color = (0, 0, 255) if analysis.worst_chip_ratio >= self.chip_threshold_ratio else (0, 255, 0)
        cv2.putText(result, f"Worst ratio: {analysis.worst_chip_ratio:.2f}x", 
                   (20, y), font, 0.5, color, 1)
        y += 20
        
        cv2.putText(result, f"Threshold: {self.chip_threshold_ratio:.1f}x | Sensitivity: {self.width_anomaly_threshold:.1f}x", 
                   (20, y), font, 0.4, (200, 200, 200), 1)
        
        # HSV at bottom
        hsv_text = f"HSV: [{self.lower_hsv[0]},{self.lower_hsv[1]},{self.lower_hsv[2]}]-[{self.upper_hsv[0]},{self.upper_hsv[1]},{self.upper_hsv[2]}]"
        cv2.putText(result, hsv_text, (10, result.shape[0] - 10),
                   font, 0.4, (255, 255, 255), 1)
        
        return result
    
    def draw_width_profile(self, analysis: CoilAnalysis, height: int = 100) -> np.ndarray:
        """Draw the width profile as a graph."""
        width = len(analysis.width_profile) * 4
        graph = np.zeros((height, width, 3), dtype=np.uint8)
        
        # Normalize profile for display
        max_width = max(analysis.width_profile.max(), analysis.baseline_width * 1.5)
        if max_width == 0:
            return graph
        
        # Draw baseline
        baseline_y = int(height - (analysis.baseline_width / max_width) * height)
        cv2.line(graph, (0, baseline_y), (width, baseline_y), (0, 255, 0), 1)
        
        # Draw threshold
        thresh_y = int(height - (analysis.baseline_width * self.width_anomaly_threshold / max_width) * height)
        cv2.line(graph, (0, thresh_y), (width, thresh_y), (0, 255, 255), 1)
        
        # Draw profile
        for i, w in enumerate(analysis.width_profile):
            x = i * 4
            y = int(height - (w / max_width) * height)
            color = (0, 0, 255) if w > analysis.baseline_width * self.width_anomaly_threshold else (255, 255, 255)
            cv2.line(graph, (x, height), (x, y), color, 3)
        
        return graph


def nothing(x):
    pass


def scale_for_display(image, max_width=1280, max_height=720):
    """
    Scale image to fit within max dimensions while maintaining aspect ratio.
    """
    h, w = image.shape[:2]
    scale = min(max_width / w, max_height / h, 1.0)  # Don't upscale
    if scale < 1.0:
        new_w = int(w * scale)
        new_h = int(h * scale)
        return cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_AREA)
    return image


def main():
    """Live demo."""
    print("=" * 60)
    print("Wooden Coil Chip Detector - WIDTH PROFILE METHOD")
    print("=" * 60)
    print("\nDetects chips by finding where the coil is WIDER than normal.")
    print("Works regardless of whether chip faces toward or away from camera.")
    print("\nControls:")
    print("  'q' - Quit")
    print("  's' - Save screenshot")
    print("  '+'/'-' - Adjust defect threshold ratio")
    print("  'w'/'W' - Adjust width sensitivity")
    print("  't' - Toggle HSV tuning")
    print("=" * 60)
    
    detector = CoilChipDetector(
        chip_threshold_ratio=1.0,
        width_anomaly_threshold=1.5,  # 50% wider = anomaly (less sensitive, fewer false positives)
        min_chip_pixels=12,  # Higher threshold to reduce false positives
        lower_hsv=(8, 25, 80),    # Slightly wider to capture splinters
        upper_hsv=(32, 170, 220)
    )
    
    pipeline = rs.pipeline()
    
    # Query device for supported resolutions
    print("\nQuerying camera capabilities...")
    ctx = rs.context()
    devices = ctx.query_devices()
    if len(devices) == 0:
        print("ERROR: No RealSense device found!")
        return
    
    device = devices[0]
    sensors = device.query_sensors()
    color_sensor = None
    for sensor in sensors:
        if sensor.get_info(rs.camera_info.name) == 'RGB Camera':
            color_sensor = sensor
            break
    
    if color_sensor is None:
        print("ERROR: RGB camera not found!")
        return
    
    # Get supported profiles
    profiles = color_sensor.get_stream_profiles()
    color_profiles = [p for p in profiles if p.stream_type() == rs.stream.color and p.format() == rs.format.bgr8]
    
    # Show available profiles
    print("\nAvailable color profiles:")
    for profile in sorted(color_profiles, key=lambda p: (p.as_video_stream_profile().width() * p.as_video_stream_profile().height(), p.as_video_stream_profile().fps()), reverse=True):
        vp = profile.as_video_stream_profile()
        print(f"  {vp.width()}x{vp.height()} @ {vp.fps()}fps")
    
    # Find best profile: prefer high resolution, but prioritize higher FPS when resolution is similar
    best_profile = None
    best_score = 0
    
    for profile in color_profiles:
        vp = profile.as_video_stream_profile()
        res = (vp.width(), vp.height())
        fps = vp.fps()
        # Score: resolution pixels * fps (prioritizes both)
        score = res[0] * res[1] * fps
        if score > best_score:
            best_score = score
            best_profile = profile
    
    if best_profile is None:
        print("ERROR: No supported color profiles found!")
        return
    
    vp = best_profile.as_video_stream_profile()
    print(f"\nSelected: {vp.width()}x{vp.height()} @ {vp.fps()}fps")
    
    # Start pipeline with the exact profile parameters
    config = rs.config()
    vp = best_profile.as_video_stream_profile()
    config.enable_stream(rs.stream.color, vp.width(), vp.height(), vp.format(), vp.fps())
    
    print("Starting camera...")
    pipeline.start(config)
    
    show_hsv = False
    hsv_created = False
    
    try:
        print("Camera started!\n")
        cv2.namedWindow('Chip Detector', cv2.WINDOW_AUTOSIZE)
        cv2.namedWindow('Detected Chips', cv2.WINDOW_AUTOSIZE)
        cv2.namedWindow('Protrusions (Debug)', cv2.WINDOW_AUTOSIZE)
        
        frame_count = 0
        
        while True:
            frames = pipeline.wait_for_frames()
            color_frame = frames.get_color_frame()
            
            if not color_frame:
                continue
            
            color_image = np.asanyarray(color_frame.get_data())
            
            # Update HSV if tuning
            if show_hsv and hsv_created:
                detector.lower_hsv = np.array([
                    cv2.getTrackbarPos('H Low', 'HSV'),
                    cv2.getTrackbarPos('S Low', 'HSV'),
                    cv2.getTrackbarPos('V Low', 'HSV')
                ])
                detector.upper_hsv = np.array([
                    cv2.getTrackbarPos('H High', 'HSV'),
                    cv2.getTrackbarPos('S High', 'HSV'),
                    cv2.getTrackbarPos('V High', 'HSV')
                ])
            
            # Analyze
            analysis = detector.analyze(color_image, None)
            
            # Draw
            result = detector.draw_visualization(color_image, analysis)
            result_display = scale_for_display(result, max_width=1280, max_height=720)
            cv2.imshow('Chip Detector', result_display)
            
            # Show detected chips mask
            if detector._last_chips_mask is not None:
                # Make chips more visible - dilate and colorize
                chips_display = cv2.cvtColor(detector._last_chips_mask, cv2.COLOR_GRAY2BGR)
                chips_display[detector._last_chips_mask > 0] = [0, 0, 255]  # Red for chips
                chips_display = scale_for_display(chips_display, max_width=640, max_height=480)
                cv2.imshow('Detected Chips', chips_display)
            
            # Show all protrusion points (before filtering) for debugging
            if detector._last_protrusion_mask is not None:
                protrusion_display = cv2.cvtColor(detector._last_protrusion_mask, cv2.COLOR_GRAY2BGR)
                protrusion_display[detector._last_protrusion_mask > 0] = [0, 255, 255]  # Cyan for protrusions
                # Overlay on original image for context
                protrusion_overlay = color_image.copy()
                protrusion_overlay[detector._last_protrusion_mask > 0] = [255, 255, 0]  # Yellow overlay
                protrusion_display = scale_for_display(protrusion_overlay, max_width=640, max_height=480)
                cv2.imshow('Protrusions (Debug)', protrusion_display)
            
            if show_hsv:
                mask, _ = detector.segment_coil(color_image)
                mask_display = scale_for_display(mask, max_width=640, max_height=480)
                cv2.imshow('HSV', mask_display)
            
            # Status
            if frame_count % 30 == 0 and analysis:
                status = "DEFECT" if analysis.has_defect else "OK"
                print(f"\rFrame {frame_count}: {status}, Chips: {len(analysis.chips)}, "
                      f"Worst: {analysis.worst_chip_ratio:.2f}x", end='', flush=True)
            
            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                break
            elif key == ord('s'):
                cv2.imwrite(f'chip_{frame_count}.png', result)
                print(f"\nSaved chip_{frame_count}.png")
            elif key == ord('+') or key == ord('='):
                detector.chip_threshold_ratio += 0.1
                print(f"\nThreshold: {detector.chip_threshold_ratio:.1f}x")
            elif key == ord('-'):
                detector.chip_threshold_ratio = max(0.1, detector.chip_threshold_ratio - 0.1)
                print(f"\nThreshold: {detector.chip_threshold_ratio:.1f}x")
            elif key == ord('w'):
                detector.width_anomaly_threshold += 0.05
                print(f"\nWidth sensitivity: {detector.width_anomaly_threshold:.2f}x")
            elif key == ord('W'):
                detector.width_anomaly_threshold = max(1.05, detector.width_anomaly_threshold - 0.05)
                print(f"\nWidth sensitivity: {detector.width_anomaly_threshold:.2f}x")
            elif key == ord('t'):
                show_hsv = not show_hsv
                if show_hsv and not hsv_created:
                    cv2.namedWindow('HSV')
                    cv2.createTrackbar('H Low', 'HSV', detector.lower_hsv[0], 179, nothing)
                    cv2.createTrackbar('S Low', 'HSV', detector.lower_hsv[1], 255, nothing)
                    cv2.createTrackbar('V Low', 'HSV', detector.lower_hsv[2], 255, nothing)
                    cv2.createTrackbar('H High', 'HSV', detector.upper_hsv[0], 179, nothing)
                    cv2.createTrackbar('S High', 'HSV', detector.upper_hsv[1], 255, nothing)
                    cv2.createTrackbar('V High', 'HSV', detector.upper_hsv[2], 255, nothing)
                    hsv_created = True
                elif not show_hsv and hsv_created:
                    cv2.destroyWindow('HSV')
                    hsv_created = False
            
            frame_count += 1
    
    except KeyboardInterrupt:
        pass
    finally:
        print("\n\nStopping...")
        pipeline.stop()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()

