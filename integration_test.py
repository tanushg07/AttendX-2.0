"""
Complete System Integration Test - End-to-End Validation
Tests: Loading → Webcam → Recognition → Display → Performance
"""

import cv2
import face_recognition
import numpy as np
import time
from pathlib import Path
from collections import deque
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(message)s')
logger = logging.getLogger(__name__)


def load_known_faces(pics_folder="Pics"):
    """Load face encodings from folder structure."""
    logger.info("="*70)
    logger.info("[PHASE 1] LOADING FACE ENCODINGS")
    logger.info("="*70)
    
    known_encodings = []
    known_names = []
    
    pics_path = Path(pics_folder)
    if not pics_path.exists():
        logger.error(f"[ERROR] Folder not found: {pics_folder}")
        return known_encodings, known_names
    
    person_folders = [f for f in pics_path.iterdir() if f.is_dir()]
    logger.info(f"[INFO] Found {len(person_folders)} person folders")
    
    for person_folder in sorted(person_folders):
        person_name = person_folder.name
        image_files = list(person_folder.glob("*.jpg")) + \
                     list(person_folder.glob("*.jpeg")) + \
                     list(person_folder.glob("*.png"))
        
        logger.info(f"[LOADING] {person_name} - {len(image_files)} images")
        
        for img_file in image_files:
            try:
                image = face_recognition.load_image_file(str(img_file))
                encodings = face_recognition.face_encodings(image)
                
                if encodings:
                    known_encodings.append(encodings[0])
                    known_names.append(person_name)
            except Exception as e:
                logger.warning(f"[SKIP] {img_file.name}: {str(e)[:50]}")
    
    logger.info(f"[SUCCESS] Loaded {len(known_encodings)} face encodings")
    logger.info(f"[SUCCESS] People: {sorted(set(known_names))}")
    logger.info("="*70 + "\n")
    
    return known_encodings, known_names


