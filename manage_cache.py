"""
Cache Management Utility
Quick commands to manage face encoding cache
"""

import sys
import logging
from encoding_cache import EncodingCache, load_or_create_encodings

logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)


def show_help():
    """Show help message."""
    print("\n" + "="*70)
    print("CACHE MANAGEMENT UTILITY")
    print("="*70)
    print("\nUsage: python manage_cache.py [command]")
    print("\nCommands:")
    print("  info       - Show cache information")
    print("  rebuild    - Force rebuild cache from images")
    print("  delete     - Delete cache file")
    print("  validate   - Check if cache is valid")
    print("  help       - Show this help message")
    print("\nExamples:")
    print("  python manage_cache.py info")
    print("  python manage_cache.py rebuild")
    print("="*70 + "\n")


def show_cache_info():
    """Show cache information."""
    cache = EncodingCache()
    
    logger.info("\n" + "="*70)
    logger.info("CACHE INFORMATION")
    logger.info("="*70)
    
    encodings, names, metadata = cache.load_encodings()
    
    if encodings:
        logger.info(f"Cache file: {cache.cache_file}")
        logger.info(f"Total encodings: {len(encodings)}")
        logger.info(f"Unique people: {len(set(names))}")
        logger.info(f"Created: {metadata.get('timestamp', 'Unknown')}")
        logger.info(f"Source folder: {metadata.get('pics_folder', 'Unknown')}")
        
        # Breakdown by person
        from collections import Counter
        person_counts = Counter(names)
        logger.info("\nBreakdown by person:")
        for person, count in sorted(person_counts.items()):
            logger.info(f"  • {person}: {count} encoding(s)")
        
        # Validation
        logger.info("\nValidation:")
        if cache.is_cache_valid():
            logger.info("  ✓ Cache is UP TO DATE")
        else:
            logger.info("  ⚠ Cache is OUTDATED (new images detected)")
            logger.info("  → Run: python manage_cache.py rebuild")
    else:
        logger.info("✗ No cache found")
        logger.info("\nTo create cache:")
        logger.info("  python manage_cache.py rebuild")
    
    logger.info("="*70 + "\n")


def rebuild_cache():
    """Rebuild cache from images."""
    logger.info("\n" + "="*70)
    logger.info("REBUILDING CACHE")
    logger.info("="*70 + "\n")
    
    encodings, names = load_or_create_encodings("Pics", force_rebuild=True)
    
    if encodings:
        logger.info("\n✓ Cache rebuilt successfully!")
        logger.info(f"  └─ {len(encodings)} encodings for {len(set(names))} people")
    else:
        logger.error("\n✗ Failed to rebuild cache")
        logger.error("  └─ Check if Pics/ folder has images")
    
    logger.info("\n" + "="*70 + "\n")


def delete_cache():
    """Delete cache file."""
    cache = EncodingCache()
    
    logger.info("\n" + "="*70)
    logger.info("DELETING CACHE")
    logger.info("="*70)
    
    if cache.delete_cache():
        logger.info("✓ Cache deleted successfully")
    else:
        logger.info("⚠ No cache file to delete")
    
    logger.info("="*70 + "\n")


def validate_cache():
    """Validate cache."""
    cache = EncodingCache()
    
    logger.info("\n" + "="*70)
    logger.info("VALIDATING CACHE")
    logger.info("="*70)
    
    if cache.is_cache_valid():
        logger.info("✓ Cache is VALID and UP TO DATE")
        logger.info("  └─ No rebuild needed")
    else:
        logger.info("⚠ Cache is INVALID or OUTDATED")
        logger.info("  └─ Rebuild recommended")
        logger.info("\nTo rebuild:")
        logger.info("  python manage_cache.py rebuild")
    
    logger.info("="*70 + "\n")


def main():
    """Main entry point."""
    if len(sys.argv) < 2:
        show_help()
        return
    
    command = sys.argv[1].lower()
    
    if command == "info":
        show_cache_info()
    elif command == "rebuild":
        rebuild_cache()
    elif command == "delete":
        delete_cache()
    elif command == "validate":
        validate_cache()
    elif command == "help":
        show_help()
    else:
        logger.error(f"\n✗ Unknown command: {command}")
        show_help()


if __name__ == "__main__":
    main()
