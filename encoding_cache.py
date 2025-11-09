"""
Face Encoding Cache Manager
Saves and loads face encodings to avoid reprocessing images every time
"""

import pickle
import os
import logging
from pathlib import Path
from typing import Tuple, List
import numpy as np
from datetime import datetime

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class EncodingCache:
    """Manages face encoding cache for fast loading."""
    
    def __init__(self, cache_file: str = "face_encodings_cache.pkl"):
        self.cache_file = cache_file
    
    def save_encodings(
        self,
        known_face_encodings: List[np.ndarray],
        known_face_names: List[str],
        pics_folder: str = "Pics"
    ) -> bool:
        """
        Save face encodings to cache file.
        
        Args:
            known_face_encodings: List of face encodings
            known_face_names: List of corresponding names
            pics_folder: Source folder for metadata
            
        Returns:
            True if successful, False otherwise
        """
        try:
            cache_data = {
                'encodings': known_face_encodings,
                'names': known_face_names,
                'timestamp': datetime.now().isoformat(),
                'pics_folder': pics_folder,
                'total_encodings': len(known_face_encodings),
                'unique_people': len(set(known_face_names))
            }
            
            with open(self.cache_file, 'wb') as f:
                pickle.dump(cache_data, f)
            
            logger.info(f"✓ Cache saved: {self.cache_file}")
            logger.info(f"  └─ {len(known_face_encodings)} encodings for {len(set(known_face_names))} people")
            return True
            
        except Exception as e:
            logger.error(f"✗ Failed to save cache: {e}")
            return False
    
    def load_encodings(self) -> Tuple[List[np.ndarray], List[str], dict]:
        """
        Load face encodings from cache file.
        
        Returns:
            Tuple of (encodings, names, metadata)
        """
        if not os.path.exists(self.cache_file):
            logger.warning(f"⚠ Cache file not found: {self.cache_file}")
            return [], [], {}
        
        try:
            with open(self.cache_file, 'rb') as f:
                cache_data = pickle.load(f)
            
            encodings = cache_data.get('encodings', [])
            names = cache_data.get('names', [])
            
            metadata = {
                'timestamp': cache_data.get('timestamp', 'Unknown'),
                'pics_folder': cache_data.get('pics_folder', 'Unknown'),
                'total_encodings': cache_data.get('total_encodings', 0),
                'unique_people': cache_data.get('unique_people', 0)
            }
            
            logger.info(f"✓ Cache loaded: {self.cache_file}")
            logger.info(f"  └─ {len(encodings)} encodings for {len(set(names))} people")
            logger.info(f"  └─ Created: {metadata['timestamp']}")
            
            return encodings, names, metadata
            
        except Exception as e:
            logger.error(f"✗ Failed to load cache: {e}")
            return [], [], {}
    
    def is_cache_valid(self, pics_folder: str = "Pics") -> bool:
        """
        Check if cache is valid (exists and folder hasn't changed).
        
        Args:
            pics_folder: Folder to check against
            
        Returns:
            True if cache is valid, False otherwise
        """
        if not os.path.exists(self.cache_file):
            return False
        
        try:
            # Get cache timestamp
            cache_mtime = os.path.getmtime(self.cache_file)
            
            # Check if any images in Pics folder are newer than cache
            pics_path = Path(pics_folder)
            if not pics_path.exists():
                return False
            
            for person_folder in pics_path.iterdir():
                if not person_folder.is_dir():
                    continue
                
                for image_file in person_folder.glob("*.jpg"):
                    if os.path.getmtime(image_file) > cache_mtime:
                        logger.info(f"⚠ New/modified image detected: {image_file.name}")
                        return False
                
                for image_file in person_folder.glob("*.jpeg"):
                    if os.path.getmtime(image_file) > cache_mtime:
                        logger.info(f"⚠ New/modified image detected: {image_file.name}")
                        return False
                
                for image_file in person_folder.glob("*.png"):
                    if os.path.getmtime(image_file) > cache_mtime:
                        logger.info(f"⚠ New/modified image detected: {image_file.name}")
                        return False
            
            return True
            
        except Exception as e:
            logger.warning(f"⚠ Cache validation failed: {e}")
            return False
    
    def delete_cache(self) -> bool:
        """Delete cache file."""
        try:
            if os.path.exists(self.cache_file):
                os.remove(self.cache_file)
                logger.info(f"✓ Cache deleted: {self.cache_file}")
                return True
            return False
        except Exception as e:
            logger.error(f"✗ Failed to delete cache: {e}")
            return False


def load_or_create_encodings(
    pics_folder: str = "Pics",
    force_rebuild: bool = False,
    cache_file: str = "face_encodings_cache.pkl"
) -> Tuple[List[np.ndarray], List[str]]:
    """
    Load encodings from cache or create new ones if needed.
    
    Args:
        pics_folder: Folder containing person subfolders
        force_rebuild: If True, ignore cache and rebuild
        cache_file: Cache file path
        
    Returns:
        Tuple of (known_face_encodings, known_face_names)
    """
    cache = EncodingCache(cache_file)
    
    logger.info("="*70)
    logger.info("FACE ENCODING LOADER (with caching)")
    logger.info("="*70)
    
    # Check if we should use cache
    if not force_rebuild and cache.is_cache_valid(pics_folder):
        logger.info("✓ Using cached encodings (up to date)")
        logger.info("="*70 + "\n")
        encodings, names, metadata = cache.load_encodings()
        return encodings, names
    
    # Need to rebuild
    if force_rebuild:
        logger.info("⟳ Force rebuild requested")
    else:
        logger.info("⟳ Cache invalid or missing - rebuilding")
    
    logger.info("="*70 + "\n")
    
    # Import here to avoid circular dependency
    from load_face_encodings import load_and_encode_faces
    
    # Load and encode faces
    encodings, names = load_and_encode_faces(pics_folder)
    
    # Save to cache
    if encodings and names:
        logger.info("\n" + "="*70)
        logger.info("SAVING TO CACHE")
        logger.info("="*70)
        cache.save_encodings(encodings, names, pics_folder)
        logger.info("="*70 + "\n")
    
    return encodings, names


if __name__ == "__main__":
    # Test the cache system
    logger.info("\n" + "#"*70)
    logger.info("#" + " "*20 + "ENCODING CACHE MANAGER" + " "*27 + "#")
    logger.info("#"*70 + "\n")
    
    # Option 1: Load or create (normal usage)
    encodings, names = load_or_create_encodings("Pics")
    
    if encodings:
        logger.info(f"✓ Ready to use: {len(encodings)} encodings")
        
        # Show breakdown
        from collections import Counter
        person_counts = Counter(names)
        logger.info("\nBreakdown:")
        for person, count in sorted(person_counts.items()):
            logger.info(f"  • {person}: {count} encoding(s)")
    else:
        logger.error("✗ No encodings available")
    
    logger.info("\n" + "#"*70)
    logger.info("# USAGE:                                                          #")
    logger.info("#   from encoding_cache import load_or_create_encodings          #")
    logger.info("#   encodings, names = load_or_create_encodings('Pics')          #")
    logger.info("#                                                                 #")
    logger.info("# FORCE REBUILD:                                                  #")
    logger.info("#   encodings, names = load_or_create_encodings('Pics', True)    #")
    logger.info("#"*70 + "\n")