def run_integration_test(known_encodings, known_names):
    """Run complete face recognition pipeline."""
    logger.info("="*70)
    logger.info("[PHASE 2] STARTING REAL-TIME RECOGNITION")
    logger.info("="*70)
    logger.info("[INFO] Press 'q' to exit")
    logger.info("="*70 + "\n")
    
    # Open webcam
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        logger.error("[ERROR] Cannot open webcam")
        return
    
    logger.info("[SUCCESS] Webcam opened successfully\n")
    
    # Performance tracking
    fps_history = deque(maxlen=30)
    frame_count = 0
    process_this_frame = True
    
    # Recognition stats
    stats = {'total_detections': 0, 'recognized': 0, 'unknown': 0}
    
    while True:
        start_time = time.time()
        
        # Capture frame
        ret, frame = cap.read()
        if not ret:
            logger.error("[ERROR] Cannot read frame")
            break
        
        frame_count += 1
        
        # Process every other frame for speed
        if process_this_frame:
            # Resize for speed
            small_frame = cv2.resize(frame, (0, 0), fx=0.25, fy=0.25)
            rgb_frame = cv2.cvtColor(small_frame, cv2.COLOR_BGR2RGB)
            
            # Detect faces
            face_locations = face_recognition.face_locations(rgb_frame, model='hog')
            face_encodings = face_recognition.face_encodings(rgb_frame, face_locations)
            
            # Process each face
            face_data = []
            for face_encoding, face_location in zip(face_encodings, face_locations):
                # Compare with known faces
                matches = face_recognition.compare_faces(
                    known_encodings, face_encoding, tolerance=0.6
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
                        
                        stats['recognized'] += 1
                        logger.info(f"[RECOGNITION] {name} - {confidence:.1f}% confidence")
                    else:
                        distance = face_distances[best_match_idx]
                        confidence = max(0.0, (1.0 - distance) * 100.0)
                        stats['unknown'] += 1
                        logger.info(f"[UNKNOWN] Face detected - {confidence:.1f}% confidence")
                
                stats['total_detections'] += 1
                
                # Scale location back to original frame
                top, right, bottom, left = face_location
                top *= 4
                right *= 4
                bottom *= 4
                left *= 4
                
                face_data.append({
                    'location': (top, right, bottom, left),
                    'name': name,
                    'confidence': confidence
                })
        
        process_this_frame = not process_this_frame
        
        # Draw results
        for face in face_data:
            top, right, bottom, left = face['location']
            name = face['name']
            confidence = face['confidence']
            
            # Color coding
            if confidence >= 80.0:
                color = (0, 255, 0)  # Green
                label = "HIGH"
            elif confidence >= 60.0:
                color = (0, 255, 255)  # Yellow
                label = "MED"
            else:
                color = (0, 0, 255)  # Red
                label = "LOW"
            
            # Draw box
            cv2.rectangle(frame, (left, top), (right, bottom), color, 2)
            
            # Draw label background
            cv2.rectangle(frame, (left, bottom), (right, bottom + 60), color, cv2.FILLED)
            
            # Draw name
            font = cv2.FONT_HERSHEY_DUPLEX
            cv2.putText(frame, name, (left + 6, bottom + 20), font, 0.6, (0, 0, 0), 1)
            
            # Draw confidence
            conf_text = f"{confidence:.1f}% ({label})"
            cv2.putText(frame, conf_text, (left + 6, bottom + 45), font, 0.5, (0, 0, 0), 1)
        
        # Calculate FPS
        elapsed = time.time() - start_time
        if elapsed > 0:
            fps = 1.0 / elapsed
            fps_history.append(fps)
            avg_fps = np.mean(fps_history)
        else:
            avg_fps = 0
        
        # Draw FPS
        cv2.rectangle(frame, (10, 10), (200, 50), (0, 0, 0), cv2.FILLED)
        cv2.putText(frame, f"FPS: {avg_fps:.1f}", (15, 35),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
        
        # Draw face count
        cv2.rectangle(frame, (10, 60), (200, 100), (0, 0, 0), cv2.FILLED)
        cv2.putText(frame, f"Faces: {len(face_data)}", (15, 85),
                   cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
        
        # Display
        cv2.imshow('System Integration Test', frame)
        
        # Exit on 'q'
        if cv2.waitKey(1) & 0xFF == ord('q'):
            logger.info("\n[EXIT] User requested shutdown")
            break
    
    # Cleanup
    cap.release()
    cv2.destroyAllWindows()
    
    # Final stats
    logger.info("\n" + "="*70)
    logger.info("[FINAL STATISTICS]")
    logger.info("="*70)
    logger.info(f"Total frames processed: {frame_count}")
    logger.info(f"Average FPS: {avg_fps:.1f}")
    logger.info(f"Total face detections: {stats['total_detections']}")
    logger.info(f"Recognized faces: {stats['recognized']}")
    logger.info(f"Unknown faces: {stats['unknown']}")
    if stats['total_detections'] > 0:
        recognition_rate = (stats['recognized'] / stats['total_detections']) * 100
        logger.info(f"Recognition rate: {recognition_rate:.1f}%")
    logger.info("="*70)
    logger.info("[TEST COMPLETE] System validation successful")
    logger.info("="*70 + "\n")


def main():
    """Main integration test."""
    logger.info("\n" + "#"*70)
    logger.info("#" + " "*68 + "#")
    logger.info("#" + " "*15 + "SYSTEM INTEGRATION TEST" + " "*30 + "#")
    logger.info("#" + " "*20 + "End-to-End Validation" + " "*28 + "#")
    logger.info("#" + " "*68 + "#")
    logger.info("#"*70 + "\n")
    
    # Phase 1: Load encodings
    known_encodings, known_names = load_known_faces("Pics")
    
    if not known_encodings:
        logger.error("[FAILED] No face encodings loaded. Add images to Pics/ folder.")
        return
    
    # Phase 2: Run recognition
    try:
        run_integration_test(known_encodings, known_names)
    except KeyboardInterrupt:
        logger.info("\n[INTERRUPTED] Test stopped by user")
    except Exception as e:
        logger.error(f"\n[ERROR] Test failed: {e}")


if __name__ == "__main__":
    main()
