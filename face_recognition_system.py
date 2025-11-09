"""
Complete Face Recognition System - Main Integration Script
Combines face encoding loader with real-time recognition engine.
"""

import sys
import logging
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def main():
    """Main entry point for the face recognition system."""
    
    try:
        # Import modules
        from encoding_cache import load_or_create_encodings
        from load_face_encodings import validate_encodings
        from realtime_face_recognition import run_recognition
        
    except ImportError as e:
        logger.error(f"Import error: {e}")
        logger.error("\nPlease install required packages:")
        logger.error("  pip install face-recognition opencv-python numpy")
        return 1
    
    # Configuration
    BASE_FOLDER = "Pics"
    CAMERA_INDEX = 0
    TOLERANCE = 0.6  # Lower = stricter matching
    FRAME_RESIZE_FACTOR = 0.25  # Process at 1/4 resolution
    PROCESS_EVERY_N_FRAMES = 1  # Process every frame
    FORCE_REBUILD_CACHE = False  # Set to True to rebuild encodings
    
    logger.info("="*70)
    logger.info("FACE RECOGNITION SYSTEM - MILITARY GRADE")
    logger.info("="*70)
    logger.info(f"Configuration:")
    logger.info(f"  Base folder: {BASE_FOLDER}")
    logger.info(f"  Camera index: {CAMERA_INDEX}")
    logger.info(f"  Tolerance: {TOLERANCE}")
    logger.info(f"  Frame resize: {FRAME_RESIZE_FACTOR}")
    logger.info(f"  Process every: {PROCESS_EVERY_N_FRAMES} frame(s)")
    logger.info(f"  Force rebuild: {FORCE_REBUILD_CACHE}")
    logger.info("="*70 + "\n")
    
    # Validate base folder
    base_path = Path(BASE_FOLDER)
    if not base_path.exists():
        logger.error(f"Base folder does not exist: {BASE_FOLDER}")
        logger.error("Please create the folder and add person subfolders with images.")
        return 1
    
    # Step 1: Load encodings (from cache or create new)
    logger.info("PHASE 1: LOADING KNOWN FACES")
    logger.info("-"*70)
    
    known_face_encodings, known_face_names = load_or_create_encodings(
        BASE_FOLDER, 
        force_rebuild=FORCE_REBUILD_CACHE
    )
    
    # Validate encodings
    if not validate_encodings(known_face_encodings, known_face_names):
        logger.error("\n✗ FAILED: Invalid or empty encodings")
        return 1
    
    if len(known_face_encodings) == 0:
        logger.error("\n✗ FAILED: No face encodings loaded")
        logger.error("Please add images to person folders in: " + BASE_FOLDER)
        return 1
    
    logger.info(f"\n✓ SUCCESS: {len(known_face_encodings)} face encodings loaded")
    
    # Step 2: Run real-time recognition
    logger.info("\n" + "="*70)
    logger.info("PHASE 2: STARTING REAL-TIME RECOGNITION")
    logger.info("="*70 + "\n")
    
    try:
        run_recognition(
            known_face_encodings,
            known_face_names,
            camera_index=CAMERA_INDEX,
            tolerance=TOLERANCE,
            frame_resize_factor=FRAME_RESIZE_FACTOR,
            process_every_n_frames=PROCESS_EVERY_N_FRAMES
        )
    except KeyboardInterrupt:
        logger.info("\nSystem interrupted by user")
    except Exception as e:
        logger.error(f"\nSystem error: {e}")
        return 1
    
    logger.info("\nSystem shutdown complete")
    return 0


if __name__ == "__main__":
    sys.exit(main())
