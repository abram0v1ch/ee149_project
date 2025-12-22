"""RealSense Camera Measurement Tools

This package contains measurement and analysis tools for Intel RealSense D435:
- Distance measurement
- Object length and thickness measurement
- Surface uniformity checking
- Coil chip detection
- FSM-based length measurement demo

All tools use depth and color data from the RealSense D435 camera.
"""

__all__ = [
    'measure_distance',
    'measure_object_length',
    'measure_object_thickness',
    'check_surface_uniformity',
    'detect_coil_chips',
    'fsm_length_demo'
]

