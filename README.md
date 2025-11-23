# EE149 Project - RealSense D435 Depth Camera Measurements

This project contains Python scripts for measuring objects using an Intel RealSense D435 depth camera. The scripts provide real-time measurement capabilities including length measurement, thickness measurement, and surface uniformity checking.

## Hardware

- **Camera**: Intel RealSense D435
- **Python**: 3.13
- **Libraries**: pyrealsense2, OpenCV, NumPy

## Setup

### 1. Create Virtual Environment

```bash
cd ee149_project
python3 -m venv rsenv
source rsenv/bin/activate
```

### 2. Install Dependencies

The required libraries are already installed in the `rsenv` virtual environment:
- `pyrealsense2` - Intel RealSense SDK Python bindings
- `opencv-python` - Computer vision library
- `numpy` - Numerical computing

### 3. Activate Environment

Before running any script, activate the virtual environment:

```bash
source rsenv/bin/activate
```

## Scripts

### 1. `measure_distance.py`

**Description**: Real-time depth viewer that displays color and depth images with distance measurements. Click on the depth image to see the distance at that point.

**Usage**:
```bash
python measure_distance.py
```

**Features**:
- Displays color and depth images in real-time
- Shows center point distance
- Click on depth image to measure distance at any point
- Displays depth statistics (min, max, average)
- Press 'q' to quit, 's' to save screenshot

### 2. `measure_wooden_object_length.py`

**Description**: Measures the length of an object (originally designed for wooden objects) from one end to another using color segmentation and depth information.

**Usage**:
```bash
python measure_wooden_object_length.py
```

**Features**:
- Real-time object detection using color-based segmentation
- Automatic endpoint detection (P1 and P2) at actual object bounds
- Measures length in both pixels and real-world units (cm/m)
- Displays bounding box and measurement visualization
- Works on any object with distinct color from background
- Press 'q' to quit, 's' to save screenshot

**Configuration**:
- Adjustable HSV color thresholds for object and background
- Configurable minimum contour area
- Temporal smoothing for stable measurements

### 3. `measure_object_thickness.py`

**Description**: Measures the thickness/height of an object above a background surface. Calculates the difference between background depth and object depth.

**Usage**:
```bash
python measure_object_thickness.py
```

**Features**:
- Segments object from background
- Measures average depth of background (excluding area near object edges)
- Measures average depth of object
- Calculates thickness = background_depth - object_depth
- Displays measurements in mm and cm
- Real-time visualization with segmentation mask
- Press 'q' to quit, 's' to save screenshot

**Configuration**:
- Adjustable HSV color thresholds
- Configurable background sampling margin

### 4. `check_surface_uniformity.py`

**Description**: Builds a depth map of an object and checks if the surface is uniform (same depth across the object). Useful for quality control to detect defects, bumps, or non-uniform surfaces.

**Usage**:
```bash
python check_surface_uniformity.py
```

**Features**:
- Automatic object detection using depth-based segmentation (works on any object)
- Depth map visualization with color-coded heatmap overlay
- Calculates depth statistics (min, max, mean, std, range)
- Detects object shape (circular, irregular) and accounts for expected depth variations
- Uniformity check with configurable threshold (default: 2mm)
- Real-time display with colorbar legend
- Press 'q' to quit, 's' to save screenshot

**Configuration**:
- Uniformity threshold: 2mm by default (5x more lenient for circular objects)
- Minimum contour area for object detection
- Optional color-based segmentation for specific colored objects

**Uniformity Detection**:
- For **circular objects**: Uses more lenient threshold (10mm) since depth variation is expected
- For **flat objects**: Uses standard threshold (2mm)
- Displays shape information in the UI

## Common Controls

All scripts share common keyboard controls:
- **'q'**: Quit the application
- **'s'**: Save screenshot of current frame

## Technical Details

### Camera Configuration
- **Resolution**: 640x480
- **Frame Rate**: 30 FPS
- **Depth Format**: Z16 (16-bit depth)
- **Color Format**: BGR8

### Frame Alignment
The scripts use frame alignment to ensure color and depth frames are synchronized:
- Color frames are aligned to depth frames (or vice versa) for accurate measurements
- This ensures pixel coordinates match between color and depth images

### Measurement Accuracy
- Uses median depth for robustness against outliers
- Averages depth over small regions to reduce noise
- For flat objects, uses average depth of entire object for maximum accuracy

## Troubleshooting

### Camera Not Detected
- Ensure the RealSense D435 is connected via USB
- Check that the camera is recognized: `lsusb | grep Intel`

### Display Issues
- If you get Qt/X11 errors, ensure you have a display available
- For headless systems, use X11 forwarding or a virtual display

### Import Errors
- Make sure the virtual environment is activated: `source rsenv/bin/activate`
- Verify libraries are installed in the virtual environment

## Project Structure

```
ee149_project/
├── README.md                          # This file
├── measure_distance.py                # Basic depth viewer
├── measure_wooden_object_length.py    # Length measurement
├── measure_object_thickness.py        # Thickness measurement
├── check_surface_uniformity.py        # Surface uniformity checker
├── rsenv/                             # Virtual environment
│   ├── bin/
│   └── lib/
└── requirements.txt                   # Python dependencies (if needed)
```

## License

Apache 2.0 License - See LICENSE file in root directory.
Copyright(c) 2024 Intel Corporation. All Rights Reserved.

## Notes

- All scripts are designed to work in real-time
- The code is modular and reusable - classes can be imported and extended
- HSV color thresholds may need adjustment based on lighting conditions
- For best results, ensure good lighting and clear contrast between object and background

