import cv2
import face_recognition
import numpy as np
import time
from typing import List, Tuple, Dict
import logging
from collections import deque

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class RealtimeFaceRecognitionEngine:
    """
    Military-grade real-time face recognition engine with optimized performance.
    """
    
    def __init__(
        self,
        known_face_encodings: List[np.ndarray],
        known_face_names: List[str],
        tolerance: float = 0.6,
        frame_resize_factor: float = 0.25,
        process_every_n_frames: int = 1
    ):
        """
        Initialize the recognition engine.
        
        Args:
            known_face_encodings: List of known face encodings from loader
            known_face_names: List of corresponding names
            tolerance: Face comparison tolerance (lower = stricter)
            frame_resize_factor: Factor to resize frames for processing (0.25 = 1/4 size)
            process_every_n_frames: Process every Nth frame (1 = every frame)
        """
        self.known_face_encodings = known_face_encodings
        self.known_face_names = known_face_names
        self.tolerance = tolerance
        self.frame_resize_factor = frame_resize_factor
        self.process_every_n_frames = process_every_n_frames
        
        # Performance tracking
        self.frame_count = 0
        self.fps_history = deque(maxlen=30)
        self.current_fps = 0.0
        
        # Cache for face locations and names between processing frames
        self.cached_face_locations = []
        self.cached_face_names = []
        self.cached_confidence_scores = []
        
        # Statistics
        self.stats = {
            'total_frames': 0,
            'processed_frames': 0,
            'faces_detected': 0,
            'faces_recognized': 0
        }
        
        # Validate inputs
        if not known_face_encodings or not known_face_names:
            raise ValueError("Known face encodings and names cannot be empty")
        
        if len(known_face_encodings) != len(known_face_names):
            raise ValueError("Encodings and names list length mismatch")
        
        logger.info(f"Engine initialized with {len(known_face_encodings)} known faces")
        logger.info(f"Tolerance: {tolerance}, Resize factor: {frame_resize_factor}")
    
    
    def process_frame(
        self,
        frame: np.ndarray,
        force_process: bool = False
    ) -> Tuple[List[Tuple[int, int, int, int]], List[str], List[float]]:
        """
        Process a single frame for face recognition.
        
        Args:
            frame: Input frame (BGR format from OpenCV)
            force_process: Force processing even if frame should be skipped
            
        Returns:
            Tuple of (face_locations, recognized_names, confidence_scores)
            - face_locations: List of (top, right, bottom, left) tuples
            - recognized_names: List of recognized names or "Unknown"
            - confidence_scores: List of confidence percentages (0-100)
        """
        start_time = time.time()
        
        self.stats['total_frames'] += 1
        self.frame_count += 1
        
        # Skip frame if not processing every frame
        if not force_process and self.frame_count % self.process_every_n_frames != 0:
            return (
                self.cached_face_locations,
                self.cached_face_names,
                self.cached_confidence_scores
            )
        
        self.stats['processed_frames'] += 1
        
        try:
            # Resize frame for faster processing
            small_frame = cv2.resize(
                frame,
                (0, 0),
                fx=self.frame_resize_factor,
                fy=self.frame_resize_factor
            )
            
            # Convert BGR (OpenCV) to RGB (face_recognition)
            rgb_small_frame = cv2.cvtColor(small_frame, cv2.COLOR_BGR2RGB)
            
            # Detect faces using HOG model (CPU-optimized)
            face_locations = face_recognition.face_locations(
                rgb_small_frame,
                model='hog'
            )
            
            # Initialize results
            face_names = []
            confidence_scores = []
            
            if len(face_locations) == 0:
                # No faces detected
                self.cached_face_locations = []
                self.cached_face_names = []
                self.cached_confidence_scores = []
            else:
                self.stats['faces_detected'] += len(face_locations)
                
                # Encode detected faces
                try:
                    face_encodings = face_recognition.face_encodings(
                        rgb_small_frame,
                        face_locations
                    )
                except Exception as e:
                    logger.warning(f"Face encoding failed: {e}")
                    face_encodings = []
                
                # Process each detected face
                for face_encoding in face_encodings:
                    # Compare with known faces
                    matches = face_recognition.compare_faces(
                        self.known_face_encodings,
                        face_encoding,
                        tolerance=self.tolerance
                    )
                    
                    # Calculate face distances for confidence scoring
                    face_distances = face_recognition.face_distance(
                        self.known_face_encodings,
                        face_encoding
                    )
                    
                    name = "Unknown"
                    confidence = 0.0
                    
                    if len(face_distances) > 0:
                        # Find best match
                        best_match_index = np.argmin(face_distances)
                        
                        if matches[best_match_index]:
                            name = self.known_face_names[best_match_index]
                            self.stats['faces_recognized'] += 1
                            
                            # Calculate confidence (inverse of distance)
                            # Distance of 0.0 = 100% confidence
                            # Distance of 0.6 (tolerance) = ~40% confidence
                            # Distance of 1.0 = 0% confidence
                            distance = face_distances[best_match_index]
                            confidence = max(0.0, (1.0 - distance) * 100.0)
                        else:
                            # No match within tolerance
                            # Still show confidence of best attempt
                            distance = face_distances[best_match_index]
                            confidence = max(0.0, (1.0 - distance) * 100.0)
                    
                    face_names.append(name)
                    confidence_scores.append(confidence)
                
                # Scale face locations back to original frame size
                scaled_face_locations = []
                scale_factor = 1.0 / self.frame_resize_factor
                
                for (top, right, bottom, left) in face_locations:
                    scaled_top = int(top * scale_factor)
                    scaled_right = int(right * scale_factor)
                    scaled_bottom = int(bottom * scale_factor)
                    scaled_left = int(left * scale_factor)
                    scaled_face_locations.append(
                        (scaled_top, scaled_right, scaled_bottom, scaled_left)
                    )
                
                # Update cache
                self.cached_face_locations = scaled_face_locations
                self.cached_face_names = face_names
                self.cached_confidence_scores = confidence_scores
        
        except Exception as e:
            logger.error(f"Frame processing error: {e}")
            # Return empty results on error
            self.cached_face_locations = []
            self.cached_face_names = []
            self.cached_confidence_scores = []
        
        # Calculate FPS
        elapsed_time = time.time() - start_time
        if elapsed_time > 0:
            fps = 1.0 / elapsed_time
            self.fps_history.append(fps)
            self.current_fps = np.mean(self.fps_history)
        
        return (
            self.cached_face_locations,
            self.cached_face_names,
            self.cached_confidence_scores
        )
    
    
    def draw_results(
        self,
        frame: np.ndarray,
        face_locations: List[Tuple[int, int, int, int]],
        face_names: List[str],
        confidence_scores: List[float],
        show_fps: bool = True
    ) -> np.ndarray:
        """
        Draw bounding boxes, names, and confidence scores on frame.
        
        Args:
            frame: Input frame to draw on
            face_locations: List of face locations
            face_names: List of recognized names
            confidence_scores: List of confidence scores
            show_fps: Whether to display FPS counter
            
        Returns:
            Frame with annotations
        """
        # Create a copy to avoid modifying original
        output_frame = frame.copy()
        
        # Draw each detected face
        for (top, right, bottom, left), name, confidence in zip(
            face_locations, face_names, confidence_scores
        ):
            # Determine color based on confidence
            if confidence >= 80.0:
                color = (0, 255, 0)  # Green - High confidence
                confidence_text = "HIGH"
            elif confidence >= 60.0:
                color = (0, 255, 255)  # Yellow - Medium confidence
                confidence_text = "MED"
            else:
                color = (0, 0, 255)  # Red - Low confidence
                confidence_text = "LOW"
            
            # Draw rectangle around face
            cv2.rectangle(output_frame, (left, top), (right, bottom), color, 2)
            
            # Draw filled rectangle for name background
            label_height = 60
            cv2.rectangle(
                output_frame,
                (left, bottom),
                (right, bottom + label_height),
                color,
                cv2.FILLED
            )
            
            # Draw name
            font = cv2.FONT_HERSHEY_DUPLEX
            name_text = name if len(name) <= 15 else name[:12] + "..."
            cv2.putText(
                output_frame,
                name_text,
                (left + 6, bottom + 20),
                font,
                0.6,
                (0, 0, 0),
                1
            )
            
            # Draw confidence percentage
            confidence_display = f"{confidence:.1f}% ({confidence_text})"
            cv2.putText(
                output_frame,
                confidence_display,
                (left + 6, bottom + 45),
                font,
                0.5,
                (0, 0, 0),
                1
            )
        
        # Draw FPS counter
        if show_fps:
            fps_text = f"FPS: {self.current_fps:.1f}"
            cv2.rectangle(output_frame, (10, 10), (150, 50), (0, 0, 0), cv2.FILLED)
            cv2.putText(
                output_frame,
                fps_text,
                (15, 35),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (0, 255, 0),
                2
            )
        
        # Draw face count
        face_count_text = f"Faces: {len(face_locations)}"
        cv2.rectangle(output_frame, (10, 60), (150, 100), (0, 0, 0), cv2.FILLED)
        cv2.putText(
            output_frame,
            face_count_text,
            (15, 85),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (0, 255, 255),
            2
        )
        
        return output_frame
    
    
    def get_stats(self) -> Dict[str, any]:
        """Get engine statistics."""
        return {
            'current_fps': self.current_fps,
            'total_frames': self.stats['total_frames'],
            'processed_frames': self.stats['processed_frames'],
            'faces_detected': self.stats['faces_detected'],
            'faces_recognized': self.stats['faces_recognized'],
            'recognition_rate': (
                self.stats['faces_recognized'] / self.stats['faces_detected'] * 100.0
                if self.stats['faces_detected'] > 0 else 0.0
            )
        }
    
    
    def reset_stats(self):
        """Reset statistics counters."""
        self.stats = {
            'total_frames': 0,
            'processed_frames': 0,
            'faces_detected': 0,
            'faces_recognized': 0
        }
        self.frame_count = 0
        self.fps_history.clear()


