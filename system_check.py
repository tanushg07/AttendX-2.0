"""
System Check - Verify all dependencies and configuration
Run this before using the face recognition system
"""

import sys
import logging
from pathlib import Path

logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)


def check_dependencies():
    """Check if all required packages are installed."""
    logger.info("="*70)
    logger.info("CHECKING DEPENDENCIES")
    logger.info("="*70)
    
    required = {
        'cv2': 'opencv-python',
        'face_recognition': 'face-recognition',
        'numpy': 'numpy'
    }
    
    all_ok = True
    
    for module, package in required.items():
        try:
            __import__(module)
            logger.info(f"✓ {package:20} - INSTALLED")
        except ImportError:
            logger.error(f"✗ {package:20} - MISSING")
            all_ok = False
    
    logger.info("="*70 + "\n")
    return all_ok


def check_folder_structure():
    """Check if Pics folder and subfolders exist."""
    logger.info("="*70)
    logger.info("CHECKING FOLDER STRUCTURE")
    logger.info("="*70)
    
    base_folder = Path("Pics")
    
    if not base_folder.exists():
        logger.error(f"✗ Base folder 'Pics' does not exist")
        logger.info("\nCreate it with:")
        logger.info("  mkdir Pics")
        logger.info("  mkdir Pics\\person1")
        logger.info("  mkdir Pics\\person2")
        logger.info("  (etc.)")
        logger.info("="*70 + "\n")
        return False
    
    logger.info(f"✓ Base folder 'Pics' exists")
    
    # Check for person folders
    person_folders = [f for f in base_folder.iterdir() if f.is_dir()]
    
    if not person_folders:
        logger.warning("⚠ No person subfolders found in 'Pics'")
        logger.info("\nAdd person folders with images:")
        logger.info("  Pics\\person1\\image1.jpg")
        logger.info("  Pics\\person1\\image2.jpg")
        logger.info("  Pics\\person2\\image1.jpg")
        logger.info("  (etc.)")
        logger.info("="*70 + "\n")
        return False
    
    logger.info(f"✓ Found {len(person_folders)} person folder(s):")
    
    total_images = 0
    for folder in sorted(person_folders):
        image_files = list(folder.glob("*.jpg")) + list(folder.glob("*.jpeg")) + \
                     list(folder.glob("*.png")) + list(folder.glob("*.bmp"))
        image_count = len(image_files)
        total_images += image_count
        
        status = "✓" if image_count > 0 else "⚠"
        logger.info(f"  {status} {folder.name:20} - {image_count} image(s)")
    
    logger.info(f"\nTotal images: {total_images}")
    logger.info("="*70 + "\n")
    
    return total_images > 0


def check_camera():
    """Check if camera is accessible."""
    logger.info("="*70)
    logger.info("CHECKING CAMERA ACCESS")
    logger.info("="*70)
    
    try:
        import cv2
        
        video_capture = cv2.VideoCapture(0)
        
        if not video_capture.isOpened():
            logger.error("✗ Camera 0 could not be opened")
            logger.info("\nTry:")
            logger.info("  - Check if camera is connected")
            logger.info("  - Close other apps using the camera")
            logger.info("  - Try camera_index=1 or 2 in the script")
            logger.info("="*70 + "\n")
            return False
        
        # Try to read a frame
        ret, frame = video_capture.read()
        video_capture.release()
        
        if not ret:
            logger.error("✗ Camera opened but failed to capture frame")
            logger.info("="*70 + "\n")
            return False
        
        width = video_capture.get(cv2.CAP_PROP_FRAME_WIDTH)
        height = video_capture.get(cv2.CAP_PROP_FRAME_HEIGHT)
        
        logger.info(f"✓ Camera 0 is accessible")
        logger.info(f"  Resolution: {int(width)}x{int(height)}")
        logger.info("="*70 + "\n")
        
        return True
        
    except ImportError:
        logger.error("✗ opencv-python not installed - cannot test camera")
        logger.info("="*70 + "\n")
        return False
    except Exception as e:
        logger.error(f"✗ Camera test failed: {e}")
        logger.info("="*70 + "\n")
        return False


def check_python_version():
    """Check Python version."""
    logger.info("="*70)
    logger.info("CHECKING PYTHON VERSION")
    logger.info("="*70)
    
    version = sys.version_info
    version_str = f"{version.major}.{version.minor}.{version.micro}"
    
    logger.info(f"Python version: {version_str}")
    
    if version.major == 3 and version.minor >= 7:
        logger.info("✓ Python version is compatible")
    else:
        logger.warning("⚠ Python 3.7+ is recommended")
    
    logger.info("="*70 + "\n")


def main():
    """Run all system checks."""
    logger.info("\n")
    logger.info("#"*70)
    logger.info("#" + " "*68 + "#")
    logger.info("#" + " "*15 + "FACE RECOGNITION SYSTEM CHECK" + " "*25 + "#")
    logger.info("#" + " "*68 + "#")
    logger.info("#"*70)
    logger.info("\n")
    
    check_python_version()
    
    deps_ok = check_dependencies()
    folder_ok = check_folder_structure()
    camera_ok = check_camera()
    
    # Final summary
    logger.info("="*70)
    logger.info("SUMMARY")
    logger.info("="*70)
    
    if deps_ok and folder_ok and camera_ok:
        logger.info("✓✓✓ ALL CHECKS PASSED ✓✓✓")
        logger.info("\nYou can now run:")
        logger.info("  python face_recognition_system.py")
    else:
        logger.warning("⚠ SOME CHECKS FAILED ⚠")
        logger.info("\nPlease fix the issues above before running the system.")
        
        if not deps_ok:
            logger.info("\nTo install dependencies:")
            logger.info("  pip install -r requirements.txt")
        
        if not folder_ok:
            logger.info("\nTo set up folders:")
            logger.info("  Create 'Pics' folder with person subfolders")
            logger.info("  Add images to each person's folder")
        
        if not camera_ok:
            logger.info("\nTo fix camera:")
            logger.info("  Check camera connection and permissions")
    
    logger.info("="*70 + "\n")


if __name__ == "__main__":
    main()
