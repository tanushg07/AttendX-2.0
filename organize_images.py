"""
Image Organizer - Organize images based on JSON annotations
Moves images from Downloads folder to Pics/PersonName folders
"""

import json
import shutil
import logging
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def organize_images_from_json(
    json_file: str,
    source_folder: str,
    destination_base: str = "Pics",
    copy_mode: bool = True
):
    """
    Organize images based on JSON annotations.
    
    Args:
        json_file: Path to JSON file with annotations
        source_folder: Folder containing source images
        destination_base: Base folder for organized images (default: "Pics")
        copy_mode: If True, copy files; if False, move files
    """
    logger.info("="*70)
    logger.info("IMAGE ORGANIZER")
    logger.info("="*70)
    logger.info(f"JSON file: {json_file}")
    logger.info(f"Source folder: {source_folder}")
    logger.info(f"Destination: {destination_base}")
    logger.info(f"Mode: {'COPY' if copy_mode else 'MOVE'}")
    logger.info("="*70 + "\n")
    
    # Load JSON
    try:
        with open(json_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
        logger.info(f"✓ Loaded {len(data)} annotations from JSON")
    except FileNotFoundError:
        logger.error(f"✗ JSON file not found: {json_file}")
        return
    except json.JSONDecodeError as e:
        logger.error(f"✗ Invalid JSON format: {e}")
        return
    except Exception as e:
        logger.error(f"✗ Error loading JSON: {e}")
        return
    
    # Setup paths
    source_path = Path(source_folder)
    dest_base_path = Path(destination_base)
    
    if not source_path.exists():
        logger.error(f"✗ Source folder does not exist: {source_folder}")
        return
    
    # Create destination base folder if needed
    dest_base_path.mkdir(parents=True, exist_ok=True)
    logger.info(f"✓ Destination folder ready: {destination_base}\n")
    
    # Statistics
    stats = {
        'total': len(data),
        'success': 0,
        'not_found': 0,
        'errors': 0
    }
    
    # Process each annotation
    for item in data:
        image_name = item.get('image', '')
        annotations = item.get('annotations', [])
        
        if not image_name or not annotations:
            logger.warning(f"⚠ Skipping invalid entry: {item}")
            stats['errors'] += 1
            continue
        
        # Get person name (use first annotation)
        person_name = annotations[0]
        
        # Handle name variations
        name_mapping = {
            'Jayant': 'Jayanth',  # Fix typo if needed
        }
        person_name = name_mapping.get(person_name, person_name)
        
        # Find source image
        source_image = source_path / image_name
        
        if not source_image.exists():
            logger.warning(f"✗ Image not found: {image_name}")
            stats['not_found'] += 1
            continue
        
        # Create person folder
        person_folder = dest_base_path / person_name
        person_folder.mkdir(parents=True, exist_ok=True)
        
        # Destination path
        dest_image = person_folder / image_name
        
        # Check if already exists
        if dest_image.exists():
            logger.info(f"⊙ Already exists: {person_name}/{image_name}")
            stats['success'] += 1
            continue
        
        # Copy or move
        try:
            if copy_mode:
                shutil.copy2(source_image, dest_image)
                logger.info(f"✓ Copied: {image_name} → {person_name}/")
            else:
                shutil.move(str(source_image), str(dest_image))
                logger.info(f"✓ Moved: {image_name} → {person_name}/")
            
            stats['success'] += 1
            
        except Exception as e:
            logger.error(f"✗ Failed to process {image_name}: {e}")
            stats['errors'] += 1
    
    # Summary
    logger.info("\n" + "="*70)
    logger.info("SUMMARY")
    logger.info("="*70)
    logger.info(f"Total annotations: {stats['total']}")
    logger.info(f"Successfully processed: {stats['success']}")
    logger.info(f"Images not found: {stats['not_found']}")
    logger.info(f"Errors: {stats['errors']}")
    logger.info("="*70)
    
    # Show folder structure
    logger.info("\nCurrent folder structure:")
    logger.info(f"\n{destination_base}/")
    
    if dest_base_path.exists():
        person_folders = sorted([f for f in dest_base_path.iterdir() if f.is_dir()])
        
        for folder in person_folders:
            image_count = len([f for f in folder.iterdir() if f.is_file()])
            logger.info(f"├── {folder.name}/ ({image_count} images)")
    
    logger.info("\n" + "="*70 + "\n")


if __name__ == "__main__":
    # Configuration
    JSON_FILE = r"c:\Users\Ivermectin\Downloads\labels_my-project-name_2025-11-09-02-54-17.json"
    SOURCE_FOLDER = r"c:\Users\Ivermectin\Downloads"
    DESTINATION_BASE = "Pics"
    COPY_MODE = True  # Set to False to move instead of copy
    
    # Run organizer
    organize_images_from_json(
        json_file=JSON_FILE,
        source_folder=SOURCE_FOLDER,
        destination_base=DESTINATION_BASE,
        copy_mode=COPY_MODE
    )
