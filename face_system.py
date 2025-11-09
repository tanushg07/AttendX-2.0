"""
Professional Face Recognition System - CLI with RTSP Support
Enterprise-grade command-line interface with flexible video source options
"""

import argparse
import cv2
import face_recognition
import numpy as np
import time
import os
import sys
import logging
from pathlib import Path
from collections import deque
from typing import Optional, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class VideoSourceManager:
    """Manages different video sources (webcam, RTSP, file)."""
    
    def __init__(self):
        self.cap = None
        self.source_type = None
        self.source_name = None
    
    def open_webcam(self, camera_index: int = 0) -> bool:
        """Open webcam source."""
        logger.info(f"Opening webcam {camera_index}...")
        self.cap = cv2.VideoCapture(camera_index)
        
        if not self.cap.isOpened():
            logger.error(f"Failed to open webcam {camera_index}")
            return False
        
        # Set optimal properties
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        self.cap.set(cv2.CAP_PROP_FPS, 30)
        
        self.source_type = "webcam"
        self.source_name = f"Webcam {camera_index}"
        
        width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fps = int(self.cap.get(cv2.CAP_PROP_FPS))
        
        logger.info(f"✓ Webcam opened: {width}x{height} @ {fps} FPS")
        return True
    
    def open_rtsp(self, rtsp_url: str) -> bool:
        """Open RTSP stream."""
        logger.info(f"Connecting to RTSP stream: {rtsp_url}")
        
        # Configure for RTSP
        self.cap = cv2.VideoCapture(rtsp_url, cv2.CAP_FFMPEG)
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 3)  # Reduce latency
        
        if not self.cap.isOpened():
            logger.error(f"Failed to connect to RTSP stream: {rtsp_url}")
            return False
        
        self.source_type = "rtsp"
        self.source_name = rtsp_url
        
        # Test read
        ret, frame = self.cap.read()
        if not ret or frame is None:
            logger.error("RTSP stream connected but cannot read frames")
            self.cap.release()
            return False
        
        width = frame.shape[1]
        height = frame.shape[0]
        
        logger.info(f"✓ RTSP stream connected: {width}x{height}")
        return True
    
    def open_video_file(self, file_path: str) -> bool:
        """Open video file."""
        logger.info(f"Opening video file: {file_path}")
        
        if not os.path.exists(file_path):
            logger.error(f"Video file not found: {file_path}")
            return False
        
        self.cap = cv2.VideoCapture(file_path)
        
        if not self.cap.isOpened():
            logger.error(f"Failed to open video file: {file_path}")
            return False
        
        self.source_type = "file"
        self.source_name = file_path
        
        logger.info(f"✓ Video file opened: {file_path}")
        return True
    
    def read_frame(self) -> Tuple[bool, Optional[np.ndarray]]:
        """Read frame from video source."""
        if self.cap is None:
            return False, None
        return self.cap.read()
    
    def release(self):
        """Release video source."""
        if self.cap is not None:
            self.cap.release()
            logger.info(f"✓ Released {self.source_type}: {self.source_name}")
    
    def is_opened(self) -> bool:
        """Check if video source is open."""
        return self.cap is not None and self.cap.isOpened()


def validate_rtsp_url(url: str) -> bool:
    """Validate RTSP URL format."""
    if not url:
        return False
    
    # Basic RTSP URL validation
    valid_prefixes = ['rtsp://', 'rtsps://', 'http://', 'https://']
    return any(url.startswith(prefix) for prefix in valid_prefixes)


def parse_arguments():
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description='Professional Face Recognition System with RTSP Support',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s
      Use default webcam (camera 0)
  
  %(prog)s --camera 1
      Use secondary webcam
  
  %(prog)s --rtsp rtsp://192.168.1.100:554/stream
      Use RTSP stream
  
  %(prog)s --rtsp rtsp://admin:pass@192.168.1.100:554/stream
      Use RTSP stream with authentication
  
  %(prog)s --headless --threshold 0.7
      Run in headless mode (no display) with 70%% confidence threshold
  
  %(prog)s --video input.mp4
      Process video file

