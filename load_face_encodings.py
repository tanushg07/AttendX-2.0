import os
import face_recognition
import logging
from pathlib import Path
from typing import Tuple, List
import numpy as np

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def load_and_encode_faces(base_folder: str) -> Tuple[List[np.ndarray], List[str]]:
    """
    Load and encode faces from a folder structure.
    
    Args:
        base_folder: Path to the base folder containing person subfolders
        
    Returns:
        Tuple of (known_face_encodings, known_face_names)
        - known_face_encodings: List of face encoding arrays
        - known_face_names: List of corresponding person names
    """
    known_face_encodings = []
    known_face_names = []
    
    # Supported image extensions
    VALID_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.bmp', '.gif'}
    
    # Statistics tracking
    stats = {
        'total_images': 0,
        'successful': 0,
        'failed': 0,
        'no_face': 0,
        'multiple_faces': 0
    }
    
    try:
        base_path = Path(base_folder)
        
        # Validate base folder exists
        if not base_path.exists():
            logger.error(f"Base folder does not exist: {base_folder}")
            return known_face_encodings, known_face_names
        
        if not base_path.is_dir():
            logger.error(f"Path is not a directory: {base_folder}")
            return known_face_encodings, known_face_names
        
        # Get all person folders
        person_folders = [f for f in base_path.iterdir() if f.is_dir()]
        
        if not person_folders:
            logger.warning(f"No subfolders found in {base_folder}")
            return known_face_encodings, known_face_names
        
        logger.info(f"Found {len(person_folders)} person folders")
        
        # Process each person folder
        for person_folder in sorted(person_folders):
            person_name = person_folder.name
            logger.info(f"\n{'='*60}")
            logger.info(f"Processing folder: {person_name}")
            logger.info(f"{'='*60}")
            
            person_encodings_count = 0
            
            # Get all image files in the person's folder
            try:
                image_files = [
                    f for f in person_folder.iterdir()
                    if f.is_file() and f.suffix.lower() in VALID_EXTENSIONS
                ]
            except PermissionError as e:
                logger.error(f"Permission denied accessing folder {person_name}: {e}")
                continue
            except Exception as e:
                logger.error(f"Error listing files in {person_name}: {e}")
                continue
            
            if not image_files:
                logger.warning(f"No valid images found in {person_name}")
                continue
            
            logger.info(f"Found {len(image_files)} image(s) in {person_name}")
            
            # Process each image
            for image_file in image_files:
                stats['total_images'] += 1
                image_path_str = str(image_file)
                
                try:
                    # Validate file size (skip empty or too large files)
                    file_size = image_file.stat().st_size
                    if file_size == 0:
                        logger.warning(f"  ⚠ Skipping empty file: {image_file.name}")
                        stats['failed'] += 1
                        continue
                    
                    if file_size > 50 * 1024 * 1024:  # Skip files larger than 50MB
                        logger.warning(f"  ⚠ Skipping large file ({file_size/1024/1024:.1f}MB): {image_file.name}")
                        stats['failed'] += 1
                        continue
                    
                    # Load image
                    try:
                        image = face_recognition.load_image_file(image_path_str)
                    except Exception as e:
                        logger.warning(f"  ✗ Failed to load {image_file.name}: {str(e)[:100]}")
                        stats['failed'] += 1
                        continue
                    
                    # Validate image loaded correctly
                    if image is None or image.size == 0:
                        logger.warning(f"  ✗ Invalid image data: {image_file.name}")
                        stats['failed'] += 1
                        continue
                    
                    # Find face encodings
                    try:
                        face_encodings = face_recognition.face_encodings(image)
                    except Exception as e:
                        logger.warning(f"  ✗ Failed to encode {image_file.name}: {str(e)[:100]}")
                        stats['failed'] += 1
                        continue
                    
                    # Handle face detection results
                    if len(face_encodings) == 0:
                        logger.warning(f"  ⚠ No face detected in: {image_file.name}")
                        stats['no_face'] += 1
                        continue
                    
                    if len(face_encodings) > 1:
                        logger.warning(f"  ⚠ Multiple faces ({len(face_encodings)}) detected in: {image_file.name} - using first face")
                        stats['multiple_faces'] += 1
                    
                    # Successfully encoded - add to lists
                    face_encoding = face_encodings[0]
                    known_face_encodings.append(face_encoding)
                    known_face_names.append(person_name)
                    person_encodings_count += 1
                    stats['successful'] += 1
                    
                    logger.info(f"  ✓ Successfully encoded: {image_file.name}")
                    
                except PermissionError:
                    logger.warning(f"  ✗ Permission denied: {image_file.name}")
                    stats['failed'] += 1
                    continue
                    
                except KeyboardInterrupt:
                    logger.info("\n\nProcess interrupted by user")
                    raise
                    
                except Exception as e:
                    logger.warning(f"  ✗ Unexpected error processing {image_file.name}: {str(e)[:100]}")
                    stats['failed'] += 1
                    continue
            
            logger.info(f"\nSummary for {person_name}: {person_encodings_count} face(s) encoded")
    
    except KeyboardInterrupt:
        logger.info("\nProcess interrupted by user")
        logger.info(f"Partial results: {len(known_face_encodings)} encodings collected before interruption")
        
    except Exception as e:
        logger.error(f"Critical error in main processing loop: {e}")
    
    # Final statistics
    logger.info(f"\n{'='*60}")
    logger.info("FINAL STATISTICS")
    logger.info(f"{'='*60}")
    logger.info(f"Total images processed: {stats['total_images']}")
    logger.info(f"Successfully encoded: {stats['successful']}")
    logger.info(f"Failed to load/encode: {stats['failed']}")
    logger.info(f"No face detected: {stats['no_face']}")
    logger.info(f"Multiple faces detected: {stats['multiple_faces']}")
    logger.info(f"\nTotal face encodings collected: {len(known_face_encodings)}")
    logger.info(f"Unique persons: {len(set(known_face_names))}")
    logger.info(f"{'='*60}\n")
    
    return known_face_encodings, known_face_names