def run_recognition(
    known_face_encodings: List[np.ndarray],
    known_face_names: List[str],
    camera_index: int = 0,
    tolerance: float = 0.6,
    frame_resize_factor: float = 0.25,
    process_every_n_frames: int = 1
):
    """
    Run real-time face recognition from camera.
    
    Args:
        known_face_encodings: List of known face encodings
        known_face_names: List of corresponding names
        camera_index: Camera device index (0 = default)
        tolerance: Face comparison tolerance
        frame_resize_factor: Frame resize factor for processing
        process_every_n_frames: Process every Nth frame
    """
    logger.info("="*70)
    logger.info("REAL-TIME FACE RECOGNITION ENGINE - STARTING")
    logger.info("="*70)
    
    # Initialize engine
    try:
        engine = RealtimeFaceRecognitionEngine(
            known_face_encodings,
            known_face_names,
            tolerance=tolerance,
            frame_resize_factor=frame_resize_factor,
            process_every_n_frames=process_every_n_frames
        )
    except Exception as e:
        logger.error(f"Failed to initialize engine: {e}")
        return
    
    # Initialize video capture
    logger.info(f"Opening camera {camera_index}...")
    video_capture = cv2.VideoCapture(camera_index)
    
    if not video_capture.isOpened():
        logger.error(f"Failed to open camera {camera_index}")
        return
    
    # Set camera properties for optimal performance
    video_capture.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    video_capture.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    video_capture.set(cv2.CAP_PROP_FPS, 30)
    
    actual_width = video_capture.get(cv2.CAP_PROP_FRAME_WIDTH)
    actual_height = video_capture.get(cv2.CAP_PROP_FRAME_HEIGHT)
    actual_fps = video_capture.get(cv2.CAP_PROP_FPS)
    
    logger.info(f"Camera opened: {actual_width}x{actual_height} @ {actual_fps} FPS")
    logger.info("="*70)
    logger.info("CONTROLS:")
    logger.info("  'q' or 'ESC' - Quit")
    logger.info("  's' - Show statistics")
    logger.info("  'r' - Reset statistics")
    logger.info("="*70)
    
    try:
        while True:
            # Capture frame
            ret, frame = video_capture.read()
            
            if not ret:
                logger.error("Failed to capture frame")
                break
            
            # Process frame
            face_locations, face_names, confidence_scores = engine.process_frame(frame)
            
            # Draw results
            output_frame = engine.draw_results(
                frame,
                face_locations,
                face_names,
                confidence_scores,
                show_fps=True
            )
            
            # Display frame
            cv2.imshow('Real-Time Face Recognition', output_frame)
            
            # Handle keyboard input
            key = cv2.waitKey(1) & 0xFF
            
            if key == ord('q') or key == 27:  # 'q' or ESC
                logger.info("User requested exit")
                break
            
            elif key == ord('s'):  # Show statistics
                stats = engine.get_stats()
                logger.info("\n" + "="*70)
                logger.info("STATISTICS")
                logger.info("="*70)
                logger.info(f"Current FPS: {stats['current_fps']:.1f}")
                logger.info(f"Total frames: {stats['total_frames']}")
                logger.info(f"Processed frames: {stats['processed_frames']}")
                logger.info(f"Faces detected: {stats['faces_detected']}")
                logger.info(f"Faces recognized: {stats['faces_recognized']}")
                logger.info(f"Recognition rate: {stats['recognition_rate']:.1f}%")
                logger.info("="*70 + "\n")
            
            elif key == ord('r'):  # Reset statistics
                engine.reset_stats()
                logger.info("Statistics reset")
    
    except KeyboardInterrupt:
        logger.info("\nInterrupted by user")
    
    except Exception as e:
        logger.error(f"Runtime error: {e}")
    
    finally:
        # Cleanup
        logger.info("Cleaning up...")
        video_capture.release()
        cv2.destroyAllWindows()
        
        # Final statistics
        stats = engine.get_stats()
        logger.info("\n" + "="*70)
        logger.info("FINAL STATISTICS")
        logger.info("="*70)
        logger.info(f"Average FPS: {stats['current_fps']:.1f}")
        logger.info(f"Total frames: {stats['total_frames']}")
        logger.info(f"Processed frames: {stats['processed_frames']}")
        logger.info(f"Faces detected: {stats['faces_detected']}")
        logger.info(f"Faces recognized: {stats['faces_recognized']}")
        logger.info(f"Recognition rate: {stats['recognition_rate']:.1f}%")
        logger.info("="*70)
        logger.info("ENGINE STOPPED")
        logger.info("="*70 + "\n")


if __name__ == "__main__":
    # Example integration with encoding loader
    from load_face_encodings import load_and_encode_faces, validate_encodings
    
    # Load known faces
    logger.info("Loading known face encodings...")
    known_face_encodings, known_face_names = load_and_encode_faces("Pics")
    
    # Validate encodings
    if not validate_encodings(known_face_encodings, known_face_names):
        logger.error("Failed to load valid encodings")
        exit(1)
    
    if len(known_face_encodings) == 0:
        logger.error("No face encodings loaded. Please add images to the Pics folder.")
        exit(1)
    
    # Run recognition engine
    run_recognition(
        known_face_encodings,
        known_face_names,
        camera_index=0,
        tolerance=0.6,
        frame_resize_factor=0.25,
        process_every_n_frames=1
    )