Environment Variables:
  RTSP_URL          - Default RTSP stream URL
  CAMERA_INDEX      - Default camera index (0-9)
  CONFIDENCE_THRESHOLD - Default confidence threshold (0.0-1.0)
        """
    )
    
    # Video source options (mutually exclusive)
    source_group = parser.add_mutually_exclusive_group()
    source_group.add_argument(
        '--camera',
        type=int,
        default=None,
        metavar='INDEX',
        help='Webcam index (default: 0 or CAMERA_INDEX env var)'
    )
    source_group.add_argument(
        '--rtsp',
        type=str,
        default=None,
        metavar='URL',
        help='RTSP stream URL (or use RTSP_URL env var)'
    )
    source_group.add_argument(
        '--video',
        type=str,
        default=None,
        metavar='FILE',
        help='Video file path for processing'
    )
    
    # Recognition options
    parser.add_argument(
        '--threshold',
        type=float,
        default=None,
        metavar='FLOAT',
        help='Confidence threshold 0.0-1.0 (default: 0.6 or CONFIDENCE_THRESHOLD env var)'
    )
    parser.add_argument(
        '--tolerance',
        type=float,
        default=0.6,
        metavar='FLOAT',
        help='Face matching tolerance (default: 0.6, lower=stricter)'
    )
    
    # Display options
    parser.add_argument(
        '--headless',
        action='store_true',
        help='Run without display window (for servers)'
    )
    parser.add_argument(
        '--no-fps',
        action='store_true',
        help='Hide FPS counter'
    )
    
    # Performance options
    parser.add_argument(
        '--resize',
        type=float,
        default=0.25,
        metavar='FACTOR',
        help='Frame resize factor for processing (default: 0.25)'
    )
    parser.add_argument(
        '--skip-frames',
        type=int,
        default=1,
        metavar='N',
        help='Process every Nth frame (default: 1)'
    )
    
    # Database options
    parser.add_argument(
        '--enable-database',
        action='store_true',
        help='Enable attendance database logging'
    )
    parser.add_argument(
        '--db-file',
        type=str,
        default='attendance.db',
        metavar='FILE',
        help='Database file path (default: attendance.db)'
    )
    parser.add_argument(
        '--min-confidence-db',
        type=float,
        default=50.0,
        metavar='FLOAT',
        help='Minimum confidence to log to database (default: 50.0)'
    )
    
    # System options
    parser.add_argument(
        '--pics-folder',
        type=str,
        default='Pics',
        metavar='PATH',
        help='Folder with known faces (default: Pics)'
    )
    parser.add_argument(
        '--rebuild-cache',
        action='store_true',
        help='Force rebuild face encodings cache'
    )
    parser.add_argument(
        '--output-log',
        type=str,
        default=None,
        metavar='FILE',
        help='Save recognition log to file'
    )
    
    # Info options
    parser.add_argument(
        '--version',
        action='version',
        version='Face Recognition System v2.0.0'
    )
    
    return parser.parse_args()


def setup_logging(log_file: Optional[str] = None):
    """Setup logging configuration."""
    handlers = [logging.StreamHandler(sys.stdout)]
    
    if log_file:
        handlers.append(logging.FileHandler(log_file))
        logger.info(f"Logging to file: {log_file}")
    
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(levelname)s - %(message)s',
        handlers=handlers,
        force=True
    )


def run_recognition(
    video_source: VideoSourceManager,
    known_encodings: list,
    known_names: list,
    args
):
    """Run face recognition on video source."""
    
    logger.info("="*70)
    logger.info("STARTING FACE RECOGNITION")
    logger.info("="*70)
    logger.info(f"Video source: {video_source.source_name}")
    logger.info(f"Tolerance: {args.tolerance}")
    logger.info(f"Threshold: {args.threshold}")
    logger.info(f"Headless mode: {args.headless}")
    logger.info(f"Resize factor: {args.resize}")
    logger.info(f"Skip frames: {args.skip_frames}")
    logger.info(f"Database logging: {args.enable_database}")
    if args.enable_database:
        logger.info(f"Database file: {args.db_file}")
        logger.info(f"Min confidence for DB: {args.min_confidence_db}%")
    logger.info("="*70)
    logger.info("Press 'q' to quit")
    logger.info("="*70 + "\n")
    
    # Initialize database if enabled
    db = None
    if args.enable_database:
        try:
            from attendance_database import AttendanceDatabase
            db = AttendanceDatabase(args.db_file)
            logger.info("✓ Attendance database initialized\n")
        except Exception as e:
            logger.error(f"Failed to initialize database: {e}")
            logger.warning("Continuing without database logging\n")
    
    # Performance tracking
    fps_history = deque(maxlen=30)
    frame_count = 0
    face_data = []
    
    # Stats
    stats = {'detections': 0, 'recognized': 0, 'unknown': 0, 'logged_to_db': 0}
    
    # Track logged persons to avoid duplicates
    logged_today = set()
    
    try:
        while video_source.is_opened():
            start_time = time.time()
            
            # Read frame
            ret, frame = video_source.read_frame()
            
            if not ret or frame is None:
                if video_source.source_type == "file":
                    logger.info("End of video file reached")
                    break
                logger.warning("Failed to read frame, retrying...")
                time.sleep(0.1)
                continue
            
            frame_count += 1
            
            # Process frame
            if frame_count % args.skip_frames == 0:
                # Resize for speed
                small_frame = cv2.resize(frame, (0, 0), fx=args.resize, fy=args.resize)
                rgb_frame = cv2.cvtColor(small_frame, cv2.COLOR_BGR2RGB)
                
                # Detect faces
                face_locations = face_recognition.face_locations(rgb_frame, model='hog')
                face_encodings = face_recognition.face_encodings(rgb_frame, face_locations)
                
                # Process each face
                face_data = []
                for face_encoding, face_location in zip(face_encodings, face_locations):
                    matches = face_recognition.compare_faces(
                        known_encodings, face_encoding, tolerance=args.tolerance
                    )
                    face_distances = face_recognition.face_distance(
                        known_encodings, face_encoding
                    )
                    
                    name = "Unknown"
                    confidence = 0.0
                    
                    if len(face_distances) > 0:
                        best_match_idx = np.argmin(face_distances)
                        
                        if matches[best_match_idx]:
                            name = known_names[best_match_idx]
                            distance = face_distances[best_match_idx]
                            confidence = max(0.0, (1.0 - distance) * 100.0)
                            
                            if confidence >= (args.threshold * 100):
                                stats['recognized'] += 1
                                logger.info(f"[RECOGNIZED] {name} - {confidence:.1f}%")
                                
                                # Log to database if enabled and above threshold
                                if db and confidence >= args.min_confidence_db:
                                    # Avoid duplicate entries in same session
                                    if name not in logged_today:
                                        source_type = video_source.source_type
                                        if db.log_attendance(name, confidence, source_type):
                                            logged_today.add(name)
                                            stats['logged_to_db'] += 1
                                            logger.info(f"  └─ Logged to database")
                            else:
                                name = "Unknown"
                                stats['unknown'] += 1
                                logger.info(f"[UNKNOWN] Low confidence - {confidence:.1f}%")
                        else:
                            stats['unknown'] += 1
                    
                    stats['detections'] += 1
                    
                    # Scale back
                    top, right, bottom, left = face_location
                    scale = 1.0 / args.resize
                    top = int(top * scale)
                    right = int(right * scale)
                    bottom = int(bottom * scale)
                    left = int(left * scale)
                    
                    face_data.append({
                        'location': (top, right, bottom, left),
                        'name': name,
                        'confidence': confidence
                    })
            
            # Display if not headless
            if not args.headless:
                # Draw results
                for face in face_data:
                    top, right, bottom, left = face['location']
                    name = face['name']
                    confidence = face['confidence']
                    
                    # Color coding
                    if confidence >= 80.0:
                        color = (0, 255, 0)
                        label = "HIGH"
                    elif confidence >= 60.0:
                        color = (0, 255, 255)
                        label = "MED"
                    else:
                        color = (0, 0, 255)
                        label = "LOW"
                    
                    # Draw box
                    cv2.rectangle(frame, (left, top), (right, bottom), color, 2)
                    cv2.rectangle(frame, (left, bottom), (right, bottom + 60), color, cv2.FILLED)
                    
                    # Draw text
                    font = cv2.FONT_HERSHEY_DUPLEX
                    cv2.putText(frame, name, (left + 6, bottom + 20), font, 0.6, (0, 0, 0), 1)
                    cv2.putText(frame, f"{confidence:.1f}% ({label})", 
                               (left + 6, bottom + 45), font, 0.5, (0, 0, 0), 1)
                
                # Draw FPS
                if not args.no_fps:
                    elapsed = time.time() - start_time
                    if elapsed > 0:
                        fps = 1.0 / elapsed
                        fps_history.append(fps)
                        avg_fps = np.mean(fps_history)
                    else:
                        avg_fps = 0
                    
                    cv2.rectangle(frame, (10, 10), (200, 50), (0, 0, 0), cv2.FILLED)
                    cv2.putText(frame, f"FPS: {avg_fps:.1f}", (15, 35),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
                
                # Show frame
                cv2.imshow('Face Recognition System', frame)
                
                # Handle key press
                key = cv2.waitKey(1) & 0xFF
                if key == ord('q') or key == 27:
                    logger.info("User requested exit")
                    break
            else:
                # Headless mode - just log
                time.sleep(0.01)
    
    except KeyboardInterrupt:
        logger.info("\nInterrupted by user")
    except Exception as e:
        logger.error(f"Error during recognition: {e}")
    finally:
        if not args.headless:
            cv2.destroyAllWindows()
    
    # Final stats
    logger.info("\n" + "="*70)
    logger.info("FINAL STATISTICS")
    logger.info("="*70)
    logger.info(f"Total frames: {frame_count}")
    logger.info(f"Total detections: {stats['detections']}")
    logger.info(f"Recognized: {stats['recognized']}")
    logger.info(f"Unknown: {stats['unknown']}")
    if args.enable_database:
        logger.info(f"Logged to database: {stats['logged_to_db']}")
    if stats['detections'] > 0:
        logger.info(f"Recognition rate: {stats['recognized']/stats['detections']*100:.1f}%")
    logger.info("="*70 + "\n")


def main():
    """Main entry point."""
    # Parse arguments
    args = parse_arguments()
    
    # Setup logging
    setup_logging(args.output_log)
    
    # Get configuration from env vars if not specified
    camera_index = args.camera if args.camera is not None else int(os.getenv('CAMERA_INDEX', '0'))
    rtsp_url = args.rtsp or os.getenv('RTSP_URL')
    threshold = args.threshold if args.threshold is not None else float(os.getenv('CONFIDENCE_THRESHOLD', '0.6'))
    
    # Update args with resolved values
    args.threshold = threshold
    
    logger.info("\n" + "#"*70)
    logger.info("#" + " "*15 + "FACE RECOGNITION SYSTEM - PROFESSIONAL CLI" + " "*12 + "#")
    logger.info("#"*70 + "\n")
    
    # Load face encodings
    try:
        from encoding_cache import load_or_create_encodings
        from load_face_encodings import validate_encodings
    except ImportError as e:
        logger.error(f"Import error: {e}")
        logger.error("Install: pip install face-recognition opencv-python numpy")
        return 1
    
    logger.info("Loading face encodings...")
    known_encodings, known_names = load_or_create_encodings(
        args.pics_folder,
        force_rebuild=args.rebuild_cache
    )
    
    if not validate_encodings(known_encodings, known_names):
        logger.error("No valid face encodings loaded")
        return 1
    
    logger.info(f"✓ Loaded {len(known_encodings)} encodings for {len(set(known_names))} people\n")
    
    # Setup video source
    video_source = VideoSourceManager()
    
    # Try sources in order: video file → RTSP → webcam
    if args.video:
        if not video_source.open_video_file(args.video):
            return 1
    elif rtsp_url:
        if not validate_rtsp_url(rtsp_url):
            logger.error(f"Invalid RTSP URL: {rtsp_url}")
            return 1
        
        if not video_source.open_rtsp(rtsp_url):
            logger.warning("RTSP failed, falling back to webcam...")
            if not video_source.open_webcam(camera_index):
                return 1
    else:
        if not video_source.open_webcam(camera_index):
            return 1
    
    # Run recognition
    try:
        run_recognition(video_source, known_encodings, known_names, args)
    finally:
        video_source.release()
    
    logger.info("System shutdown complete")
    return 0


if __name__ == "__main__":
    sys.exit(main())