def validate_encodings(known_face_encodings: List[np.ndarray], known_face_names: List[str]) -> bool:
    """
    Validate the loaded encodings.
    
    Args:
        known_face_encodings: List of face encodings
        known_face_names: List of person names
        
    Returns:
        True if valid, False otherwise
    """
    if not known_face_encodings or not known_face_names:
        logger.error("No face encodings or names loaded")
        return False
    
    if len(known_face_encodings) != len(known_face_names):
        logger.error(f"Mismatch: {len(known_face_encodings)} encodings but {len(known_face_names)} names")
        return False
    
    # Validate encoding format
    for i, encoding in enumerate(known_face_encodings):
        if not isinstance(encoding, np.ndarray):
            logger.error(f"Encoding {i} is not a numpy array")
            return False
        if encoding.shape != (128,):
            logger.error(f"Encoding {i} has invalid shape: {encoding.shape} (expected (128,))")
            return False
    
    logger.info("✓ All encodings validated successfully")
    return True


if __name__ == "__main__":
    # Example usage
    BASE_FOLDER = "Pics"  # Change this to your folder path
    
    logger.info("Starting face encoding process...")
    logger.info(f"Base folder: {BASE_FOLDER}\n")
    
    # Load and encode faces
    known_face_encodings, known_face_names = load_and_encode_faces(BASE_FOLDER)
    
    # Validate results
    if validate_encodings(known_face_encodings, known_face_names):
        logger.info(f"\n✓ SUCCESS: Loaded {len(known_face_encodings)} face encodings")
        
        # Display breakdown by person
        from collections import Counter
        person_counts = Counter(known_face_names)
        logger.info("\nBreakdown by person:")
        for person, count in sorted(person_counts.items()):
            logger.info(f"  {person}: {count} face(s)")
    else:
        logger.error("\n✗ FAILED: Validation failed")
